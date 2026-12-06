"""Small X (Twitter) API v2 client for tools/x_post.py (and later the reviewer).

    python -m tools.x_api --check      # who the token belongs to; posts nothing (one small paid read)

Auth: OAuth 2.0 user token (X_OAUTH2_ACCESS_TOKEN), refreshed with X_OAUTH2_REFRESH_TOKEN when it expires.
X rotates the refresh token on every refresh, so both new values are written back to .env at once (values never
printed). Errors show the endpoint label, HTTP status and X's message only, with tokens masked.
Settings: config/x.yaml.
"""
import argparse
import os
import re
import subprocess

import requests

from pipeline.config import load_settings, require
from tools.threads_api import set_env

URL_RE = re.compile(r"https?://\S+")


class XError(SystemExit):
    pass


def persist_github_secrets(values: dict) -> None:
    """In GitHub Actions (.github/workflows/x-*.yml) a refresh must also replace the repository secrets: X rotates the
    refresh token, so the old secret stops working. Needs GH_PAT (fine-grained token for this repository with
    "Secrets: read and write"). Values go to gh on stdin and are never printed. Outside Actions this does nothing."""
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return
    pat, repo = os.environ.get("GH_PAT"), os.environ.get("GITHUB_REPOSITORY")
    if not pat or not repo:
        raise XError("X 토큰을 갱신했지만 GH_PAT이 없어 GitHub Secrets에 저장하지 못했어요. 다음 실행부터 X 인증이 실패해요.")
    for name, value in values.items():
        r = subprocess.run(["gh", "secret", "set", name, "--repo", repo], input=value, text=True, capture_output=True,
                           env={**os.environ, "GH_TOKEN": pat})
        if r.returncode:
            raise XError(f"GitHub secret {name} 저장 실패 (gh exit {r.returncode}). 새 토큰은 이번 실행에만 있어요.")


def weighted_length(text: str, url_weight: int = 23) -> int:
    """X's weighted count: URLs count url_weight; Latin, general punctuation and similar count 1; others (Korean,
    CJK, emoji) count 2. Close to twitter-text; it errs long, never short, for Korean text."""
    n = 0
    for part in URL_RE.split(text):
        for ch in part:
            o = ord(ch)
            light = (o <= 0x10FF or 0x2000 <= o <= 0x200D or 0x2010 <= o <= 0x201F or 0x2032 <= o <= 0x2037)
            n += 1 if light else 2
    return n + url_weight * len(URL_RE.findall(text))


class X:
    def __init__(self, session=None, prefix: str = "X_"):
        """prefix picks the account: "X_" = @palettekitchen_, "X_DOCHI_" = the Dochi & Co. account (docs/tasks/dochi_x.md).
        The developer app (X_CLIENT_ID, X_CLIENT_SECRET) is shared."""
        self.cfg = load_settings("x")
        self.prefix = prefix
        self.k_access, self.k_refresh = f"{prefix}OAUTH2_ACCESS_TOKEN", f"{prefix}OAUTH2_REFRESH_TOKEN"
        env = require(self.k_access, self.k_refresh, "X_CLIENT_ID", "X_CLIENT_SECRET")
        self._access = env[self.k_access].strip()
        self._refresh = env[self.k_refresh].strip()
        self._client_id = env["X_CLIENT_ID"].strip()
        self._client_secret = env["X_CLIENT_SECRET"].strip()
        self.http = session or requests

    def _mask(self, s: str) -> str:
        for t in (self._access, self._refresh, self._client_secret):
            if t:
                s = s.replace(t, "<secret>")
        return s

    def _send(self, method, label, url, **kw):
        try:
            r = self.http.request(method, url, timeout=kw.pop("timeout", 30), **kw)
        except requests.RequestException as e:
            raise XError(f"{label}: network error ({type(e).__name__})") from None
        try:
            body = r.json()
        except ValueError:
            body = {}
        return r, body

    @staticmethod
    def _message(body) -> str:
        if not isinstance(body, dict):
            return ""
        if body.get("errors"):
            return "; ".join(str(e.get("message") or e.get("detail") or e) for e in body["errors"])[:300]
        return str(body.get("detail") or body.get("title") or body.get("error_description") or body.get("error") or "")[:300]

    def _call(self, method, label, path, retried=False, **kw):
        headers = {"Authorization": f"Bearer {self._access}"}
        r, body = self._send(method, label, f'{self.cfg["host"]}{path}', headers=headers, **kw)
        if r.status_code == 401 and not retried:   # access token expired (about 2 h): refresh once, try again
            self.refresh()
            return self._call(method, label, path, retried=True, **kw)
        if not r.ok or (isinstance(body, dict) and body.get("errors") and not body.get("data")):
            raise XError(f"{label}: HTTP {r.status_code} {self._mask(self._message(body))}")
        return body

    def refresh(self) -> None:
        r, body = self._send("POST", "refresh token", self.cfg["token_url"],
                             data={"grant_type": "refresh_token", "refresh_token": self._refresh,
                                   "client_id": self._client_id},
                             auth=(self._client_id, self._client_secret))
        if not r.ok or "access_token" not in body:
            raise XError(f"refresh token: HTTP {r.status_code} {self._mask(self._message(body))} "
                         "(if the refresh token was already used or revoked, make a new token in the console)")
        self._access = body["access_token"]
        self._refresh = body.get("refresh_token", self._refresh)
        set_env(self.k_access, self._access)
        set_env(self.k_refresh, self._refresh)
        os.environ[self.k_access], os.environ[self.k_refresh] = self._access, self._refresh
        persist_github_secrets({self.k_access: self._access, self.k_refresh: self._refresh})
        print("  X 토큰을 갱신해서 .env에 저장했어요 (값은 표시 안 함)")

    # -- helpers ---------------------------------------------------------------------------------
    def me(self) -> dict:
        return self._call("GET", "me", "/2/users/me").get("data", {})

    def create_post(self, text: str, media_ids: list[str] | None = None, reply_to: str | None = None) -> str:
        body = {"text": text}
        if media_ids:
            body["media"] = {"media_ids": media_ids}
        if reply_to:      # our own thread only: the next part of a post goes under the previous part
            body["reply"] = {"in_reply_to_tweet_id": reply_to}
        return self._call("POST", "create post", "/2/tweets", json=body)["data"]["id"]

    def upload_video(self, path, category: str = "tweet_video", chunk: int = 4 * 1024 * 1024, sleep=None) -> str:
        """v2 chunked upload (docs.x.com media quickstart, read 2026-12-06): initialize (JSON), append (multipart
        media + segment_index), finalize, then poll status until succeeded. Needs the media.write scope."""
        import time
        from pathlib import Path
        sleep = sleep or time.sleep
        data = Path(path).read_bytes()
        mid = self._call("POST", "media init", "/2/media/upload/initialize",
                         json={"media_type": "video/mp4", "total_bytes": len(data), "media_category": category})["data"]["id"]
        for i in range(0, len(data), chunk):
            self._call("POST", "media append", f"/2/media/upload/{mid}/append",
                       data={"segment_index": str(i // chunk)}, files={"media": ("chunk.mp4", data[i:i + chunk], "video/mp4")})
        info = (self._call("POST", "media finalize", f"/2/media/upload/{mid}/finalize").get("data") or {}).get("processing_info")
        for _ in range(60):
            if not info or info.get("state") == "succeeded":
                return mid
            if info.get("state") == "failed":
                raise XError(f"media processing failed: {(info.get('error') or {}).get('message', '')}")
            sleep(max(1, int(info.get("check_after_secs") or 2)))
            info = (self._call("GET", "media status", "/2/media/upload",
                               params={"command": "STATUS", "media_id": mid}).get("data") or {}).get("processing_info")
        raise XError("media processing did not finish in time")

    def delete_post(self, tweet_id: str) -> bool:
        return bool(self._call("DELETE", "delete post", f"/2/tweets/{tweet_id}").get("data", {}).get("deleted"))

    def posts(self, ids: list[str]) -> list[dict]:
        if not ids:
            return []
        d = self._call("GET", "posts", "/2/tweets", params={"ids": ",".join(ids),
                                                           "tweet.fields": "created_at,public_metrics"})
        return d.get("data", [])

    # -- reading other people's public posts (scout; see config/x.yaml scout and docs/tasks/x_pipeline.md) ------------
    POST_FIELDS = "created_at,public_metrics,author_id,lang"
    USER_FIELDS = "username,public_metrics"

    @staticmethod
    def _join(body: dict) -> list[dict]:
        users = {u["id"]: u for u in (body.get("includes") or {}).get("users", [])}
        out = []
        for t in body.get("data") or []:
            u = users.get(t.get("author_id"), {})
            out.append({"id": t["id"], "text": t.get("text", ""), "created_at": t.get("created_at"),
                        "lang": t.get("lang"), "metrics": t.get("public_metrics") or {},
                        "author_id": t.get("author_id"), "username": u.get("username"),
                        "followers": (u.get("public_metrics") or {}).get("followers_count")})
        return out

    def search_recent(self, query: str, max_results: int = 10, next_token: str | None = None) -> tuple[list[dict], str | None]:
        """Recent search (last 7 days). Billed per post returned. Returns (posts, next_token)."""
        params = {"query": query, "max_results": max(10, min(100, max_results)), "tweet.fields": self.POST_FIELDS,
                  "expansions": "author_id", "user.fields": self.USER_FIELDS}
        if next_token:
            params["next_token"] = next_token
        body = self._call("GET", "search recent", "/2/tweets/search/recent", params=params)
        return self._join(body), (body.get("meta") or {}).get("next_token")

    def lookup(self, ids: list[str]) -> list[dict]:
        """Posts by id with author info (links the owner adds by hand). Billed per post returned."""
        if not ids:
            return []
        body = self._call("GET", "lookup", "/2/tweets", params={"ids": ",".join(ids[:100]), "tweet.fields": self.POST_FIELDS,
                                                               "expansions": "author_id", "user.fields": self.USER_FIELDS})
        return self._join(body)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", required=True)
    ap.parse_args()
    me = X().me()
    print(f"연결됨: @{me.get('username')} (id {me.get('id')})")


if __name__ == "__main__":
    main()
