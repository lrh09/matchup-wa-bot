import os
from dotenv import load_dotenv

load_dotenv()


def _required(key: str) -> str:
    v = os.getenv(key)
    if not v:
        raise RuntimeError(f"Missing required env var: {key}")
    return v


META_PHONE_NUMBER_ID = _required("META_PHONE_NUMBER_ID")
META_ACCESS_TOKEN = _required("META_ACCESS_TOKEN")
META_VERIFY_TOKEN = _required("META_VERIFY_TOKEN")
META_APP_SECRET = _required("META_APP_SECRET")

MATCHUP_BASE_URL = os.getenv("MATCHUP_BASE_URL", "https://matchup.up.railway.app").rstrip("/")
MATCHUP_ADMIN_EMAIL = _required("MATCHUP_ADMIN_EMAIL")
MATCHUP_ADMIN_PASSWORD = _required("MATCHUP_ADMIN_PASSWORD")

MATCHUP_IOS_URL = os.getenv("MATCHUP_IOS_URL", "")
MATCHUP_ANDROID_URL = os.getenv("MATCHUP_ANDROID_URL", "")
MATCHUP_UNIVERSAL_URL = os.getenv("MATCHUP_UNIVERSAL_URL", "")

CLAUDE_BIN = os.getenv("CLAUDE_BIN", "claude")
CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "claude-opus-4-7")

PORT = int(os.getenv("PORT", "3000"))
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

META_GRAPH_URL = f"https://graph.facebook.com/v21.0/{META_PHONE_NUMBER_ID}/messages"
