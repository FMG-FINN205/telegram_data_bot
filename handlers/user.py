"""
handlers/user.py
Xử lý lệnh và button dành cho người dùng thông thường.
"""
import html
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ChatMemberStatus
from telegram.error import BadRequest, Forbidden, TelegramError
from telegram.ext import ContextTypes

from config import REQUIRED_GROUP_ID, REQUIRED_GROUP_LINK
from database import Database
from utils.checks import can_access_free, check_cooldown, check_max_requests, fmt_remaining, format_duration, get_cooldown_seconds

CB_GET = "user:get"
CB_STATUS = "user:status"
CB_HELP = "user:help"
CB_CHECK_GROUP = "user:check_group"

MEMBER_STATUSES = {
    ChatMemberStatus.OWNER,
    ChatMemberStatus.ADMINISTRATOR,
    ChatMemberStatus.MEMBER,
    ChatMemberStatus.RESTRICTED,
}


def _db(ctx: ContextTypes.DEFAULT_TYPE) -> Database:
    return ctx.bot_data["db"]


def _user_menu() -> InlineKeyboardMarkup:
    buttons = [
        [InlineKeyboardButton("📦 Nhận tài khoản", callback_data=CB_GET)],
        [
            InlineKeyboardButton("📊 Trạng thái", callback_data=CB_STATUS),
            InlineKeyboardButton("❓ Hướng dẫn", callback_data=CB_HELP),
        ],
    ]
    if REQUIRED_GROUP_LINK:
        buttons.append([InlineKeyboardButton("👥 Vào nhóm", url=REQUIRED_GROUP_LINK)])
    if REQUIRED_GROUP_ID:
        buttons.append([InlineKeyboardButton("✅ Kiểm tra tham gia", callback_data=CB_CHECK_GROUP)])
    return InlineKeyboardMarkup(buttons)


async def _reply(update: Update, text: str, *, html_mode: bool = False) -> None:
    if update.callback_query:
        if html_mode:
            await update.callback_query.message.reply_html(text, reply_markup=_user_menu())
        else:
            await update.callback_query.message.reply_text(text, reply_markup=_user_menu())
        return

    if html_mode:
        await update.message.reply_html(text, reply_markup=_user_menu())
    else:
        await update.message.reply_text(text, reply_markup=_user_menu())


async def _is_required_group_member(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    if not REQUIRED_GROUP_ID:
        return True

    user_id = update.effective_user.id
    try:
        member = await context.bot.get_chat_member(REQUIRED_GROUP_ID, user_id)
    except (BadRequest, Forbidden):
        return False
    except TelegramError:
        return False

    if member.status == ChatMemberStatus.RESTRICTED:
        return bool(getattr(member, "is_member", False))
    return member.status in MEMBER_STATUSES


async def _require_group_or_reply(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    if await _is_required_group_member(update, context):
        return True

    lines = [
        "🔒 <b>Bạn cần tham gia nhóm trước khi lấy dữ liệu.</b>",
        "",
        "Bot sẽ kiểm tra trạng thái thành viên <b>mỗi lần</b> bạn bấm lấy dữ liệu, nên nếu rời nhóm thì sẽ không lấy tiếp được.",
    ]
    if REQUIRED_GROUP_LINK:
        lines.extend(["", f"👉 Nhấn nút <b>👥 Vào nhóm</b> bên dưới rồi bấm <b>✅ Kiểm tra tham gia</b>."])
    else:
        lines.extend(["", "Vui lòng liên hệ admin để nhận link nhóm."])

    await _reply(update, "\n".join(lines), html_mode=True)
    return False


async def _send_welcome(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    u = update.effective_user
    _db(context).upsert_user(u.id, u.username, u.full_name)

    await _reply(
        update,
        f"👋 Xin chào, <b>{html.escape(u.first_name)}</b>!\n\n"
        "🤖 Bot cung cấp tài khoản free — mỗi tài khoản chỉ gửi đến <b>một người duy nhất</b>.\n\n"
        "Dùng các nút bên dưới để thao tác nhanh:",
        html_mode=True,
    )


async def _send_help(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _reply(
        update,
        "📖 <b>Hướng dẫn sử dụng</b>\n\n"
        "📦 <b>Lấy dữ liệu</b> — nhận 1 tài khoản nếu còn dữ liệu.\n"
        "📊 <b>Trạng thái</b> — xem lượt đã lấy, cooldown và tài khoản còn lại.\n"
        "👥 <b>Vào nhóm</b> — tham gia nhóm bắt buộc trước khi lấy tài khoản.\n\n"
        "⚠️ Mỗi tài khoản chỉ được gửi <b>một lần</b> và không thể gửi lại.\n"
        "🔐 Bot kiểm tra thành viên nhóm mỗi lần lấy dữ liệu để chống tham gia rồi rời nhóm.",
        html_mode=True,
    )


async def _send_status(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    db = _db(context)
    u = update.effective_user
    db.upsert_user(u.id, u.username, u.full_name)
    user = db.get_user(u.id)

    stats = db.get_stats()
    cooldown_seconds = get_cooldown_seconds(db)
    max_req = int(db.get("max_requests_per_user") or "0")
    is_free = db.get("is_free_mode") == "1"
    in_group = await _is_required_group_member(update, context)
    is_premium = bool(user and user["is_premium"])

    next_allowed_str = "💎 Premium — không cần chờ" if is_premium else "✅ Ngay bây giờ"
    if user and not is_premium:
        next_at = check_cooldown(user, cooldown_seconds)
        if next_at:
            next_allowed_str = f"⏳ {next_at.strftime('%H:%M  %d/%m/%Y')} (còn {fmt_remaining(next_at)})"

    req_count = user["request_count"] if user else 0
    req_info = f"{req_count} (Premium — không giới hạn)" if is_premium else f"{req_count}" + (f" / {max_req}" if max_req > 0 else " (không giới hạn)")
    account_type = "💎 Premium" if is_premium else ("🆓 Miễn phí" if is_free else "🔒 Cần trả phí")
    group_status = "✅ Đã tham gia" if in_group else "❌ Chưa tham gia"

    await _reply(
        update,
        f"📊 <b>Trạng thái của bạn</b>\n\n"
        f"👤 ID: <code>{u.id}</code>\n"
        f"🏷 Tài khoản: {account_type}\n"
        f"👥 Nhóm bắt buộc: <b>{group_status}</b>\n"
        f"📦 tài khoản còn lại: <b>{stats['remaining']}</b>\n"
        f"🔢 Số lần đã lấy: <b>{req_info}</b>\n"
        f"⏰ Có thể lấy tiếp: {next_allowed_str}\n"
        f"⏱ Cooldown hiện tại: <b>{'Premium bỏ qua' if is_premium else format_duration(cooldown_seconds)}</b>",
        html_mode=True,
    )


async def _send_data(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    db = _db(context)
    u = update.effective_user
    db.upsert_user(u.id, u.username, u.full_name)

    if db.get("bot_active") == "0":
        await _reply(update, "⚠️ Bot hiện đang tạm ngưng. Vui lòng thử lại sau.")
        return

    user = db.get_user(u.id)
    if user and user["is_banned"]:
        await _reply(update, "🚫 Tài khoản của bạn đã bị cấm sử dụng bot.")
        return

    if not await _require_group_or_reply(update, context):
        return

    if not can_access_free(db, user or {}):
        await _reply(
            update,
            "💳 <b>Tính năng này yêu cầu đăng ký trả phí.</b>\n\n"
            "Vui lòng liên hệ admin để biết thêm thông tin.",
            html_mode=True,
        )
        return

    is_premium = bool(user and user["is_premium"])

    cooldown_seconds = get_cooldown_seconds(db)
    if user and not is_premium:
        next_at = check_cooldown(user, cooldown_seconds)
        if next_at:
            await _reply(
                update,
                f"⏳ <b>Bạn cần chờ thêm {fmt_remaining(next_at)}</b> trước khi lấy tiếp.\n"
                f"🕐 Thời gian mở khoá: <code>{next_at.strftime('%H:%M  %d/%m/%Y')}</code>",
                html_mode=True,
            )
            return

    max_req = int(db.get("max_requests_per_user") or "0")
    if user and not is_premium and check_max_requests(user, max_req):
        await _reply(
            update,
            f"🚫 Bạn đã đạt giới hạn <b>{max_req} lần</b> lấy tài khoản.\n"
            "Liên hệ admin để được hỗ trợ hoặc nâng cấp.",
            html_mode=True,
        )
        return

    row = db.pop_row(u.id)
    if row:
        await _reply(
            update,
            f"✅ <b>tài khoản của bạn:</b>\n\n<code>{html.escape(row['content'])}</code>",
            html_mode=True,
        )
    else:
        await _reply(update, "📭 Hiện tại không còn tài khoản nào.\nVui lòng thử lại sau.")


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _send_welcome(update, context)


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _send_help(update, context)


async def cmd_get(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _send_data(update, context)


async def cmd_status(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _send_status(update, context)


async def handle_user_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()

    if query.data == CB_GET:
        await _send_data(update, context)
    elif query.data == CB_STATUS:
        await _send_status(update, context)
    elif query.data == CB_HELP:
        await _send_help(update, context)
    elif query.data == CB_CHECK_GROUP:
        if await _is_required_group_member(update, context):
            await _reply(update, "✅ Bạn đã tham gia nhóm. Bây giờ có thể lấy tài khoản.")
        else:
            await _require_group_or_reply(update, context)
