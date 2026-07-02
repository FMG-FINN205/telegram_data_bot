"""
config.py
Tải và kiểm tra biến môi trường từ file .env.
"""
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# ── Token bot (bắt buộc) ──────────────────────────────────────────────────────
BOT_TOKEN: str = os.getenv("BOT_TOKEN", "").strip()
if not BOT_TOKEN:
    raise ValueError("❌ BOT_TOKEN chưa được khai báo trong file .env")

# ── Danh sách Admin ID ────────────────────────────────────────────────────────
_raw_admin_ids = os.getenv("ADMIN_IDS", "")
ADMIN_IDS: set[int] = {
    int(x.strip())
    for x in _raw_admin_ids.split(",")
    if x.strip().isdigit()
}
if not ADMIN_IDS:
    raise ValueError("❌ ADMIN_IDS chưa được cấu hình trong file .env")

# ── Database ──────────────────────────────────────────────────────────────────
DATABASE_PATH: str = os.getenv("DATABASE_PATH", "data/bot_data.db")
Path(DATABASE_PATH).parent.mkdir(parents=True, exist_ok=True)

# ── Required Telegram group ───────────────────────────────────────────────────
_raw_group_id = os.getenv("REQUIRED_GROUP_ID", "").strip()
REQUIRED_GROUP_ID: int | str | None = None
if _raw_group_id:
    REQUIRED_GROUP_ID = int(_raw_group_id) if _raw_group_id.lstrip("-").isdigit() else _raw_group_id
REQUIRED_GROUP_LINK: str = os.getenv("REQUIRED_GROUP_LINK", "").strip()

# ── Upload limits ─────────────────────────────────────────────────────────────
MAX_UPLOAD_BYTES: int = int(os.getenv("MAX_UPLOAD_BYTES", "1048576"))
MAX_UPLOAD_ROWS: int = int(os.getenv("MAX_UPLOAD_ROWS", "10000"))

# ── Logging ───────────────────────────────────────────────────────────────────
LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO").upper()
