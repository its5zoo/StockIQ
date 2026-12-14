from __future__ import annotations

from app.services.data_generator import generate_demo_datasets
from app.services.mongo_store import MongoPersistence
from app.services.store import DatasetStore


def test_mongodb_persistence_roundtrip_and_reset(tmp_path):
    mongo = MongoPersistence("mongodb://127.0.0.1:27017", "stockiq_test")
    assert mongo.ping() is True
    mongo.clear_workspace()

    paths = generate_demo_datasets(output_dir=tmp_path)
    store1 = DatasetStore(mongo=mongo)
    rep = store1.ingest_datasets(
        sales_bytes=paths["sales"].read_bytes(),
        inventory_bytes=paths["inventory"].read_bytes(),
        products_bytes=paths["products"].read_bytes(),
        is_demo=False,
        dataset_label="Mongo Test Upload",
    )
    assert rep.is_valid is True

    # Simulate server restart: brand-new DatasetStore loading from MongoDB
    store2 = DatasetStore(mongo=mongo)
    assert store2.loaded is False
    restored = store2.load_from_persistence()
    assert restored is True
    assert store2.loaded is True
    assert len(store2.products_df) == 50
    assert len(store2.inventory_df) == 50
    assert len(store2.sales_df) > 5000
    assert store2.validation_report is not None

    # Failed upload must preserve MongoDB-backed valid dataset
    bad_rep = store2.ingest_datasets(
        sales_bytes=b"bad,col\n1,2\n",
        inventory_bytes=b"bad,col\n1,2\n",
        products_bytes=b"bad,col\n1,2\n",
    )
    assert bad_rep.is_valid is False
    store3 = DatasetStore(mongo=mongo)
    assert store3.load_from_persistence() is True
    assert len(store3.products_df) == 50

    # Reset clears both memory and MongoDB
    store3.reset()
    assert store3.loaded is False
    store4 = DatasetStore(mongo=mongo)
    assert store4.load_from_persistence() is False
