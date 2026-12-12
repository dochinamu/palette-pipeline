"""Put a card PNG at a public URL so Instagram can fetch it (Meta downloads images by URL).

Uses the app's Supabase Storage, public bucket set in config/instagram.yaml publish.image_host
(default "pipeline-cards"). Needs SUPABASE_SERVICE_ROLE_KEY in .env. Instagram's publishing API takes JPEG only,
so PNG cards are converted to a JPEG (quality 95) next to the PNG before upload. The bucket is created on first use
(public read, PNG/JPEG only, 8 MB limit); objects are named <week>/<file> and overwritten if posted again.
Nothing else in the app's Supabase is touched.
"""
from pathlib import Path

import requests

from pipeline.config import load_settings, require
from pipeline.experiment import cfg


class HostError(SystemExit):
    pass


def _base() -> str:
    return cfg()["app"]["supabase_url"].rstrip("/")


def _headers(key: str, **extra) -> dict:
    return {"apikey": key, "Authorization": f"Bearer {key}", **extra}


def _check(r, label: str, key: str):
    if not r.ok:
        raise HostError(f"{label}: HTTP {r.status_code} {r.text[:200].replace(key, '<key>')}")
    return r


def bucket_name() -> str:
    return load_settings("instagram")["publish"].get("image_host") or "pipeline-cards"


def ensure_bucket(session=None) -> str:
    key = require("SUPABASE_SERVICE_ROLE_KEY")["SUPABASE_SERVICE_ROLE_KEY"]
    http = session or requests
    name = bucket_name()
    r = http.request("GET", f"{_base()}/storage/v1/bucket/{name}", headers=_headers(key), timeout=30)
    if r.ok:
        return name
    _check(http.request("POST", f"{_base()}/storage/v1/bucket", headers=_headers(key), timeout=30,
                        json={"id": name, "name": name, "public": True, "file_size_limit": 8 * 1024 * 1024,
                              "allowed_mime_types": ["image/png", "image/jpeg"]}), "create bucket", key)
    return name


def as_jpeg(path: Path) -> Path:
    if path.suffix.lower() in (".jpg", ".jpeg"):
        return path
    from PIL import Image
    out = path.with_suffix(".jpg")
    Image.open(path).convert("RGB").save(out, "JPEG", quality=95)
    return out


def upload(path: Path, object_name: str, session=None) -> str:
    """Upload (or overwrite) as JPEG and return the public URL."""
    key = require("SUPABASE_SERVICE_ROLE_KEY")["SUPABASE_SERVICE_ROLE_KEY"]
    path = as_jpeg(path)
    object_name = str(Path(object_name).with_suffix(".jpg"))
    http = session or requests
    name = ensure_bucket(session=http)
    ctype = "image/jpeg"
    _check(http.request("POST", f"{_base()}/storage/v1/object/{name}/{object_name}", timeout=120,
                        headers=_headers(key, **{"Content-Type": ctype, "x-upsert": "true"}),
                        data=path.read_bytes()), f"upload {object_name}", key)
    url = f"{_base()}/storage/v1/object/public/{name}/{object_name}"
    _check(http.request("HEAD", url, timeout=30), "public URL check", key)
    return url
