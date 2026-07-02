"""
bot.py — Entry point của Telegram Data Distribution Bot.

Khởi động: python bot.py
"""
import asyncio
import logging
from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    filters,
)

from config import BOT_TOKEN, ADMIN_IDS, DATABASE_PATH, LOG_LEVEL
from database import Database

from handlers.user  import cmd_start, cmd_help, cmd_get, cmd_status, handle_user_callback
from handlers.admin import (
    cmd_adddata, cmd_cleardata, cmd_stats, cmd_history,
    cmd_setcooldown, cmd_setmaxreq, cmd_setmode,
    cmd_togglebot, cmd_settings,
    cmd_users, cmd_userinfo, cmd_ban, cmd_unban,
    cmd_resetuser, cmd_setpremium,
    cmd_adminhelp,
    handle_document,
)

# ── Logging ───────────────────────────────────────────────────────────────────
logging.basicConfig(
    format="%(asctime)s | %(levelname)-8s | %(name)s: %(message)s",
    level=getattr(logging, LOG_LEVEL, logging.INFO),
)
logging.getLogger("httpx").setLevel(logging.WARNING)
logger = logging.getLogger(__name__)


def ensure_event_loop() -> None:
    """Tạo event loop cho Python 3.14+ trước khi python-telegram-bot chạy polling."""
    try:
        asyncio.get_event_loop()
    except RuntimeError:
        asyncio.set_event_loop(asyncio.new_event_loop())


# ── Build & run ───────────────────────────────────────────────────────────────
def main() -> None:
    ensure_event_loop()

    db = Database(DATABASE_PATH)
    logger.info("✅ Database khởi tạo tại: %s", DATABASE_PATH)

    app = Application.builder().token(BOT_TOKEN).build()

    # Truyền db vào tất cả handler thông qua bot_data
    app.bot_data["db"] = db

    # ── User commands ─────────────────────────────────────────────────────────
    app.add_handler(CommandHandler("start",  cmd_start))
    app.add_handler(CommandHandler("help",   cmd_help))
    app.add_handler(CommandHandler("get",    cmd_get))
    app.add_handler(CommandHandler("status", cmd_status))
    app.add_handler(CallbackQueryHandler(handle_user_callback, pattern="^user:"))

    # ── Admin: dữ liệu ───────────────────────────────────────────────────────
    app.add_handler(CommandHandler("adddata",   cmd_adddata))
    app.add_handler(CommandHandler("cleardata", cmd_cleardata))
    app.add_handler(CommandHandler("stats",     cmd_stats))
    app.add_handler(CommandHandler("history",   cmd_history))

    # ── Admin: cài đặt ───────────────────────────────────────────────────────
    app.add_handler(CommandHandler("setcooldown", cmd_setcooldown))
    app.add_handler(CommandHandler("setmaxreq",   cmd_setmaxreq))
    app.add_handler(CommandHandler("setmode",     cmd_setmode))
    app.add_handler(CommandHandler("togglebot",   cmd_togglebot))
    app.add_handler(CommandHandler("settings",    cmd_settings))

    # ── Admin: user management ────────────────────────────────────────────────
    app.add_handler(CommandHandler("users",      cmd_users))
    app.add_handler(CommandHandler("userinfo",   cmd_userinfo))
    app.add_handler(CommandHandler("ban",        cmd_ban))
    app.add_handler(CommandHandler("unban",      cmd_unban))
    app.add_handler(CommandHandler("resetuser",  cmd_resetuser))
    app.add_handler(CommandHandler("setpremium", cmd_setpremium))

    # ── Admin: help ───────────────────────────────────────────────────────────
    app.add_handler(CommandHandler("adminhelp", cmd_adminhelp))

    # ── Admin: upload file .txt ───────────────────────────────────────────────
    # Chỉ xử lý document nếu người gửi là admin
    if ADMIN_IDS:
        app.add_handler(
            MessageHandler(
                filters.Document.ALL & filters.User(user_id=list(ADMIN_IDS)),
                handle_document,
            )
        )
    else:
        # Fallback: không lọc theo user, tự check trong handler
        app.add_handler(MessageHandler(filters.Document.ALL, handle_document))

    logger.info("🤖 Bot đang chạy... (nhấn Ctrl+C để dừng)")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
