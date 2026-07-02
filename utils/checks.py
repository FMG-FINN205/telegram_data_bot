"""
utils/checks.py
Các hàm kiểm tra quyền truy cập và trạng thái.
"""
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
        return True                   # Chế độ miễn phí — ai cũng vào được
    return bool(user.get("is_premium"))  # Chế độ trả phí — chỉ premium


def check_cooldown(user: dict, cooldown_hours: float) -> Optional[datetime]:
    """
    Kiểm tra cooldown. Trả về thời điểm được phép lấy tiếp theo,
    hoặc None nếu có thể lấy ngay.
    """
    last_req = user.get("last_request")
    if not last_req:
        return None
    next_allowed = datetime.fromisoformat(last_req) + timedelta(hours=cooldown_hours)
    return next_allowed if datetime.now() < next_allowed else None


def check_max_requests(user: dict, max_req: int) -> bool:
    """Trả về True nếu user đã đạt giới hạn (max_req > 0)."""
    if max_req <= 0:
        return False
    return int(user.get("request_count", 0)) >= max_req


def fmt_remaining(next_allowed: datetime) -> str:
    """Định dạng thời gian còn lại dạng 'Xh Ym'."""
    delta = next_allowed - datetime.now()
    h = int(delta.total_seconds() // 3600)
    m = int((delta.total_seconds() % 3600) // 60)
    return f"{h}h {m}m"
