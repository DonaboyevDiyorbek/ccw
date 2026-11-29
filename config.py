import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BASE_DIR / ".env")
DATA_DIR = Path(os.getenv("CLEARWAY_DATA_DIR", str(BASE_DIR / "data"))).resolve()
EVIDENCE_DIR = Path(os.getenv("CLEARWAY_EVIDENCE_DIR", str(BASE_DIR / "storage" / "evidence"))).resolve()
DATA_DIR.mkdir(parents=True, exist_ok=True)
EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
WEBAPP_URL = os.getenv("WEBAPP_URL", "").strip()
PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", os.getenv("RENDER_EXTERNAL_URL", "")).strip().rstrip("/")
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "").strip()
WEBHOOK_PATH = "/telegram/webhook"
AUTH_SECRET = os.getenv("AUTH_SECRET", "").strip()
ADMIN_TOKEN = os.getenv("ADMIN_TOKEN", "").strip()
CORS_ORIGINS = [x.strip() for x in os.getenv("CORS_ORIGINS", "https://donaboyevdiyorbek.github.io,http://localhost:8080,http://127.0.0.1:8080").split(",") if x.strip()]
def bounded_int(name: str, default: int, minimum: int, maximum: int) -> int:
    raw = os.getenv(name, str(default)).strip()
    try:
        value = int(raw)
    except (TypeError, ValueError):
        raise RuntimeError(f"{name} butun son bo‘lishi kerak")
    return max(minimum, min(value, maximum))


MAX_UPLOAD_MB = bounded_int("MAX_UPLOAD_MB", 100, 1, 500)
SESSION_TTL_DAYS = bounded_int("SESSION_TTL_DAYS", 30, 1, 90)
DB_PATH = DATA_DIR / "clearway.db"
FRONTEND_DIR = Path(os.getenv("CLEARWAY_FRONTEND_DIR", str((BASE_DIR / "frontend") if (BASE_DIR / "frontend").exists() else (BASE_DIR.parent / "frontend")))).resolve()
