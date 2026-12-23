"""HTTP adapter settings, read from environment variables with local-dev defaults (TD-016)."""
import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

ENGINE_CONFIG = Path(os.environ.get("ENGINE_CONFIG", REPO_ROOT / "config.json"))
CORS_ORIGINS = [
    o.strip() for o in os.environ.get("CORS_ORIGINS", "http://localhost:5173").split(",") if o.strip()
]
MAX_UPLOAD_BYTES = int(os.environ.get("MAX_UPLOAD_BYTES", 10 * 1024 * 1024))
