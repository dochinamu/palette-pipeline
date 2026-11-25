"""Load secrets from .env (local) or environment (GitHub Actions) and YAML settings.

Never print secret values. Errors mention variable names only.
"""
import os
import sys
from pathlib import Path

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


def require(*names: str) -> dict:
    missing = [n for n in names if not os.environ.get(n)]
    if missing:
        sys.exit(f"Missing environment variables: {', '.join(missing)} "
                 f"(set them in .env locally or GitHub Secrets in Actions)")
    return {n: os.environ[n] for n in names}


def load_settings(name: str) -> dict:
    with open(ROOT / "config" / f"{name}.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)
