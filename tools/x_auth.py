"""Get an X OAuth 2.0 user token for one of our accounts by logging in through the browser (PKCE). Values are never shown.

    python -m tools.x_auth --product dochi     # Dochi & Co. account -> .env X_DOCHI_OAUTH2_ACCESS_TOKEN, ..._REFRESH_TOKEN
    python -m tools.x_auth --product palette   # @palettekitchen_ again (e.g. to add media.write) -> X_OAUTH2_*

Why: the developer console's token button does not offer media.write (needed to attach screen recordings) and only
makes tokens for the developer's own account. Run it on the Mac: it opens the X consent page; log in as the account
that should post, press Authorize, and the page redirects to http://127.0.0.1:8000/callback (registered in the app's
settings), where this script receives the code and swaps it for tokens. Scopes: config/x.yaml auth.scopes.
Needs X_CLIENT_ID and X_CLIENT_SECRET in .env. After it, put the two new values into GitHub Secrets for Actions.
"""
import argparse
import base64
import hashlib
import secrets
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlencode, urlparse

import requests

from pipeline.config import load_settings, require
from tools.threads_api import set_env

PREFIX = {"palette": "X_", "dochi": "X_DOCHI_"}
AUTHORIZE = "https://x.com/i/oauth2/authorize"


def pkce_pair() -> tuple[str, str]:
    verifier = base64.urlsafe_b64encode(secrets.token_bytes(48)).rstrip(b"=").decode()
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    return verifier, challenge


def authorize_url(client_id: str, redirect: str, scopes: list[str], state: str, challenge: str) -> str:
    return AUTHORIZE + "?" + urlencode({"response_type": "code", "client_id": client_id, "redirect_uri": redirect,
                                        "scope": " ".join(scopes), "state": state, "code_challenge": challenge,
                                        "code_challenge_method": "S256"})


def wait_for_code(redirect: str, state: str, timeout: int = 300) -> str:
    u = urlparse(redirect)
    got = {}

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            q = parse_qs(urlparse(self.path).query)
            ok = q.get("state", [""])[0] == state and "code" in q
            got.update(code=q.get("code", [""])[0] if ok else "", error=q.get("error", [""])[0])
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(("<p>끝났어요. 이 창을 닫고 터미널로 돌아가세요.</p>" if ok else
                              "<p>허용되지 않았어요. 터미널을 보세요.</p>").encode())

        def log_message(self, *a):
            pass

    srv = HTTPServer((u.hostname, u.port), H)
    t = threading.Thread(target=srv.handle_request, daemon=True)
    t.start()
    t.join(timeout)
    srv.server_close()
    if not got.get("code"):
        sys.exit(f"코드를 받지 못했어요 ({got.get('error') or '시간 초과'}).")
    return got["code"]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--product", choices=sorted(PREFIX), required=True)
    a = ap.parse_args()
    cfg = load_settings("x")["auth"]
    env = require("X_CLIENT_ID", "X_CLIENT_SECRET")
    verifier, challenge = pkce_pair()
    state = secrets.token_urlsafe(16)
    url = authorize_url(env["X_CLIENT_ID"], cfg["redirect_uri"], cfg["scopes"], state, challenge)
    print("브라우저에서 X 허용 화면을 엽니다. 올릴 계정으로 로그인했는지 확인하고 '앱 승인하기'를 누르세요.")
    print("자동으로 안 열리면 이 주소를 브라우저에 붙여 넣으세요:\n" + url)
    webbrowser.open(url)
    code = wait_for_code(cfg["redirect_uri"], state)
    r = requests.post(load_settings("x")["token_url"], data={
        "grant_type": "authorization_code", "code": code, "redirect_uri": cfg["redirect_uri"],
        "code_verifier": verifier, "client_id": env["X_CLIENT_ID"]},
        auth=(env["X_CLIENT_ID"], env["X_CLIENT_SECRET"]), timeout=30)
    body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    if not r.ok or "access_token" not in body:
        sys.exit(f"토큰 교환 실패: HTTP {r.status_code} {body.get('error_description') or body.get('error') or ''}")
    p = PREFIX[a.product]
    set_env(f"{p}OAUTH2_ACCESS_TOKEN", body["access_token"])
    set_env(f"{p}OAUTH2_REFRESH_TOKEN", body.get("refresh_token", ""))
    me = requests.get("https://api.x.com/2/users/me", headers={"Authorization": f"Bearer {body['access_token']}"},
                      timeout=20).json().get("data", {})
    print(f"연결됨: @{me.get('username')} (스코프: {body.get('scope')})")
    print(f".env에 {p}OAUTH2_ACCESS_TOKEN, {p}OAUTH2_REFRESH_TOKEN 저장(값은 표시 안 함). GitHub Secrets에도 같은 이름으로 넣으세요.")


if __name__ == "__main__":
    main()
