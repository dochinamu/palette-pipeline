"""Record the HiAPI balance (USD) into a run's run.json, so each reel's generation cost is measured, not guessed.

    python -m tools.hiapi_balance --run runs/<run> --label before_clone
"""
import argparse
import os

import requests

from pipeline.config import require
from pipeline.reels_common import log_stage, run_dir


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run")
    ap.add_argument("--label", default="check")
    args = ap.parse_args()
    key = require("HIAPI_API_KEY")["HIAPI_API_KEY"]
    r = requests.get("https://api.hiapi.ai/v1/account/balance", headers={"Authorization": f"Bearer {key}"}, timeout=20)
    if not r.ok:
        raise SystemExit(f"HiAPI balance -> {r.status_code}")
    d = r.json()
    print(f"balance ${d['balance_usd']}, used ${d['used_usd']} since signup")
    if args.run:
        log_stage(run_dir(args.run), "hiapi_balance", label=args.label, balance_usd=d["balance_usd"], used_usd=d["used_usd"])


if __name__ == "__main__":
    main()
