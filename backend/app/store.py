"""Tiny table store: Supabase when configured, otherwise a local JSON file.

Both expose the same four calls so the rest of the app doesn't care which is live.
Tables match supabase/schema.sql.
"""
from __future__ import annotations

import json
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

from . import config

TABLES = ["users", "profiles", "missions", "activities", "receipts", "commitments", "friendships"]


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class LocalStore:
    def __init__(self, path: str):
        self.path = Path(path)
        self.lock = threading.Lock()
        self.data = json.loads(self.path.read_text()) if self.path.exists() else {}
        for t in TABLES:
            self.data.setdefault(t, [])

    def _save(self):
        self.path.write_text(json.dumps(self.data, indent=1))

    def insert(self, table: str, row: dict) -> dict:
        row = {"id": str(uuid.uuid4()), "created_at": now_iso(), **row}
        with self.lock:
            self.data[table].append(row)
            self._save()
        return row

    def select(self, table: str, **eq) -> list[dict]:
        rows = [r for r in self.data[table] if all(r.get(k) == v for k, v in eq.items())]
        return sorted(rows, key=lambda r: r.get("created_at", ""))

    def update(self, table: str, row_id: str, patch: dict) -> dict | None:
        with self.lock:
            for r in self.data[table]:
                if r["id"] == row_id:
                    r.update(patch)
                    self._save()
                    return r
        return None

    def delete(self, table: str, **eq) -> None:
        with self.lock:
            self.data[table] = [r for r in self.data[table] if not all(r.get(k) == v for k, v in eq.items())]
            self._save()


class SupabaseStore:
    def __init__(self, url: str, key: str):
        from supabase import create_client

        self.client = create_client(url, key)

    def insert(self, table: str, row: dict) -> dict:
        return self.client.table(table).insert(row).execute().data[0]

    def select(self, table: str, **eq) -> list[dict]:
        q = self.client.table(table).select("*")
        for k, v in eq.items():
            q = q.eq(k, v)
        return q.order("created_at").execute().data

    def update(self, table: str, row_id: str, patch: dict) -> dict | None:
        data = self.client.table(table).update(patch).eq("id", row_id).execute().data
        return data[0] if data else None

    def delete(self, table: str, **eq) -> None:
        q = self.client.table(table).delete()
        for k, v in eq.items():
            q = q.eq(k, v)
        q.execute()


def make_store():
    if config.SUPABASE_URL and config.SUPABASE_SERVICE_KEY:
        return SupabaseStore(config.SUPABASE_URL, config.SUPABASE_SERVICE_KEY)
    return LocalStore(config.LOCAL_DB_PATH)


store = make_store()
