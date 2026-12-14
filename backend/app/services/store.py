from __future__ import annotations

import threading
from datetime import datetime, timezone
from typing import Optional
import pandas as pd

from app.config import settings
from app.models.schemas import (
    DatasetFileMeta,
    DatasetStatusResponse,
    FileValidationReport,
    ValidationReportResponse,
)
from app.services.data_generator import generate_corrupted_datasets, generate_demo_datasets
from app.services.mongo_store import MongoPersistence
from app.services.validator import (
    validate_inventory_csv,
    validate_products_csv,
    validate_sales_csv,
)


def _validation_status_label(rep: FileValidationReport) -> str:
    if not rep.valid:
        return "invalid"
    if rep.rejected_rows > 0 or rep.warning_count > 0:
        return "valid_with_warnings"
    return "valid"


def _df_to_csv_bytes(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8")


class DatasetStore:
    """Thread-safe dataset store backed by local MongoDB persistence + in-memory DataFrames."""

    def __init__(self, mongo: Optional[MongoPersistence] = None) -> None:
        self._lock = threading.RLock()
        self.mongo: Optional[MongoPersistence] = (
            mongo
            if mongo is not None
            else MongoPersistence(settings.MONGODB_URI, settings.MONGODB_DB)
        )
        self.loaded: bool = False
        self.is_demo: bool = False
        self.dataset_label: str = "No dataset loaded"
        self.loaded_at: Optional[str] = None
        self.products_df: pd.DataFrame = pd.DataFrame()
        self.sales_df: pd.DataFrame = pd.DataFrame()
        self.inventory_df: pd.DataFrame = pd.DataFrame()
        self.validation_report: Optional[ValidationReportResponse] = None
        self.last_validation_attempt: Optional[ValidationReportResponse] = None
        self.file_meta: dict[str, DatasetFileMeta] = {}
        self.raw_files: dict[str, tuple[str, bytes]] = {}
        self._forecast_cache: dict = {}

    def _compact_report_for_mongo(self, rep: ValidationReportResponse) -> dict:
        dumped = rep.model_dump()
        for fkey, frep in dumped.get("files", {}).items():
            frep["issues"] = frep.get("issues", [])[:250]
            frep["rejected_records"] = frep.get("rejected_records", [])[:250]
        return dumped

    def load_from_persistence(self) -> bool:
        """Load persisted workspace data from local MongoDB if present."""
        if self.mongo is None:
            return False
        bundle = self.mongo.load_workspace()
        if not bundle:
            return False

        meta = bundle["meta"]
        products_df = bundle["products_df"]
        sales_df = bundle["sales_df"]
        inventory_df = bundle["inventory_df"]

        if products_df.empty or sales_df.empty or inventory_df.empty:
            return False

        with self._lock:
            self.loaded = True
            self.is_demo = bool(meta.get("is_demo", False))
            self.dataset_label = str(meta.get("dataset_label") or "Persisted MSME Dataset")
            self.loaded_at = meta.get("loaded_at")
            self.products_df = products_df
            self.sales_df = sales_df
            self.inventory_df = inventory_df
            self.file_meta = {
                k: DatasetFileMeta(**v) for k, v in (meta.get("file_meta") or {}).items()
            }
            rep_raw = meta.get("validation_report")
            self.validation_report = ValidationReportResponse(**rep_raw) if rep_raw else None
            self.last_validation_attempt = self.validation_report
            self._forecast_cache = {}
            self.raw_files = {
                "products": (
                    self.file_meta.get("products").filename if "products" in self.file_meta else "products.csv",
                    _df_to_csv_bytes(products_df),
                ),
                "sales": (
                    self.file_meta.get("sales").filename if "sales" in self.file_meta else "sales.csv",
                    _df_to_csv_bytes(sales_df),
                ),
                "inventory": (
                    self.file_meta.get("inventory").filename if "inventory" in self.file_meta else "inventory.csv",
                    _df_to_csv_bytes(inventory_df),
                ),
            }
        return True

    def ingest_datasets(
        self,
        sales_bytes: bytes,
        inventory_bytes: bytes,
        products_bytes: bytes,
        sales_filename: str = "sales.csv",
        inventory_filename: str = "inventory.csv",
        products_filename: str = "products.csv",
        is_demo: bool = False,
        dataset_label: str = "Uploaded Business Dataset",
        validate_only: bool = False,
    ) -> ValidationReportResponse:
        products_df, p_rep = validate_products_csv(products_bytes, filename=products_filename)
        valid_pids = set(products_df["product_id"].tolist()) if not products_df.empty else set()

        sales_df, s_rep = validate_sales_csv(sales_bytes, valid_pids, filename=sales_filename)
        inventory_df, i_rep = validate_inventory_csv(inventory_bytes, valid_pids, filename=inventory_filename)

        now_iso = datetime.now(timezone.utc).isoformat()
        total_rows = p_rep.total_rows + s_rep.total_rows + i_rep.total_rows
        total_accepted = p_rep.accepted_rows + s_rep.accepted_rows + i_rep.accepted_rows
        total_rejected = p_rep.rejected_rows + s_rep.rejected_rows + i_rep.rejected_rows
        total_warnings = p_rep.warning_count + s_rep.warning_count + i_rep.warning_count

        is_valid = p_rep.valid and s_rep.valid and i_rep.valid
        summary_warnings: list[str] = []
        if total_rejected > 0:
            summary_warnings.append(
                f"{total_rejected} row(s) were rejected during strict validation and excluded from calculations."
            )
        if not products_df.empty and not inventory_df.empty:
            missing_inv = set(products_df["product_id"]) - set(inventory_df["product_id"])
            if missing_inv:
                summary_warnings.append(
                    f"{len(missing_inv)} product(s) in products.csv have no inventory snapshot in inventory.csv."
                )

        report = ValidationReportResponse(
            is_valid=is_valid,
            is_demo=is_demo,
            dataset_label=dataset_label,
            loaded_at=now_iso,
            total_rows=total_rows,
            total_accepted=total_accepted,
            total_rejected=total_rejected,
            total_warnings=total_warnings,
            files={
                "products": p_rep,
                "sales": s_rep,
                "inventory": i_rep,
            },
            summary_warnings=summary_warnings,
        )

        with self._lock:
            self.last_validation_attempt = report
            if is_valid and not validate_only:
                self.loaded = True
                self.is_demo = is_demo
                self.dataset_label = dataset_label
                self.loaded_at = now_iso
                self.products_df = products_df.copy()
                self.sales_df = sales_df.copy()
                self.inventory_df = inventory_df.copy()
                self.validation_report = report
                self._forecast_cache = {}
                self.raw_files = {
                    "products": (products_filename, products_bytes),
                    "sales": (sales_filename, sales_bytes),
                    "inventory": (inventory_filename, inventory_bytes),
                }
                self.file_meta = {
                    "products": DatasetFileMeta(
                        filename=products_filename,
                        file_size_bytes=len(products_bytes),
                        total_rows=p_rep.total_rows,
                        accepted_rows=p_rep.accepted_rows,
                        rejected_rows=p_rep.rejected_rows,
                        warning_count=p_rep.warning_count,
                        validation_status=_validation_status_label(p_rep),
                        uploaded_at=now_iso,
                    ),
                    "sales": DatasetFileMeta(
                        filename=sales_filename,
                        file_size_bytes=len(sales_bytes),
                        total_rows=s_rep.total_rows,
                        accepted_rows=s_rep.accepted_rows,
                        rejected_rows=s_rep.rejected_rows,
                        warning_count=s_rep.warning_count,
                        validation_status=_validation_status_label(s_rep),
                        uploaded_at=now_iso,
                    ),
                    "inventory": DatasetFileMeta(
                        filename=inventory_filename,
                        file_size_bytes=len(inventory_bytes),
                        total_rows=i_rep.total_rows,
                        accepted_rows=i_rep.accepted_rows,
                        rejected_rows=i_rep.rejected_rows,
                        warning_count=i_rep.warning_count,
                        validation_status=_validation_status_label(i_rep),
                        uploaded_at=now_iso,
                    ),
                }

                if self.mongo is not None:
                    self.mongo.save_workspace(
                        products_df=self.products_df,
                        sales_df=self.sales_df,
                        inventory_df=self.inventory_df,
                        meta_doc={
                            "loaded": True,
                            "is_demo": self.is_demo,
                            "dataset_label": self.dataset_label,
                            "loaded_at": self.loaded_at,
                            "file_meta": {k: v.model_dump() for k, v in self.file_meta.items()},
                            "validation_report": self._compact_report_for_mongo(report),
                        },
                    )

        return report

    def load_demo(self) -> ValidationReportResponse:
        demo_dir = settings.DEMO_DATA_DIR
        products_path = demo_dir / "products.csv"
        sales_path = demo_dir / "sales.csv"
        inventory_path = demo_dir / "inventory.csv"

        if not (products_path.exists() and sales_path.exists() and inventory_path.exists()):
            generate_demo_datasets(demo_dir)

        corrupted_dir = settings.CORRUPTED_DATA_DIR
        if not (corrupted_dir / "sales_corrupted.csv").exists():
            generate_corrupted_datasets(corrupted_dir)

        return self.ingest_datasets(
            sales_bytes=sales_path.read_bytes(),
            inventory_bytes=inventory_path.read_bytes(),
            products_bytes=products_path.read_bytes(),
            sales_filename="sales.csv",
            inventory_filename="inventory.csv",
            products_filename="products.csv",
            is_demo=True,
            dataset_label="Synthetic Indian MSME Demo Dataset (150 Days, 50 SKUs)",
        )

    def get_status(self) -> DatasetStatusResponse:
        with self._lock:
            if not self.loaded:
                return DatasetStatusResponse(
                    loaded=False,
                    is_demo=False,
                    dataset_label="No dataset loaded",
                )
            date_min = str(self.sales_df["date"].min()) if not self.sales_df.empty else None
            date_max = str(self.sales_df["date"].max()) if not self.sales_df.empty else None
            categories = (
                sorted(self.products_df["category"].dropna().unique().tolist())
                if not self.products_df.empty
                else []
            )
            return DatasetStatusResponse(
                loaded=True,
                is_demo=self.is_demo,
                dataset_label=self.dataset_label,
                loaded_at=self.loaded_at,
                date_min=date_min,
                date_max=date_max,
                categories=categories,
                files=self.file_meta,
                counts={
                    "products": int(len(self.products_df)),
                    "sales": int(len(self.sales_df)),
                    "inventory": int(len(self.inventory_df)),
                },
            )

    def reset(self) -> None:
        """Clear active business dataset from memory and local MongoDB."""
        with self._lock:
            self.loaded = False
            self.is_demo = False
            self.dataset_label = "No dataset loaded"
            self.loaded_at = None
            self.products_df = pd.DataFrame()
            self.sales_df = pd.DataFrame()
            self.inventory_df = pd.DataFrame()
            self.validation_report = None
            self.last_validation_attempt = None
            self.file_meta = {}
            self.raw_files = {}
            self._forecast_cache = {}
            if self.mongo is not None:
                self.mongo.clear_workspace()

    def snapshot_data(self) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        with self._lock:
            return (
                self.products_df.copy(),
                self.sales_df.copy(),
                self.inventory_df.copy(),
            )


store = DatasetStore()
