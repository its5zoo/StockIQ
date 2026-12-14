from __future__ import annotations

from app.services.data_generator import generate_corrupted_datasets, generate_demo_datasets
from app.services.store import DatasetStore
from app.services.validator import (
    validate_inventory_csv,
    validate_products_csv,
    validate_sales_csv,
)


def test_valid_demo_datasets_reconcile(tmp_path):
    paths = generate_demo_datasets(output_dir=tmp_path)
    p_df, p_rep = validate_products_csv(paths["products"].read_bytes())
    assert p_rep.valid
    assert p_rep.accepted_rows == 50
    assert p_rep.rejected_rows == 0
    assert p_rep.accepted_rows + p_rep.rejected_rows == p_rep.total_rows

    valid_ids = set(p_df["product_id"].tolist())
    s_df, s_rep = validate_sales_csv(paths["sales"].read_bytes(), valid_ids)
    assert s_rep.valid
    assert s_rep.rejected_rows == 0
    assert s_rep.accepted_rows + s_rep.rejected_rows == s_rep.total_rows

    i_df, i_rep = validate_inventory_csv(paths["inventory"].read_bytes(), valid_ids)
    assert i_rep.valid
    assert i_rep.accepted_rows == 50
    assert i_rep.rejected_rows == 0
    assert i_rep.accepted_rows + i_rep.rejected_rows == i_rep.total_rows


def test_corrupted_datasets_and_reconciliation(tmp_path):
    paths = generate_corrupted_datasets(output_dir=tmp_path)
    p_df, p_rep = validate_products_csv(paths["products"].read_bytes())
    assert p_rep.accepted_rows == 1
    assert p_rep.rejected_rows == 3
    assert p_rep.accepted_rows + p_rep.rejected_rows == p_rep.total_rows

    valid_ids = set(p_df["product_id"].tolist())
    s_df, s_rep = validate_sales_csv(paths["sales"].read_bytes(), valid_ids)
    assert s_rep.accepted_rows == 1
    assert s_rep.rejected_rows == 8
    assert s_rep.accepted_rows + s_rep.rejected_rows == s_rep.total_rows
    codes = {i.code for i in s_rep.issues}
    assert "DUPLICATE_TRANSACTION_ID" in codes
    assert "INVALID_DATE" in codes
    assert "UNKNOWN_PRODUCT_REFERENCE" in codes
    assert "INVALID_QUANTITY" in codes
    assert "INCONSISTENT_SALES_VALUE" in codes
    assert "INVALID_PRICE" in codes

    i_df, i_rep = validate_inventory_csv(paths["inventory"].read_bytes(), valid_ids)
    assert i_rep.accepted_rows == 1
    assert i_rep.rejected_rows == 5
    assert i_rep.accepted_rows + i_rep.rejected_rows == i_rep.total_rows
    icodes = {i.code for i in i_rep.issues}
    assert "DUPLICATE_INVENTORY_RECORD" in icodes
    assert "UNKNOWN_PRODUCT_REFERENCE" in icodes
    assert "NEGATIVE_OR_INVALID_STOCK" in icodes
    assert "MISSING_COST" in icodes
    assert "NEGATIVE_OR_INVALID_LEAD_TIME" in icodes


def test_empty_header_missing_columns_and_encoding():
    _, empty_rep = validate_products_csv(b"")
    assert not empty_rep.valid

    _, hdr_rep = validate_sales_csv(b"transaction_id,date,product_id,quantity,selling_price,sales_value\n", {"SKU-1"})
    assert not hdr_rep.valid
    assert any(i.code == "HEADER_ONLY" for i in hdr_rep.issues)

    _, miss_rep = validate_inventory_csv(b"product_id,current_stock\nSKU-1,10\n", {"SKU-1"})
    assert not miss_rep.valid
    assert "unit_cost" in miss_rep.missing_columns

    # Invalid UTF-8 bytes
    _, enc_rep = validate_products_csv(b"\xff\xfe\x00\x80\x81")
    # latin-1 fallback decodes, so it fails cleanly on missing columns without crashing
    assert not enc_rep.valid


def test_invalid_upload_preserves_previous_valid_dataset(tmp_path):
    store = DatasetStore()
    demo_paths = generate_demo_datasets(output_dir=tmp_path / "demo")
    rep1 = store.ingest_datasets(
        sales_bytes=demo_paths["sales"].read_bytes(),
        inventory_bytes=demo_paths["inventory"].read_bytes(),
        products_bytes=demo_paths["products"].read_bytes(),
        is_demo=True,
    )
    assert rep1.is_valid
    assert len(store.products_df) == 50

    # Now attempt an upload with missing columns / invalid CSV
    rep2 = store.ingest_datasets(
        sales_bytes=b"bad,header\n1,2\n",
        inventory_bytes=b"bad,header\n1,2\n",
        products_bytes=b"bad,header\n1,2\n",
        is_demo=False,
    )
    assert not rep2.is_valid
    assert store.loaded is True
    assert store.is_demo is True
    assert len(store.products_df) == 50
