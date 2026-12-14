from __future__ import annotations

import csv
import io
import math
from datetime import datetime
from typing import Any, Optional
import pandas as pd

from app.models.schemas import FileValidationReport, ValidationIssue

REQUIRED_COLUMNS: dict[str, list[str]] = {
    "products": ["product_id", "product_name", "category", "unit", "launch_date", "status"],
    "sales": ["transaction_id", "date", "product_id", "quantity", "selling_price", "sales_value"],
    "inventory": ["product_id", "current_stock", "reorder_level", "unit_cost", "supplier_lead_time", "snapshot_date"],
}

ALLOWED_STATUSES = {"active", "discontinued", "inactive", "draft"}


def _decode_csv_bytes(raw_bytes: bytes, filename: str) -> tuple[Optional[str], Optional[str]]:
    if not raw_bytes or len(raw_bytes.strip()) == 0:
        return None, f"{filename} is empty."
    try:
        return raw_bytes.decode("utf-8-sig"), None
    except UnicodeDecodeError:
        try:
            return raw_bytes.decode("latin-1"), None
        except UnicodeDecodeError:
            return None, f"{filename} has an unsupported text encoding (expected UTF-8)."


def _parse_csv_rows(text: str) -> tuple[list[str], list[tuple[int, dict[str, str]]], Optional[str]]:
    reader = csv.reader(io.StringIO(text))
    try:
        raw_headers = next(reader)
    except StopIteration:
        return [], [], "CSV file has no header row."

    headers = [h.strip() for h in raw_headers]
    if any(h == "" for h in headers):
        # Allow trailing empty column only if nothing is in it? Better: keep clean header names
        headers = [h for h in headers]

    rows: list[tuple[int, dict[str, str]]] = []
    for row_num, raw_row in enumerate(reader, start=2):
        # Skip completely blank lines
        if not raw_row or all(cell.strip() == "" for cell in raw_row):
            continue
        if len(raw_row) != len(headers):
            # Pad or preserve raw row for error reporting
            row_dict = {}
            for idx, h in enumerate(headers):
                row_dict[h] = raw_row[idx].strip() if idx < len(raw_row) else ""
            row_dict["__column_mismatch__"] = f"Expected {len(headers)} columns, got {len(raw_row)}"
            rows.append((row_num, row_dict))
        else:
            row_dict = {headers[i]: raw_row[i].strip() for i in range(len(headers))}
            rows.append((row_num, row_dict))

    return headers, rows, None


def _parse_unambiguous_date(val: str) -> Optional[str]:
    s = val.strip()
    if not s:
        return None
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%d-%b-%Y", "%d %b %Y", "%Y-%m-%dT%H:%M:%S"):
        try:
            dt = datetime.strptime(s, fmt)
            return dt.date().isoformat()
        except ValueError:
            continue
    # Support DD-MM-YYYY or DD/MM/YYYY only when day > 12 (unambiguous)
    for fmt in ("%d-%m-%Y", "%d/%m/%Y"):
        try:
            dt = datetime.strptime(s, fmt)
            if dt.day > 12:
                return dt.date().isoformat()
        except ValueError:
            continue
    return None


def _parse_finite_float(val: str) -> Optional[float]:
    s = val.strip()
    if not s:
        return None
    lower = s.lower()
    if lower in ("nan", "inf", "+inf", "-inf", "infinity", "+infinity", "-infinity", "null", "none", "na", "n/a"):
        return None
    try:
        num = float(s.replace(",", ""))
        if not math.isfinite(num):
            return None
        return num
    except ValueError:
        return None


def validate_products_csv(
    raw_bytes: bytes,
    filename: str = "products.csv",
) -> tuple[pd.DataFrame, FileValidationReport]:
    issues: list[ValidationIssue] = []
    rejected: list[dict[str, Any]] = []
    accepted: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    text, enc_err = _decode_csv_bytes(raw_bytes, filename)
    if enc_err is not None or text is None:
        issues.append(ValidationIssue(
            file_type="products", row_number=0, severity="error",
            code="ENCODING_OR_EMPTY", message=enc_err or "Empty file.",
        ))
        return pd.DataFrame(columns=REQUIRED_COLUMNS["products"]), FileValidationReport(
            file_type="products", filename=filename, file_size_bytes=len(raw_bytes),
            total_rows=0, accepted_rows=0, rejected_rows=0, warning_count=0,
            valid=False, missing_columns=REQUIRED_COLUMNS["products"], issues=issues,
        )

    headers, rows, parse_err = _parse_csv_rows(text)
    if parse_err:
        issues.append(ValidationIssue(
            file_type="products", row_number=0, severity="error",
            code="PARSE_ERROR", message=parse_err,
        ))
        return pd.DataFrame(columns=REQUIRED_COLUMNS["products"]), FileValidationReport(
            file_type="products", filename=filename, file_size_bytes=len(raw_bytes),
            total_rows=0, accepted_rows=0, rejected_rows=0, warning_count=0,
            valid=False, missing_columns=REQUIRED_COLUMNS["products"], issues=issues,
        )

    missing_cols = [c for c in REQUIRED_COLUMNS["products"] if c not in headers]
    if missing_cols:
        issues.append(ValidationIssue(
            file_type="products", row_number=1, severity="error",
            code="MISSING_COLUMNS", message=f"Missing required columns: {', '.join(missing_cols)}",
        ))
        return pd.DataFrame(columns=REQUIRED_COLUMNS["products"]), FileValidationReport(
            file_type="products", filename=filename, file_size_bytes=len(raw_bytes),
            total_rows=len(rows), accepted_rows=0, rejected_rows=len(rows), warning_count=0,
            valid=False, missing_columns=missing_cols, issues=issues,
        )

    if len(rows) == 0:
        issues.append(ValidationIssue(
            file_type="products", row_number=1, severity="error",
            code="HEADER_ONLY", message="Products CSV contains headers only and no data rows.",
        ))
        return pd.DataFrame(columns=REQUIRED_COLUMNS["products"]), FileValidationReport(
            file_type="products", filename=filename, file_size_bytes=len(raw_bytes),
            total_rows=0, accepted_rows=0, rejected_rows=0, warning_count=0,
            valid=False, missing_columns=[], issues=issues,
        )

    warning_count = 0
    for row_num, row in rows:
        row_errors: list[tuple[str, str, str]] = []  # (code, field, msg)
        if "__column_mismatch__" in row:
            row_errors.append(("MALFORMED_ROW", "row", row["__column_mismatch__"]))

        pid = row.get("product_id", "").strip()
        pname = row.get("product_name", "").strip()
        cat = row.get("category", "").strip()
        unit = row.get("unit", "").strip() or "unit"
        launch_raw = row.get("launch_date", "").strip()
        status_raw = row.get("status", "").strip().lower() or "active"

        if not pid:
            row_errors.append(("MISSING_VALUE", "product_id", "Missing required product_id."))
        elif pid in seen_ids:
            row_errors.append(("DUPLICATE_PRODUCT_ID", "product_id", f"Duplicate product_id '{pid}'."))

        if not pname:
            row_errors.append(("MISSING_VALUE", "product_name", "Missing required product_name."))
        if not cat:
            row_errors.append(("MISSING_VALUE", "category", "Missing required category."))

        launch_iso = None
        if launch_raw:
            launch_iso = _parse_unambiguous_date(launch_raw)
            if launch_iso is None:
                row_errors.append(("INVALID_DATE", "launch_date", f"Invalid launch_date '{launch_raw}'."))
        else:
            warning_count += 1
            issues.append(ValidationIssue(
                file_type="products", row_number=row_num, severity="warning",
                code="MISSING_LAUNCH_DATE", field="launch_date",
                message="launch_date is blank; new-product protection may be limited.",
            ))

        if status_raw not in ALLOWED_STATUSES:
            warning_count += 1
            issues.append(ValidationIssue(
                file_type="products", row_number=row_num, severity="warning",
                code="UNUSUAL_STATUS", field="status",
                message=f"Status '{status_raw}' normalized to 'active'.",
                raw_value=status_raw,
            ))
            status_raw = "active"

        if row_errors:
            for code, field, msg in row_errors:
                issues.append(ValidationIssue(
                    file_type="products", row_number=row_num, severity="error",
                    code=code, field=field, message=msg, raw_value=row.get(field),
                ))
            rejected.append({
                "file_type": "products",
                "row_number": row_num,
                "reason": "; ".join(m for _, _, m in row_errors),
                **{k: v for k, v in row.items() if k != "__column_mismatch__"},
            })
        else:
            seen_ids.add(pid)
            accepted.append({
                "product_id": pid,
                "product_name": pname,
                "category": cat,
                "unit": unit,
                "launch_date": launch_iso,
                "status": status_raw,
            })

    df = pd.DataFrame(accepted, columns=REQUIRED_COLUMNS["products"])
    report = FileValidationReport(
        file_type="products",
        filename=filename,
        file_size_bytes=len(raw_bytes),
        total_rows=len(rows),
        accepted_rows=len(accepted),
        rejected_rows=len(rejected),
        warning_count=warning_count,
        valid=len(accepted) > 0 and len(missing_cols) == 0,
        missing_columns=missing_cols,
        issues=issues,
        rejected_records=rejected,
    )
    return df, report


def validate_sales_csv(
    raw_bytes: bytes,
    valid_product_ids: set[str],
    filename: str = "sales.csv",
) -> tuple[pd.DataFrame, FileValidationReport]:
    issues: list[ValidationIssue] = []
    rejected: list[dict[str, Any]] = []
    accepted: list[dict[str, Any]] = []
    seen_tx_ids: set[str] = set()

    text, enc_err = _decode_csv_bytes(raw_bytes, filename)
    if enc_err is not None or text is None:
        issues.append(ValidationIssue(
            file_type="sales", row_number=0, severity="error",
            code="ENCODING_OR_EMPTY", message=enc_err or "Empty file.",
        ))
        return pd.DataFrame(columns=REQUIRED_COLUMNS["sales"]), FileValidationReport(
            file_type="sales", filename=filename, file_size_bytes=len(raw_bytes),
            total_rows=0, accepted_rows=0, rejected_rows=0, warning_count=0,
            valid=False, missing_columns=REQUIRED_COLUMNS["sales"], issues=issues,
        )

    headers, rows, parse_err = _parse_csv_rows(text)
    if parse_err:
        issues.append(ValidationIssue(
            file_type="sales", row_number=0, severity="error",
            code="PARSE_ERROR", message=parse_err,
        ))
        return pd.DataFrame(columns=REQUIRED_COLUMNS["sales"]), FileValidationReport(
            file_type="sales", filename=filename, file_size_bytes=len(raw_bytes),
            total_rows=0, accepted_rows=0, rejected_rows=0, warning_count=0,
            valid=False, missing_columns=REQUIRED_COLUMNS["sales"], issues=issues,
        )

    missing_cols = [c for c in REQUIRED_COLUMNS["sales"] if c not in headers]
    if missing_cols:
        issues.append(ValidationIssue(
            file_type="sales", row_number=1, severity="error",
            code="MISSING_COLUMNS", message=f"Missing required columns: {', '.join(missing_cols)}",
        ))
        return pd.DataFrame(columns=REQUIRED_COLUMNS["sales"]), FileValidationReport(
            file_type="sales", filename=filename, file_size_bytes=len(raw_bytes),
            total_rows=len(rows), accepted_rows=0, rejected_rows=len(rows), warning_count=0,
            valid=False, missing_columns=missing_cols, issues=issues,
        )

    if len(rows) == 0:
        issues.append(ValidationIssue(
            file_type="sales", row_number=1, severity="error",
            code="HEADER_ONLY", message="Sales CSV contains headers only and no data rows.",
        ))
        return pd.DataFrame(columns=REQUIRED_COLUMNS["sales"]), FileValidationReport(
            file_type="sales", filename=filename, file_size_bytes=len(raw_bytes),
            total_rows=0, accepted_rows=0, rejected_rows=0, warning_count=0,
            valid=False, missing_columns=[], issues=issues,
        )

    warning_count = 0
    for row_num, row in rows:
        row_errors: list[tuple[str, str, str]] = []
        if "__column_mismatch__" in row:
            row_errors.append(("MALFORMED_ROW", "row", row["__column_mismatch__"]))

        tx_id = row.get("transaction_id", "").strip()
        dt_raw = row.get("date", "").strip()
        pid = row.get("product_id", "").strip()
        qty_raw = row.get("quantity", "").strip()
        price_raw = row.get("selling_price", "").strip()
        val_raw = row.get("sales_value", "").strip()

        if not tx_id:
            row_errors.append(("MISSING_VALUE", "transaction_id", "Missing required transaction_id."))
        elif tx_id in seen_tx_ids:
            row_errors.append(("DUPLICATE_TRANSACTION_ID", "transaction_id", f"Duplicate transaction_id '{tx_id}'."))

        dt_iso = _parse_unambiguous_date(dt_raw)
        if not dt_raw:
            row_errors.append(("MISSING_VALUE", "date", "Missing required date."))
        elif dt_iso is None:
            row_errors.append(("INVALID_DATE", "date", f"Invalid or ambiguous date '{dt_raw}'."))

        if not pid:
            row_errors.append(("MISSING_VALUE", "product_id", "Missing required product_id."))
        elif pid not in valid_product_ids:
            row_errors.append(("UNKNOWN_PRODUCT_REFERENCE", "product_id", f"Unknown product_id '{pid}' not found in products.csv."))

        qty = _parse_finite_float(qty_raw)
        if not qty_raw:
            row_errors.append(("MISSING_VALUE", "quantity", "Missing required quantity."))
        elif qty is None or qty <= 0:
            row_errors.append(("INVALID_QUANTITY", "quantity", f"Invalid quantity '{qty_raw}' (must be positive finite number)."))

        price = _parse_finite_float(price_raw)
        if not price_raw:
            row_errors.append(("MISSING_VALUE", "selling_price", "Missing required selling_price."))
        elif price is None or price <= 0:
            row_errors.append(("INVALID_PRICE", "selling_price", f"Invalid selling_price '{price_raw}' (must be > 0)."))

        sales_val = _parse_finite_float(val_raw)
        if not val_raw:
            row_errors.append(("MISSING_VALUE", "sales_value", "Missing required sales_value."))
        elif sales_val is None or sales_val < 0:
            row_errors.append(("INVALID_SALES_VALUE", "sales_value", f"Invalid sales_value '{val_raw}'."))

        if qty is not None and qty > 0 and price is not None and price > 0 and sales_val is not None and sales_val >= 0:
            expected_val = qty * price
            tol = max(1.0, 0.02 * expected_val)
            if abs(sales_val - expected_val) > tol:
                row_errors.append((
                    "INCONSISTENT_SALES_VALUE",
                    "sales_value",
                    f"Inconsistent sales_value {sales_val:.2f} vs quantity * selling_price ({expected_val:.2f}).",
                ))

        if row_errors:
            for code, field, msg in row_errors:
                issues.append(ValidationIssue(
                    file_type="sales", row_number=row_num, severity="error",
                    code=code, field=field, message=msg, raw_value=row.get(field),
                ))
            rejected.append({
                "file_type": "sales",
                "row_number": row_num,
                "reason": "; ".join(m for _, _, m in row_errors),
                **{k: v for k, v in row.items() if k != "__column_mismatch__"},
            })
        else:
            seen_tx_ids.add(tx_id)
            accepted.append({
                "transaction_id": tx_id,
                "date": dt_iso,
                "product_id": pid,
                "quantity": float(qty),
                "selling_price": float(price),
                "sales_value": float(sales_val),
            })

    df = pd.DataFrame(accepted, columns=REQUIRED_COLUMNS["sales"])
    report = FileValidationReport(
        file_type="sales",
        filename=filename,
        file_size_bytes=len(raw_bytes),
        total_rows=len(rows),
        accepted_rows=len(accepted),
        rejected_rows=len(rejected),
        warning_count=warning_count,
        valid=len(accepted) > 0 and len(missing_cols) == 0,
        missing_columns=missing_cols,
        issues=issues,
        rejected_records=rejected,
    )
    return df, report


def validate_inventory_csv(
    raw_bytes: bytes,
    valid_product_ids: set[str],
    filename: str = "inventory.csv",
) -> tuple[pd.DataFrame, FileValidationReport]:
    issues: list[ValidationIssue] = []
    rejected: list[dict[str, Any]] = []
    accepted: list[dict[str, Any]] = []
    seen_pids: set[str] = set()

    text, enc_err = _decode_csv_bytes(raw_bytes, filename)
    if enc_err is not None or text is None:
        issues.append(ValidationIssue(
            file_type="inventory", row_number=0, severity="error",
            code="ENCODING_OR_EMPTY", message=enc_err or "Empty file.",
        ))
        return pd.DataFrame(columns=REQUIRED_COLUMNS["inventory"]), FileValidationReport(
            file_type="inventory", filename=filename, file_size_bytes=len(raw_bytes),
            total_rows=0, accepted_rows=0, rejected_rows=0, warning_count=0,
            valid=False, missing_columns=REQUIRED_COLUMNS["inventory"], issues=issues,
        )

    headers, rows, parse_err = _parse_csv_rows(text)
    if parse_err:
        issues.append(ValidationIssue(
            file_type="inventory", row_number=0, severity="error",
            code="PARSE_ERROR", message=parse_err,
        ))
        return pd.DataFrame(columns=REQUIRED_COLUMNS["inventory"]), FileValidationReport(
            file_type="inventory", filename=filename, file_size_bytes=len(raw_bytes),
            total_rows=0, accepted_rows=0, rejected_rows=0, warning_count=0,
            valid=False, missing_columns=REQUIRED_COLUMNS["inventory"], issues=issues,
        )

    missing_cols = [c for c in REQUIRED_COLUMNS["inventory"] if c not in headers]
    if missing_cols:
        issues.append(ValidationIssue(
            file_type="inventory", row_number=1, severity="error",
            code="MISSING_COLUMNS", message=f"Missing required columns: {', '.join(missing_cols)}",
        ))
        return pd.DataFrame(columns=REQUIRED_COLUMNS["inventory"]), FileValidationReport(
            file_type="inventory", filename=filename, file_size_bytes=len(raw_bytes),
            total_rows=len(rows), accepted_rows=0, rejected_rows=len(rows), warning_count=0,
            valid=False, missing_columns=missing_cols, issues=issues,
        )

    if len(rows) == 0:
        issues.append(ValidationIssue(
            file_type="inventory", row_number=1, severity="error",
            code="HEADER_ONLY", message="Inventory CSV contains headers only and no data rows.",
        ))
        return pd.DataFrame(columns=REQUIRED_COLUMNS["inventory"]), FileValidationReport(
            file_type="inventory", filename=filename, file_size_bytes=len(raw_bytes),
            total_rows=0, accepted_rows=0, rejected_rows=0, warning_count=0,
            valid=False, missing_columns=[], issues=issues,
        )

    warning_count = 0
    for row_num, row in rows:
        row_errors: list[tuple[str, str, str]] = []
        if "__column_mismatch__" in row:
            row_errors.append(("MALFORMED_ROW", "row", row["__column_mismatch__"]))

        pid = row.get("product_id", "").strip()
        stock_raw = row.get("current_stock", "").strip()
        reorder_raw = row.get("reorder_level", "").strip()
        cost_raw = row.get("unit_cost", "").strip()
        lead_raw = row.get("supplier_lead_time", "").strip()
        snap_raw = row.get("snapshot_date", "").strip()

        if not pid:
            row_errors.append(("MISSING_VALUE", "product_id", "Missing required product_id."))
        elif pid in seen_pids:
            row_errors.append(("DUPLICATE_INVENTORY_RECORD", "product_id", f"Duplicate inventory record for product_id '{pid}'."))
        elif pid not in valid_product_ids:
            row_errors.append(("UNKNOWN_PRODUCT_REFERENCE", "product_id", f"Unknown product_id '{pid}' not found in products.csv."))

        stock = _parse_finite_float(stock_raw)
        if not stock_raw:
            row_errors.append(("MISSING_VALUE", "current_stock", "Missing required current_stock."))
        elif stock is None or stock < 0:
            row_errors.append(("NEGATIVE_OR_INVALID_STOCK", "current_stock", f"Invalid current_stock '{stock_raw}' (must be >= 0)."))

        reorder_lvl = _parse_finite_float(reorder_raw)
        if not reorder_raw:
            row_errors.append(("MISSING_VALUE", "reorder_level", "Missing required reorder_level."))
        elif reorder_lvl is None or reorder_lvl < 0:
            row_errors.append(("INVALID_REORDER_LEVEL", "reorder_level", f"Invalid reorder_level '{reorder_raw}' (must be >= 0)."))

        unit_cost = _parse_finite_float(cost_raw)
        if not cost_raw:
            row_errors.append(("MISSING_COST", "unit_cost", "Missing required unit_cost."))
        elif unit_cost is None or unit_cost <= 0:
            row_errors.append(("INVALID_COST", "unit_cost", f"Invalid unit_cost '{cost_raw}' (must be > 0)."))

        lead_time = _parse_finite_float(lead_raw)
        if not lead_raw:
            row_errors.append(("MISSING_VALUE", "supplier_lead_time", "Missing required supplier_lead_time."))
        elif lead_time is None or lead_time < 0:
            row_errors.append(("NEGATIVE_OR_INVALID_LEAD_TIME", "supplier_lead_time", f"Invalid supplier_lead_time '{lead_raw}' (must be >= 0)."))

        snap_iso = _parse_unambiguous_date(snap_raw)
        if not snap_raw:
            row_errors.append(("MISSING_VALUE", "snapshot_date", "Missing required snapshot_date."))
        elif snap_iso is None:
            row_errors.append(("INVALID_DATE", "snapshot_date", f"Invalid snapshot_date '{snap_raw}'."))

        if row_errors:
            for code, field, msg in row_errors:
                issues.append(ValidationIssue(
                    file_type="inventory", row_number=row_num, severity="error",
                    code=code, field=field, message=msg, raw_value=row.get(field),
                ))
            rejected.append({
                "file_type": "inventory",
                "row_number": row_num,
                "reason": "; ".join(m for _, _, m in row_errors),
                **{k: v for k, v in row.items() if k != "__column_mismatch__"},
            })
        else:
            seen_pids.add(pid)
            accepted.append({
                "product_id": pid,
                "current_stock": float(stock),
                "reorder_level": float(reorder_lvl),
                "unit_cost": float(unit_cost),
                "supplier_lead_time": int(round(lead_time)),
                "snapshot_date": snap_iso,
            })

    df = pd.DataFrame(accepted, columns=REQUIRED_COLUMNS["inventory"])
    report = FileValidationReport(
        file_type="inventory",
        filename=filename,
        file_size_bytes=len(raw_bytes),
        total_rows=len(rows),
        accepted_rows=len(accepted),
        rejected_rows=len(rejected),
        warning_count=warning_count,
        valid=len(accepted) > 0 and len(missing_cols) == 0,
        missing_columns=missing_cols,
        issues=issues,
        rejected_records=rejected,
    )
    return df, report
