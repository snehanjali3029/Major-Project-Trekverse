"""Central configuration. Values come from environment variables or a local .env file."""
import os
import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv() -> None:
    env = ROOT / ".env"
    if not env.exists():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_dotenv()

APP_NAME = "TREKVERSE Smart Campus"
# SQLite by default; set DATABASE_URL to postgresql+psycopg2://... or mysql+pymysql://... for production.
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{(ROOT / 'database' / 'trekverse.db').as_posix()}")
TOKEN_MINUTES = int(os.getenv("TOKEN_MINUTES", "480"))
ARTIFACT_DIR = ROOT / "ml" / "artifacts"
FRONTEND_DIST = ROOT / "frontend" / "dist"
CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")]
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "10"))


def _secret() -> str:
    """Use SECRET_KEY if set; otherwise create a persistent random key for local development."""
    if os.getenv("SECRET_KEY"):
        return os.environ["SECRET_KEY"]
    f = ROOT / "database" / ".dev_secret"
    if not f.exists():
        f.parent.mkdir(exist_ok=True)
        f.write_text(secrets.token_hex(32))
    return f.read_text().strip()


SECRET_KEY = _secret()

DEFAULT_SETTINGS = {
    "attendance_threshold": "75",   # % below which attendance is flagged
    "high_risk_score": "50",        # estimate below this is a strong indicator
    "moderate_risk_score": "65",    # estimate below this is a moderate indicator
    "internal_alert": "16",         # internal marks (/40) below this raise an alert
}
