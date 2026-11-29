"""Check the Instagram token's expiry and refresh it before it runs out. Never prints the token.

    python -m tools.ig_token                  # status: valid, expiry, days left, scopes
    python -m tools.ig_token --refresh        # refresh now if fewer than token.refresh_days_before days remain
    python -m tools.ig_token --refresh --force
    python -m tools.ig_token --refresh --github   # also update the GitHub Actions secret IG_TOKEN (gh, via stdin)

publish.py and review.py call auto_refresh() first, so using them keeps the token fresh.
Facebook/Unified login tokens (EAA...): re-exchange with grant_type=fb_exchange_token (needs IG_APP_SECRET).
Instagram Login tokens: graph.instagram.com/refresh_access_token.
.env is only rewritten when the new token is valid, has the required scopes and does not expire sooner than the old one.
"""
import argparse
import os
import subprocess
import time
from datetime import datetime

import requests

from pipeline.collector import KST
from pipeline.config import ROOT, load_settings

ENV = ROOT / ".env"


def _env():
    from dotenv import dotenv_values
    return dotenv_values(ENV)


def _get(url, params, secrets):
    try:
        r = requests.get(url, params=params, timeout=30)
    except requests.RequestException as e:
        raise SystemExit(f"token: network error ({type(e).__name__})") from None
    j = r.json() if r.content else {}
    if not r.ok or "error" in j:
        msg = str((j.get("error") or {}).get("message", r.status_code))
        for s in secrets:
            if s:
                msg = msg.replace(s, "<secret>")
        raise SystemExit(f"token: HTTP {r.status_code} {msg}")
    return j


def inspect(token: str, cfg: dict, secret: str | None) -> dict:
    if not token.startswith("EAA"):
        # Instagram Login tokens have no debug_token; check that it works and leave expiry unknown.
        _get(f"https://graph.instagram.com/{cfg['api_version']}/me", {"fields": "user_id", "access_token": token}, [token])
        return {"valid": True, "expires_at": None, "data_access_expires_at": None, "scopes": None}
    if not secret:
        raise SystemExit("IG_APP_SECRET is not in .env (Meta app posts > App settings > Basic > App secret)")
    app_token = f"{cfg['app_id']}|{secret}"
    d = _get(f"https://graph.facebook.com/{cfg['api_version']}/debug_token",
             {"input_token": token, "access_token": app_token}, [token, secret])["data"]
    return {"valid": d.get("is_valid"), "expires_at": d.get("expires_at"),
            "data_access_expires_at": d.get("data_access_expires_at"), "scopes": d.get("scopes", [])}


def days_left(ts):
    return None if not ts else (ts - time.time()) / 86400


def fmt(ts):
    return "없음(만료 안 함)" if ts == 0 else ("알 수 없음" if ts is None else
                                       f"{datetime.fromtimestamp(ts, KST):%Y-%m-%d %H:%M} ({days_left(ts):.0f}일 남음)")


def exchange(token: str, cfg: dict, secret: str | None) -> str:
    if token.startswith("EAA"):
        j = _get(f"https://graph.facebook.com/{cfg['api_version']}/oauth/access_token",
                 {"grant_type": "fb_exchange_token", "client_id": cfg["app_id"], "client_secret": secret,
                  "fb_exchange_token": token}, [token, secret])
    else:
        j = _get("https://graph.instagram.com/refresh_access_token",
                 {"grant_type": "ig_refresh_token", "access_token": token}, [token])
    return j["access_token"]


def write_env_token(new: str):
    lines = ENV.read_text(encoding="utf-8").splitlines(keepends=True)
    out, done = [], False
    for ln in lines:
        if ln.split("=", 1)[0].strip() == "IG_TOKEN":
            out.append(f"IG_TOKEN={new}\n")
            done = True
        else:
            out.append(ln)
    if not done:
        out.append(f"IG_TOKEN={new}\n")
    tmp = ENV.with_name(".env.tmp")
    tmp.write_text("".join(out), encoding="utf-8")
    os.chmod(tmp, 0o600)
    os.replace(tmp, ENV)
    os.environ["IG_TOKEN"] = new  # this process (publish/review) uses the new token right away


def refresh(force=False, github=False, quiet=False) -> dict:
    cfg = load_settings("instagram")
    env = _env()
    token, secret = env.get("IG_TOKEN") or "", env.get("IG_APP_SECRET")
    if not token:
        raise SystemExit("IG_TOKEN is not in .env")
    old = inspect(token, cfg, secret)
    left = days_left(old["expires_at"])
    need = force or (left is not None and left < cfg["token"]["refresh_days_before"]) or (
        old["expires_at"] is None and not token.startswith("EAA"))
    if not need:
        if not quiet:
            print(f"갱신 필요 없음: 만료 {fmt(old['expires_at'])}")
        return {"refreshed": False, **old}
    new = exchange(token, cfg, secret)
    info = inspect(new, cfg, secret)
    missing = [s for s in cfg["token"]["required_scopes"] if info["scopes"] is not None and s not in info["scopes"]]
    if not info["valid"] or missing:
        raise SystemExit(f"새 토큰을 쓰지 않음: valid={info['valid']} 빠진 권한={missing}. .env는 그대로")
    if old["expires_at"] and info["expires_at"] not in (0, None) and info["expires_at"] < old["expires_at"]:
        raise SystemExit("새 토큰이 더 빨리 만료돼서 쓰지 않음. .env는 그대로")
    if new == token and info["expires_at"] == old["expires_at"]:
        print(f"Meta가 같은 토큰과 같은 만료일을 돌려줌 ({fmt(info['expires_at'])}). 대시보드에서 토큰 생성을 다시 눌러야 연장돼요.")
        return {"refreshed": False, **info}
    write_env_token(new)
    print(f"토큰 갱신: 만료 {fmt(old['expires_at'])} → {fmt(info['expires_at'])}. .env 업데이트")
    if github:
        r = subprocess.run(["gh", "secret", "set", "IG_TOKEN"], input=new, text=True, capture_output=True, cwd=ROOT)
        print("GitHub secret IG_TOKEN 업데이트" if r.returncode == 0 else f"GitHub secret 업데이트 실패 (exit {r.returncode})")
    else:
        print("GitHub Actions에서도 쓰면: python -m tools.ig_token --refresh --github 또는 Secrets에서 IG_TOKEN 바꾸기")
    return {"refreshed": True, **info}


def auto_refresh():
    """Called by publish.py / review.py. Never blocks the main task on a missing app secret."""
    if not _env().get("IG_APP_SECRET") and (_env().get("IG_TOKEN") or "").startswith("EAA"):
        print("(토큰 만료 점검 건너뜀: .env에 IG_APP_SECRET 없음)")
        return
    refresh(quiet=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--github", action="store_true")
    a = ap.parse_args()
    if a.refresh:
        refresh(force=a.force, github=a.github)
        return
    cfg = load_settings("instagram")
    env = _env()
    info = inspect(env.get("IG_TOKEN") or "", cfg, env.get("IG_APP_SECRET"))
    print(f"유효: {info['valid']}")
    print(f"토큰 만료: {fmt(info['expires_at'])}")
    print(f"데이터 접근 만료: {fmt(info['data_access_expires_at'])}")
    if info["scopes"] is not None:
        need = cfg["token"]["required_scopes"]
        print("필요 권한: " + ", ".join(f"{s} {'O' if s in info['scopes'] else 'X'}" for s in need))


if __name__ == "__main__":
    main()
