"""Send a short notification to the owner (Telegram bot). Never stops the pipeline: failures are printed and returned.

    python -m tools.notify "테스트"     # send a test message

Needs TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in .env (or GitHub Secrets). Without them it prints the message instead.
The token is never printed.
"""
import os
import sys

import requests


def send(text: str, session=None) -> bool:
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat:
        print(f"(알림 설정 없음: TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID) {text}")
        return False
    try:
        r = (session or requests).request("POST", f"https://api.telegram.org/bot{token}/sendMessage",
                                          data={"chat_id": chat, "text": text[:4000],
                                                "disable_web_page_preview": "true"}, timeout=20)
        if not r.ok:
            print(f"알림 실패: HTTP {r.status_code}")
        return r.ok
    except requests.RequestException as e:
        print(f"알림 실패: {type(e).__name__}")
        return False


if __name__ == "__main__":
    import pipeline.config  # noqa: F401  (loads .env)
    send(" ".join(sys.argv[1:]) or "팔레트키친 알림 테스트")
