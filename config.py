from pathlib import Path
import os
from datetime import datetime, timedelta, time
from zoneinfo import ZoneInfo
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")
TZ = ZoneInfo("Asia/Tashkent")
CATS = dict(
    cybersecurity="🛡 Kiberxavfsizlik",
    kali_linux="🐧 Kali Linux",
    frontend="🎨 Frontend",
    backend="⚙️ Backend",
)
LEVELS = dict(beginner="🌱 Beginner", junior="💻 Junior", senior="🔥 Senior")
TOKEN = os.getenv("BOT_TOKEN", "").strip()
ADMINS = frozenset(
    int(x.strip()) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip()
)
CHANNEL = os.getenv("CHANNEL_ID", "").strip()
USERNAME = os.getenv("CHANNEL_USERNAME", "").strip().lstrip("@")
JOIN = os.getenv("CHANNEL_JOIN_URL", "").strip() or (
    "https://t.me/" + USERNAME if USERNAME else ""
)
REQUIRE = os.getenv("REQUIRE_SUBSCRIPTION", "false").lower() == "true"
AI = os.getenv("AI_ENABLED", "false").lower() == "true"
MODEL = os.getenv("OLLAMA_MODEL", "qwen3:8b")
OLLAMA = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
SCHEDULE = time.fromisoformat(os.getenv("AI_GENERATION_TIME", "07:00"))
PATH = ROOT / os.getenv("DB_PATH", "data/quiz.db")


def now():
    return datetime.now(TZ)


def periods(moment):
    local = moment.astimezone(TZ).date()
    return local.isoformat(), (local - timedelta(days=local.weekday())).isoformat()
