"""Thin Notion API client shared by all stages.

Uses API version 2025-09-03, where rows live in a *data source* inside a database.
NOTION_DB_ID may hold either the database ID or the data source ID; both work.
Property names and Status values must match the DB exactly.
"""
import requests

API = "https://api.notion.com/v1"
VERSION = "2025-09-03"

STATUSES = ("collected", "picked", "generated", "approved", "posted", "rejected")


class NotionError(RuntimeError):
    pass


class Notion:
    def __init__(self, token: str, db_id: str):
        self._s = requests.Session()
        self._s.headers.update({
            "Authorization": f"Bearer {token}",
            "Notion-Version": VERSION,
            "Content-Type": "application/json",
        })
        self.data_source_id = self._resolve_data_source(db_id)

    def _call(self, method: str, path: str, **kw) -> dict:
        r = self._s.request(method, API + path, timeout=30, **kw)
        if not r.ok:
            try:
                msg = r.json().get("message", "")
            except ValueError:
                msg = r.text[:200]
            raise NotionError(f"Notion {method} {path} -> {r.status_code}: {msg}")
        return r.json()

    def _resolve_data_source(self, db_id: str) -> str:
        try:
            db = self._call("GET", f"/databases/{db_id}")
            sources = db.get("data_sources") or []
            if sources:
                return sources[0]["id"]
        except NotionError:
            pass
        try:
            return self._call("GET", f"/data_sources/{db_id}")["id"]
        except NotionError as e:
            raise NotionError(
                f"{e}\nCould not open the database. Check NOTION_DB_ID and that the "
                f"palette-pipeline integration is added under the DB's ... > Connections."
            ) from None

    def query(self, filter: dict | None = None) -> list[dict]:
        """Return all pages matching the filter (handles pagination)."""
        pages, cursor = [], None
        while True:
            body = {"page_size": 100}
            if filter:
                body["filter"] = filter
            if cursor:
                body["start_cursor"] = cursor
            res = self._call("POST", f"/data_sources/{self.data_source_id}/query", json=body)
            pages += res["results"]
            if not res.get("has_more"):
                return pages
            cursor = res["next_cursor"]

    def by_status(self, status: str) -> list[dict]:
        assert status in STATUSES, status
        return self.query({"property": "Status", "select": {"equals": status}})

    def create(self, properties: dict) -> dict:
        return self._call("POST", "/pages", json={
            "parent": {"type": "data_source_id", "data_source_id": self.data_source_id},
            "properties": properties,
        })

    def update(self, page_id: str, properties: dict) -> dict:
        return self._call("PATCH", f"/pages/{page_id}", json={
            "properties": properties,
        })


# Property builders
def title(text: str) -> dict:
    return {"title": [{"text": {"content": text[:2000]}}]}

def rich_text(text: str) -> dict:
    return {"rich_text": [{"text": {"content": text[:2000]}}]}

def url(u: str) -> dict:
    return {"url": u}

def number(n) -> dict:
    return {"number": n}

def select(name: str) -> dict:
    return {"select": {"name": name}}

def date(start: str) -> dict:
    return {"date": {"start": start}}
