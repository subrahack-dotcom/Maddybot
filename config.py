import os

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
ADMIN_IDS = {int(x.strip()) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip().isdigit()}
PANELPAY_API_KEY = os.getenv("PANELPAY_API_KEY", "").strip()
PANELPAY_API_URL = os.getenv("PANELPAY_API_URL", "https://panlpe-production.up.railway.app").strip().rstrip("/")
PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "").strip().rstrip("/")
CENTRAL_MANAGER_API_KEY = os.getenv("CENTRAL_MANAGER_API_KEY", "").strip()

if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN is required")
if not PANELPAY_API_KEY:
    raise RuntimeError("PANELPAY_API_KEY is required")
if not PANELPAY_API_URL.startswith("https://"):
    raise RuntimeError("PANELPAY_API_URL must be a public HTTPS URL")
if not PUBLIC_BASE_URL or not PUBLIC_BASE_URL.startswith("https://"):
    raise RuntimeError("PUBLIC_BASE_URL is required (public HTTPS Railway domain)")

ADMIN_NOTIFICATION_BOT_TOKEN = os.getenv("ADMIN_NOTIFICATION_BOT_TOKEN", "").strip()
