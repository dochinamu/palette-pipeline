"""Small Threads API client (graph.threads.net) for tools/threads_post.py and pipeline/reviewer.py.

    python -m tools.threads_api --check      # who the token belongs to, publishing quota; posts nothing
    python -m tools.threads_api --refresh    # swap the long-lived token for a fresh 60-day one and update .env

Token safety (same rules as tools/ig_api.py): the token is never printed. Errors show the endpoint label,
HTTP status and Meta's message only, with the token masked. No URLs in errors, since GET calls carry the token.
Needs THREADS_TOKEN and THREADS_USER_ID in .env. Settings: config/threads.yaml.
"""
import argparse
import json
import re

import requests

from pipeline.config import ROOT, load_settings, require


class ThreadsError(SystemExit):
    pass


class Threads:
    def __init__(self, session=None):
        self.cfg = load_settings("threads")
        env = require("THREADS_TOKEN", "THREADS_USER_ID")
        self._token = env["THREADS_TOKEN"].strip()
        self.user_id = env["THREADS_USER_ID"].strip()
        if not self.user_id.isdigit():
            raise ThreadsError(f"THREADS_USER_ID in .env is not all digits ({len(self.user_id)} chars); fix the value")
        self.base = f'{self.cfg["host"]}/{self.cfg["api_version"]}'
        self.http = session or requests

    # -- low level -------------------------------------------------------------------------------
    def _call(self, method, label, url, **kw):
        try:
            r = self.http.request(method, url, timeout=kw.pop("timeout", 60), **kw)
        except requests.RequestException as e:
            raise ThreadsError(f"{label}: network error ({type(e).__name__})") from None
        try:
            body = r.json()
        except ValueError:
            body = {}
        if not r.ok or (isinstance(body, dict) and "error" in body):
            err = body.get("error", {}) if isinstance(body, dict) else {}
            msg = err.get("message") or (r.text[:200] if not err else "")
            msg = msg.replace(self._token, "<token>")
            raise ThreadsError(f"{label}: HTTP {r.status_code} code={err.get('code')} "
                               f"subcode={err.get('error_subcode')} {msg}")
        return body

    def get(self, label, path, **params):
        return self._call("GET", label, f"{self.base}/{path}", params={**params, "access_token": self._token})

    def post(self, label, path, **data):
        return self._call("POST", label, f"{self.base}/{path}", data={**data, "access_token": self._token})

    # -- helpers ---------------------------------------------------------------------------------
    def me(self) -> dict:
        return self.get("me", "me", fields="id,username")

    def publishing_limit(self) -> dict:
        d = self.get("publishing limit", f"{self.user_id}/threads_publishing_limit", fields="quota_usage,config")
        row = (d.get("data") or [{}])[0]
        return {"quota_usage": row.get("quota_usage"), "config": row.get("config")}

    def create_text(self, text: str, link_attachment: str | None = None, reply_to_id: str | None = None) -> str:
        data = {"media_type": "TEXT", "text": text}
        if link_attachment:
            data["link_attachment"] = link_attachment
        if reply_to_id:
            data["reply_to_id"] = reply_to_id
        return self.post("create text container", f"{self.user_id}/threads", **data)["id"]

    def publish(self, creation_id: str) -> str:
        return self.post("publish", f"{self.user_id}/threads_publish", creation_id=creation_id)["id"]

    def media(self, media_id: str) -> dict:
        return self.get("media info", media_id,
                        fields="id,permalink,timestamp,text,media_type,link_attachment_url,shortcode")

    def my_posts(self, limit: int) -> list[dict]:
        d = self.get("my threads", f"{self.user_id}/threads",
                     fields="id,permalink,timestamp,text,media_type,link_attachment_url", limit=limit)
        return d.get("data", [])

    def media_insights(self, media_id: str, metrics: list[str]) -> tuple[dict, dict]:
        """Returns (values, skipped). One bad metric is retried alone so it does not lose the rest."""
        def one(ms):
            d = self.get(f"insights {media_id}", f"{media_id}/insights", metric=",".join(ms))
            out = {}
            for row in d.get("data", []):
                vals = row.get("values") or []
                out[row["name"]] = vals[0].get("value") if vals else (row.get("total_value") or {}).get("value")
            return out
        try:
            return one(metrics), {}
        except ThreadsError:
            got, skipped = {}, {}
            for m in metrics:
                try:
                    got.update(one([m]))
                except ThreadsError as e:
                    skipped[m] = str(e)
            return got, skipped

    def user_insights(self, metrics: list[str], since: int | None = None, until: int | None = None) -> tuple[dict, dict]:
        got, skipped = {}, {}
        for m in metrics:
            params = {"metric": m}
            if since and m != "followers_count":
                params.update(since=since, until=until)
            try:
                d = self.get(f"user insights {m}", f"{self.user_id}/threads_insights", **params)
            except ThreadsError as e:
                skipped[m] = str(e)
                continue
            for row in d.get("data", []):
                tv = row.get("total_value") or {}
                if "value" in tv:
                    got[row["name"]] = tv["value"]
                    if tv.get("link_total_values"):
                        got[row["name"] + "_by_link"] = tv["link_total_values"]
                else:
                    got[row["name"]] = sum(v.get("value", 0) for v in row.get("values") or [])
        return got, skipped

    def refresh(self) -> tuple[str, int]:
        d = self._call("GET", "refresh token", f'{self.cfg["host"]}/refresh_access_token',
                       params={"grant_type": "th_refresh_token", "access_token": self._token})
        return d["access_token"], int(d.get("expires_in", 0))


def replace_env_token(new_token: str) -> None:
    """Rewrite the THREADS_TOKEN line in .env without printing the value."""
    path = ROOT / ".env"
    text = path.read_text(encoding="utf-8")
    if not re.search(r"^THREADS_TOKEN=.*$", text, flags=re.M):
        raise SystemExit("THREADS_TOKEN line not found in .env")
    path.write_text(re.sub(r"^THREADS_TOKEN=.*$", f"THREADS_TOKEN={new_token}", text, flags=re.M), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--check", action="store_true")
    g.add_argument("--refresh", action="store_true")
    args = ap.parse_args()
    th = Threads()
    if args.check:
        me = th.me()
        print(json.dumps({"account": me, "THREADS_USER_ID_matches": str(me.get("id")) == th.user_id,
                          "publishing_limit": th.publishing_limit()}, ensure_ascii=False, indent=2))
    else:
        token, expires_in = th.refresh()
        replace_env_token(token)
        print(f"THREADS_TOKEN in .env replaced (valid about {expires_in // 86400} days). Value not shown.")


if __name__ == "__main__":
    main()
