"""
handlers/admin.py
Tất cả lệnh dành cho Admin.

QUẢN LÝ DỮ LIỆU:
  /adddata <lines>     — Thêm dữ liệu (multiline OK)
  /cleardata           — Xóa dữ liệu chưa gửi
  /cleardata all       — Xóa toàn bộ kể cả đã gửi
  /history [n]         — Xem n dòng đã gửi gần nhất (mặc định 10)
  /stats               — Thống kê tổng quan

CÀI ĐẶT:
  /setcooldown <time>  — Đặt cooldown: 30s, 15m, 2h
  /setmaxreq <n>       — Số lần lấy tối đa / user (0 = không giới hạn)
  /setmode free|paid   — Chuyển chế độ miễn phí / trả phí
  /togglebot           — Bật/tắt bot
  /settings            — Xem toàn bộ cài đặt hiện tại

QUẢN LÝ USER:
  /users [n]           — Danh sách n user gần nhất
  /userinfo <id>       — Xem chi tiết một user
  /ban <id>            — Cấm user
  /unban <id>          — Bỏ cấm
  /resetuser <id>      — Reset cooldown & số lần lấy
  /setpremium <id> on|off — Đặt quyền premium

UPLOAD DỮ LIỆU:
  Gửi file .txt cho bot — mỗi dòng là 1 row dữ liệu

LỆNH TRỢ GIÚP:
  /adminhelp           — Hiển thị danh sách lệnh admin
"""
import html
import io
from datetime import datetime
from telegram import Update
from telegram.ext import ContextTypes

from config import MAX_UPLOAD_BYTES, MAX_UPLOAD_ROWS
from database import Database
from utils.checks import format_duration, get_cooldown_seconds, is_admin, parse_duration_to_seconds


# ── Helpers ───────────────────────────────────────────────────────────────────
def _db(ctx: ContextTypes.DEFAULT_TYPE) -> Database:
    return ctx.bot_data["db"]


def _guard(update: Update) -> bool:
    """Trả về True nếu sender là admin. Từ chối ngầm nếu không phải."""
    return is_admin(update.effective_user.id)


# =========================================================================
# QUẢN LÝ DỮ LIỆU
# =========================================================================
async def cmd_adddata(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _guard(update):
        return

    db   = _db(context)
    text = update.message.text or ""

    # Bỏ lệnh, lấy phần nội dung
    if text.startswith("/adddata"):
        text = text[len("/adddata"):].strip()

    if not text:
        await update.message.reply_html(
            "❓ <b>Cách dùng:</b>\n"
            "<code>/adddata dòng_dữ_liệu_1\ndòng_dữ_liệu_2\n...</code>\n\n"
            "Hoặc gửi file <b>.txt</b> (mỗi dòng = 1 row)."
        )
        return

    rows   = text.split("\n")
    added  = db.add_rows(rows)
    stats  = db.get_stats()

    await update.message.reply_html(
        f"✅ Đã thêm <b>{added}</b> dòng dữ liệu.\n\n"
        f"📊 Tổng: {stats['total']} | Đã gửi: {stats['sent']} | Còn lại: <b>{stats['remaining']}</b>"
    )


async def cmd_cleardata(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _guard(update):
        return

    args = context.args or []
    only_unsent = "all" not in args

    if not only_unsent and "confirm" not in args:
        await update.message.reply_html(
            "⚠️ Lệnh này sẽ xóa <b>toàn bộ</b> dữ liệu, kể cả lịch sử đã gửi.\n"
            "Nếu chắc chắn, dùng: <code>/cleardata all confirm</code>"
        )
        return

    deleted = _db(context).clear_rows(only_unsent=only_unsent)
    label = "chưa gửi" if only_unsent else "toàn bộ"
    await update.message.reply_text(f"🗑 Đã xóa {deleted} dòng dữ liệu ({label}).")


async def cmd_stats(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _guard(update):
        return

    db    = _db(context)
    stats = db.get_stats()
    cfg   = db.get_all_settings()

    cooldown = format_duration(get_cooldown_seconds(db))
    max_req  = cfg.get("max_requests_per_user", "0")
    mode     = "🆓 Miễn phí" if cfg.get("is_free_mode") == "1" else "💳 Trả phí"
    active   = "✅ Hoạt động" if cfg.get("bot_active") == "1" else "⏸ Tạm ngưng"

    await update.message.reply_html(
        f"📊 <b>Thống kê hệ thống</b>\n\n"
        f"📦 <b>Dữ liệu:</b>\n"
        f"  Tổng: {stats['total']}\n"
        f"  Đã gửi: {stats['sent']}\n"
        f"  Còn lại: <b>{stats['remaining']}</b>\n\n"
        f"👥 Người dùng: {stats['users_count']}\n\n"
        f"⚙️ <b>Cài đặt:</b>\n"
        f"  Cooldown: {cooldown}\n"
        f"  Giới hạn lần/user: {'∞' if max_req == '0' else max_req}\n"
        f"  Chế độ: {mode}\n"
        f"  Bot: {active}"
    )


async def cmd_history(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _guard(update):
        return

    args  = context.args or []
    limit = int(args[0]) if args and args[0].isdigit() else 10
    rows  = _db(context).get_recent_sent(limit=min(limit, 50))

    if not rows:
        await update.message.reply_text("📭 Chưa có dòng nào được gửi.")
        return

    lines = []
    for r in rows:
        uname = f"@{r['username']}" if r["username"] else f"id:{r['sent_to_uid']}"
        ts    = r["sent_at"][:16] if r["sent_at"] else "?"
        lines.append(
            f"<code>#{r['id']}</code> → {html.escape(uname)} | {ts}\n"
            f"   <code>{html.escape(r['content'][:60])}</code>"
        )

    await update.message.reply_html(
        f"📋 <b>{len(rows)} dòng đã gửi gần nhất:</b>\n\n" + "\n\n".join(lines)
    )


# =========================================================================
# CÀI ĐẶT
# =========================================================================
async def cmd_setcooldown(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _guard(update):
        return

    db = _db(context)
    args = context.args or []

    if not args:
        current = format_duration(get_cooldown_seconds(db))
        await update.message.reply_html(
            f"⏱ Cooldown hiện tại: <b>{current}</b>\n"
            "Dùng: <code>/setcooldown &lt;thời_gian&gt;</code>\n"
            "Ví dụ: <code>/setcooldown 30s</code>, <code>/setcooldown 15m</code>, <code>/setcooldown 2h</code>"
        )
        return

    try:
        seconds = parse_duration_to_seconds(args[0])
        db.set("cooldown_seconds", str(seconds))
        await update.message.reply_text(f"✅ Cooldown đã đặt: {format_duration(seconds)}")
    except ValueError:
        await update.message.reply_text(
            "❌ Giá trị không hợp lệ. Dùng số kèm đơn vị: s=giây, m=phút, h=giờ. Ví dụ: 30s, 15m, 2h."
        )


async def cmd_setmaxreq(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _guard(update):
        return

    db   = _db(context)
    args = context.args or []

    if not args:
        current = db.get("max_requests_per_user")
        label   = "∞ (không giới hạn)" if current == "0" else current
        await update.message.reply_html(
            f"🔢 Giới hạn lần/user hiện tại: <b>{label}</b>\n"
            "Dùng: <code>/setmaxreq &lt;số&gt;</code> (0 = không giới hạn)\n"
            "Ví dụ: <code>/setmaxreq 10</code>"
        )
        return

    try:
        n = int(args[0])
        if n < 0:
            raise ValueError
        db.set("max_requests_per_user", str(n))
        label = "∞ không giới hạn" if n == 0 else f"{n} lần/user"
        await update.message.reply_text(f"✅ Giới hạn đặt thành: {label}")
    except ValueError:
        await update.message.reply_text("❌ Giá trị không hợp lệ. Nhập số nguyên ≥ 0.")


async def cmd_setmode(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _guard(update):
        return

    db   = _db(context)
    args = context.args or []

    if not args or args[0].lower() not in ("free", "paid"):
        current = "🆓 Miễn phí" if db.get("is_free_mode") == "1" else "💳 Trả phí"
        await update.message.reply_html(
            f"💳 Chế độ hiện tại: <b>{current}</b>\n"
            "Dùng: <code>/setmode free</code> hoặc <code>/setmode paid</code>"
        )
        return

    is_free = "1" if args[0].lower() == "free" else "0"
    db.set("is_free_mode", is_free)
    label = "🆓 Miễn phí" if is_free == "1" else "💳 Trả phí"
    await update.message.reply_text(f"✅ Đã chuyển sang chế độ: {label}")


async def cmd_togglebot(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _guard(update):
        return

    db      = _db(context)
    current = db.get("bot_active")
    new_val = "0" if current == "1" else "1"
    db.set("bot_active", new_val)
    status = "✅ Hoạt động" if new_val == "1" else "⏸ Tạm ngưng"
    await update.message.reply_text(f"Bot hiện đang: {status}")


async def cmd_settings(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _guard(update):
        return

    db = _db(context)
    cfg = db.get_all_settings()
    mode = "🆓 Miễn phí" if cfg.get("is_free_mode") == "1" else "💳 Trả phí"
    bot  = "✅ Bật" if cfg.get("bot_active") == "1" else "⏸ Tắt"
    max_r = cfg.get("max_requests_per_user", "0")
    cooldown = format_duration(get_cooldown_seconds(db))

    await update.message.reply_html(
        f"⚙️ <b>Cài đặt hiện tại</b>\n\n"
        f"⏱ Cooldown: <b>{cooldown}</b>\n"
        f"🔢 Giới hạn lần/user: <b>{'∞' if max_r == '0' else max_r}</b>\n"
        f"💳 Chế độ: <b>{mode}</b>\n"
        f"🤖 Bot: <b>{bot}</b>"
    )


# =========================================================================
# QUẢN LÝ USER
# =========================================================================
async def cmd_users(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _guard(update):
        return

    args  = context.args or []
    limit = int(args[0]) if args and args[0].isdigit() else 20
    users = _db(context).get_all_users(limit=min(limit, 50))

    if not users:
        await update.message.reply_text("Chưa có người dùng nào.")
        return

    lines = []
    for u in users:
        icon  = "🚫" if u["is_banned"] else ("💎" if u["is_premium"] else "👤")
        uname = f"@{u['username']}" if u["username"] else u["full_name"] or "N/A"
        lines.append(
            f"{icon} <code>{u['telegram_id']}</code> {html.escape(str(uname))} "
            f"— {u['request_count']} lần"
        )

    await update.message.reply_html(
        f"👥 <b>{len(users)} người dùng gần nhất:</b>\n\n" + "\n".join(lines)
    )


async def cmd_userinfo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _guard(update):
        return

    args = context.args or []
    if not args:
        await update.message.reply_html("Dùng: <code>/userinfo &lt;telegram_id&gt;</code>")
        return

    try:
        uid  = int(args[0])
        user = _db(context).get_user(uid)
        if not user:
            await update.message.reply_text("❌ Không tìm thấy user này.")
            return

        banned  = "🚫 Bị cấm" if user["is_banned"]  else "✅ Bình thường"
        premium = "💎 Premium" if user["is_premium"] else "Thường"
        last    = user["last_request"] or "Chưa lần nào"

        await update.message.reply_html(
            f"👤 <b>Thông tin user</b>\n\n"
            f"ID: <code>{user['telegram_id']}</code>\n"
            f"Username: @{user['username'] or 'N/A'}\n"
            f"Tên: {html.escape(user['full_name'] or 'N/A')}\n"
            f"Trạng thái: {banned}\n"
            f"Tài khoản: {premium}\n"
            f"Số lần lấy: <b>{user['request_count']}</b>\n"
            f"Lần cuối: <code>{last}</code>\n"
            f"Tham gia: <code>{user['joined_at']}</code>"
        )
    except ValueError:
        await update.message.reply_text("❌ Telegram ID không hợp lệ.")


async def cmd_ban(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _guard(update):
        return

    args = context.args or []
    if not args:
        await update.message.reply_html("Dùng: <code>/ban &lt;telegram_id&gt;</code>")
        return

    try:
        uid = int(args[0])
        _db(context).ban_user(uid)
        await update.message.reply_text(f"🚫 Đã cấm user {uid}.")
    except ValueError:
        await update.message.reply_text("❌ Telegram ID không hợp lệ.")


async def cmd_unban(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _guard(update):
        return

    args = context.args or []
    if not args:
        await update.message.reply_html("Dùng: <code>/unban &lt;telegram_id&gt;</code>")
        return

    try:
        uid = int(args[0])
        _db(context).unban_user(uid)
        await update.message.reply_text(f"✅ Đã bỏ cấm user {uid}.")
    except ValueError:
        await update.message.reply_text("❌ Telegram ID không hợp lệ.")


async def cmd_resetuser(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _guard(update):
        return

    args = context.args or []
    if not args:
        await update.message.reply_html("Dùng: <code>/resetuser &lt;telegram_id&gt;</code>")
        return

    try:
        uid = int(args[0])
        _db(context).reset_user(uid)
        await update.message.reply_text(f"✅ Đã reset cooldown & số lần lấy cho user {uid}.")
    except ValueError:
        await update.message.reply_text("❌ Telegram ID không hợp lệ.")


async def cmd_setpremium(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _guard(update):
        return

    args = context.args or []
    if len(args) < 2:
        await update.message.reply_html(
            "Dùng: <code>/setpremium &lt;telegram_id&gt; on|off</code>"
        )
        return

    try:
        uid  = int(args[0])
        flag = args[1].lower() in ("on", "true", "1", "yes")
        _db(context).set_premium(uid, flag)
        label = "💎 Premium" if flag else "Thường"
        await update.message.reply_text(f"✅ Đã đặt user {uid} thành {label}.")
    except ValueError:
        await update.message.reply_text("❌ Tham số không hợp lệ.")


# =========================================================================
# UPLOAD FILE
# =========================================================================
async def handle_document(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Admin gửi file .txt — mỗi dòng được thêm vào kho dữ liệu."""
    if not _guard(update):
        return

    doc = update.message.document
    if not doc:
        return

    # Chỉ chấp nhận text/plain hoặc file .txt
    mime = doc.mime_type or ""
    name = doc.file_name or ""
    if "text" not in mime and not name.lower().endswith(".txt"):
        await update.message.reply_text(
            "⚠️ Chỉ chấp nhận file .txt (text/plain).\n"
            "Mỗi dòng trong file = 1 dòng dữ liệu."
        )
        return

    if doc.file_size and doc.file_size > MAX_UPLOAD_BYTES:
        await update.message.reply_text(
            f"⚠️ File quá lớn. Giới hạn hiện tại: {MAX_UPLOAD_BYTES // 1024} KB."
        )
        return

    await update.message.reply_text("📥 Đang xử lý file…")

    try:
        tg_file = await context.bot.get_file(doc.file_id)
        byte_arr = await tg_file.download_as_bytearray()
        text     = byte_arr.decode("utf-8", errors="replace")
        rows     = text.splitlines()
        if len(rows) > MAX_UPLOAD_ROWS:
            await update.message.reply_text(
                f"⚠️ File có quá nhiều dòng ({len(rows)}). Giới hạn: {MAX_UPLOAD_ROWS} dòng."
            )
            return

        added    = _db(context).add_rows(rows)
        stats    = _db(context).get_stats()

        await update.message.reply_html(
            f"✅ File xử lý xong: <b>{added}</b> dòng đã thêm.\n\n"
            f"📊 Tổng: {stats['total']} | Đã gửi: {stats['sent']} | Còn lại: <b>{stats['remaining']}</b>"
        )
    except Exception as e:
        await update.message.reply_text(f"❌ Lỗi khi đọc file: {e}")


# =========================================================================
# ADMIN HELP
# =========================================================================
async def cmd_adminhelp(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _guard(update):
        return

    await update.message.reply_html(
        "🔧 <b>Lệnh Admin</b>\n\n"

        "📦 <b>Dữ liệu:</b>\n"
        "<code>/adddata &lt;nội_dung&gt;</code> — Thêm dữ liệu (multiline OK)\n"
        "<code>/cleardata</code>           — Xóa dữ liệu chưa gửi\n"
        "<code>/cleardata all confirm</code> — Xóa toàn bộ\n"
        "<code>/history [n]</code>         — n dòng đã gửi gần nhất\n"
        "<code>/stats</code>               — Thống kê tổng quan\n"
        "  📄 Gửi file .txt               — Upload hàng loạt\n\n"

        "⚙️ <b>Cài đặt:</b>\n"
        "<code>/setcooldown &lt;time&gt;</code>  — Cooldown: 30s, 15m, 2h\n"
        "<code>/setmaxreq &lt;n&gt;</code>       — Giới hạn lần/user (0=∞)\n"
        "<code>/setmode free|paid</code>   — Chuyển chế độ\n"
        "<code>/togglebot</code>           — Bật/tắt bot\n"
        "<code>/settings</code>            — Xem cài đặt hiện tại\n\n"

        "👥 <b>Người dùng:</b>\n"
        "<code>/users [n]</code>           — Danh sách user\n"
        "<code>/userinfo &lt;id&gt;</code>      — Chi tiết 1 user\n"
        "<code>/ban &lt;id&gt;</code>           — Cấm user\n"
        "<code>/unban &lt;id&gt;</code>         — Bỏ cấm\n"
        "<code>/resetuser &lt;id&gt;</code>     — Reset cooldown & giới hạn\n"
        "<code>/setpremium &lt;id&gt; on|off</code> — Premium"
    )
