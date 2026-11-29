"""Small Instagram Graph client shared by tools/publish.py and tools/review.py.

Token safety: the token is never printed. Errors show the endpoint label, HTTP status and Meta's error
message only (no URLs, since GET calls carry the token in the query). Network exceptions are reduced to
their class name for the same reason.
"""
import os

import requests

from pipeline.config import load_settings, require


class IGError(SystemExit):
    pass


class IG:
    def __init__(self):
        self.cfg = load_settings("instagram")
        env = require("IG_TOKEN", "IG_USER_ID")
        self._token = env["IG_TOKEN"]
        self.user_id = env["IG_USER_ID"].strip()
        if not self.user_id.isdigit():
            raise IGError(f"IG_USER_ID in .env is not all digits ({len(self.user_id)} chars); fix the value")
        self.login = "facebook_login" if self._token.startswith("EAA") else "instagram_login"
        self.base = f'{self.cfg["hosts"][self.login]}/{self.cfg["api_version"]}'

    # -- low level -------------------------------------------------------------------------------
    def _call(self, method, label, url, **kw):
        try:
            r = requests.request(method, url, timeout=kw.pop("timeout", 60), **kw)
        except requests.RequestException as e:
            raise IGError(f"{label}: network error ({type(e).__name__})") from None
        try:
            body = r.json()
        except ValueError:
            body = {}
        if not r.ok or (isinstance(body, dict) and "error" in body):
            err = body.get("error", {}) if isinstance(body, dict) else {}
            msg = err.get("message") or (r.text[:200] if not err else "")
            msg = msg.replace(self._token, "<token>")
            raise IGError(f"{label}: HTTP {r.status_code} code={err.get('code')} "
                          f"subcode={err.get('error_subcode')} {msg}")
        return body

    def get(self, label, path, **params):
        return self._call("GET", label, f"{self.base}/{path}", params={**params, "access_token": self._token})

    def post(self, label, path, **data):
        return self._call("POST", label, f"{self.base}/{path}", data={**data, "access_token": self._token})

    def upload_binary(self, label, uri, path):
        size = os.path.getsize(path)
        with open(path, "rb") as f:
            return self._call("POST", label, uri, data=f, timeout=600, headers={
                "Authorization": f"OAuth {self._token}", "offset": "0", "file_size": str(size)})

    # -- helpers ---------------------------------------------------------------------------------
    def account(self):
        if self.login == "instagram_login":
            me = self.get("me", "me", fields="user_id,username,account_type,media_count,followers_count")
            return {"user_id": me.get("user_id"), "username": me.get("username"),
                    "account_type": me.get("account_type"), "media_count": me.get("media_count"),
                    "followers_count": me.get("followers_count")}
        me = self.get("account", self.user_id, fields="id,username,media_count,followers_count")
        return {"user_id": me.get("id"), "username": me.get("username"), "account_type": None,
                "media_count": me.get("media_count"), "followers_count": me.get("followers_count")}

    def publishing_limit(self):
        d = self.get("content_publishing_limit", f"{self.user_id}/content_publishing_limit",
                     fields="config,quota_usage")
        row = (d.get("data") or [{}])[0]
        return {"quota_usage": row.get("quota_usage"), "config": row.get("config")}
