"""
utils/checks.py
Các hàm kiểm tra quyền truy cập và trạng thái.
"""
import re
from datetime import datetime, timedelta
from typing import Optional
from config import ADMIN_IDS
from database import Database


def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS


def can_access_free(db: Database, user: dict) -> bool:
    """
    Kiểm tra quyền truy cập dữ liệu.
    Scaffold: trong tương lai, thay bằng kiểm tra payment/subscription.
    """
    if db.get("is_free_mode") == "1":
        return True
    return bool(user.get("is_premium"))


def parse_duration_to_seconds(value: str) -> int:
    """
    Parse duration dạng <số><đơn vị>: s=giây, m=phút, h=giờ.
    Ví dụ: 30s, 15m, 2h, 0.5h. Nếu chỉ nhập số, mặc định là giờ để tương thích cũ.
    """
    raw = (value or "").strip().lower().replace(",", ".")
    match = re.fullmatch(r"(\d+(?:\.\d+)?)([hms]?)", raw)
    if not match:
        raise ValueError("Invalid duration")

    amount = float(match.group(1))
    unit = match.group(2) or "h"
    if amount < 0:
        raise ValueError("Invalid duration")

    multipliers = {"s": 1, "m": 60, "h": 3600}
    seconds = int(round(amount * multipliers[unit]))
    if amount > 0 and seconds <= 0:
        seconds = 1
    return seconds


def format_duration(seconds: int | float) -> str:
    """Định dạng duration đầy đủ giờ, phút, giây."""
    total = max(0, int(round(float(seconds))))
    hours = total // 3600
    minutes = (total % 3600) // 60
    secs = total % 60
    return f"{hours} giờ {minutes} phút {secs} giây"


def get_cooldown_seconds(db: Database) -> int:
    """Lấy cooldown bằng giây, tự migrate từ setting cooldown_hours cũ nếu cần."""
    value = db.get("cooldown_seconds")
    if value is not None:
        return parse_duration_to_seconds(f"{value}s")

    old_hours = db.get("cooldown_hours") or "6"
    seconds = parse_duration_to_seconds(f"{old_hours}h")
    db.set("cooldown_seconds", str(seconds))
    return seconds


def check_cooldown(user: dict, cooldown_seconds: int | float) -> Optional[datetime]:
    """
    Kiểm tra cooldown. Trả về thời điểm được phép lấy tiếp theo,
    hoặc None nếu có thể lấy ngay.
    """
    last_req = user.get("last_request")
    if not last_req:
        return None
    next_allowed = datetime.fromisoformat(last_req) + timedelta(seconds=float(cooldown_seconds))
    return next_allowed if datetime.now() < next_allowed else None


def check_max_requests(user: dict, max_req: int) -> bool:
    """Trả về True nếu user đã đạt giới hạn (max_req > 0)."""
    if max_req <= 0:
        return False
    return int(user.get("request_count", 0)) >= max_req


def fmt_remaining(next_allowed: datetime) -> str:
    """Định dạng thời gian còn lại dạng đầy đủ giờ, phút, giây."""
    delta = next_allowed - datetime.now()
    return format_duration(delta.total_seconds())
