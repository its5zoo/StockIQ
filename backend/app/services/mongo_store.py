from __future__ import annotations

import logging
from typing import Any, Optional
import pandas as pd
from pymongo import ASCENDING, MongoClient
from pymongo.errors import PyMongoError

from app.services.validator import REQUIRED_COLUMNS

logger = logging.getLogger(__name__)


class MongoPersistence:
    """Local MongoDB persistence layer for StockIQ business datasets and metadata."""

    def __init__(self, uri: str, db_name: str, timeout_ms: int = 2000) -> None:
        self.uri = uri
        self.db_name = db_name
        self.timeout_ms = timeout_ms
        self._client: Optional[MongoClient] = None
        self._indexes_ready = False

    def _get_db(self):
        if not self.uri:
            return None
        if self._client is None:
            self._client = MongoClient(self.uri, serverSelectionTimeoutMS=self.timeout_ms)
        return self._client[self.db_name]

    def ping(self) -> bool:
        try:
            db = self._get_db()
            if db is None:
                return False
            self._client.admin.command("ping")
            return True
        except Exception:
            return False

    def _ensure_indexes(self, db) -> None:
        if self._indexes_ready:
            return
        db["products"].create_index([("product_id", ASCENDING)], unique=True)
        db["sales"].create_index([("transaction_id", ASCENDING)], unique=True)
        db["sales"].create_index([("product_id", ASCENDING), ("date", ASCENDING)])
        db["inventory"].create_index([("product_id", ASCENDING)], unique=True)
        self._indexes_ready = True

    def save_workspace(
        self,
        products_df: pd.DataFrame,
        sales_df: pd.DataFrame,
        inventory_df: pd.DataFrame,
        meta_doc: dict[str, Any],
    ) -> bool:
        try:
            db = self._get_db()
            if db is None:
                return False
            self._ensure_indexes(db)

            def _clean_records(df: pd.DataFrame) -> list[dict[str, Any]]:
                if df.empty:
                    return []
                cleaned = df.where(pd.notnull(df), None)
                return cleaned.to_dict("records")

            # Replace active collections with validated records
            db["products"].delete_many({})
            prod_recs = _clean_records(products_df)
            if prod_recs:
                db["products"].insert_many(prod_recs)

            db["sales"].delete_many({})
            sales_recs = _clean_records(sales_df)
            if sales_recs:
                # Insert in batches for smooth handling of large CSVs
                batch_size = 5000
                for start in range(0, len(sales_recs), batch_size):
                    db["sales"].insert_many(sales_recs[start : start + batch_size])

            db["inventory"].delete_many({})
            inv_recs = _clean_records(inventory_df)
            if inv_recs:
                db["inventory"].insert_many(inv_recs)

            payload = {"_id": "active", **meta_doc}
            db["workspace_meta"].replace_one({"_id": "active"}, payload, upsert=True)
            return True
        except PyMongoError as exc:
            logger.warning("MongoDB save_workspace failed: %s", exc)
            return False
        except Exception as exc:
            logger.warning("Unexpected MongoDB error on save_workspace: %s", exc)
            return False

    def load_workspace(self) -> Optional[dict[str, Any]]:
        try:
            db = self._get_db()
            if db is None:
                return None
            meta = db["workspace_meta"].find_one({"_id": "active"})
            if not meta or not meta.get("loaded"):
                return None

            prod_docs = list(db["products"].find({}, {"_id": 0}))
            sales_docs = list(db["sales"].find({}, {"_id": 0}))
            inv_docs = list(db["inventory"].find({}, {"_id": 0}))

            products_df = pd.DataFrame(prod_docs, columns=REQUIRED_COLUMNS["products"])
            sales_df = pd.DataFrame(sales_docs, columns=REQUIRED_COLUMNS["sales"])
            inventory_df = pd.DataFrame(inv_docs, columns=REQUIRED_COLUMNS["inventory"])

            meta.pop("_id", None)
            return {
                "products_df": products_df,
                "sales_df": sales_df,
                "inventory_df": inventory_df,
                "meta": meta,
            }
        except Exception as exc:
            logger.warning("MongoDB load_workspace failed: %s", exc)
            return None

    def clear_workspace(self) -> bool:
        try:
            db = self._get_db()
            if db is None:
                return False
            db["products"].delete_many({})
            db["sales"].delete_many({})
            db["inventory"].delete_many({})
            db["workspace_meta"].delete_many({})
            return True
        except Exception as exc:
            logger.warning("MongoDB clear_workspace failed: %s", exc)
            return False
