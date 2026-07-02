"""
database.py
Toàn bộ thao tác SQLite. Thread-safe với WAL mode + threading.Lock.

BẢNG:
  data_rows     — kho dữ liệu cần phân phát
  users         — thông tin người dùng
  settings      — cài đặt bot (lưu dạng key-value)
  request_logs  — lịch sử lấy dữ liệu
"""
import sqlite3
import threading
from datetime import datetime
from typing import Optional

# ── Giá trị mặc định cho settings ────────────────────────────────────────────
DEFAULT_SETTINGS: dict[str, str] = {
    "cooldown_seconds":      "21600",  # 6 giờ, tính bằng giây
    "cooldown_hours":        "6",      # legacy: giữ để migrate DB cũ
    "max_requests_per_user": "0",      # 0 = không giới hạn
    "is_free_mode":          "1",      # 1=miễn phí, 0=trả phí
    "bot_active":            "1",      # 1=bật, 0=tắt
}

SCHEMA = """
PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS data_rows (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    content       TEXT    NOT NULL,
    is_sent       INTEGER NOT NULL DEFAULT 0,        -- 0=chưa gửi, 1=đã gửi
    sent_to_uid   INTEGER,                           -- telegram user id nhận được
    sent_at       TEXT,                              -- ISO timestamp
    added_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS users (
    telegram_id   INTEGER PRIMARY KEY,
    username      TEXT,
    full_name     TEXT,
    request_count INTEGER NOT NULL DEFAULT 0,
    last_request  TEXT,                              -- ISO timestamp
    is_banned     INTEGER NOT NULL DEFAULT 0,
    is_premium    INTEGER NOT NULL DEFAULT 0,        -- scaffold cho tính năng trả phí
    joined_at     TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS settings (
    key           TEXT PRIMARY KEY,
    value         TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS request_logs (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    telegram_id   INTEGER NOT NULL,
    row_id        INTEGER NOT NULL,
    requested_at  TEXT    NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (telegram_id) REFERENCES users(telegram_id),
    FOREIGN KEY (row_id)      REFERENCES data_rows(id)
);
"""


class Database:
    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        self._lock = threading.Lock()
        self._init()

    # ── Kết nối ───────────────────────────────────────────────────────────────
    def _conn(self) -> sqlite3.Connection:
        c = sqlite3.connect(self.db_path, check_same_thread=False)
        c.row_factory = sqlite3.Row
        return c

    def _init(self) -> None:
        """Tạo schema và nạp settings mặc định."""
        with self._lock, self._conn() as c:
            c.executescript(SCHEMA)
            for k, v in DEFAULT_SETTINGS.items():
                c.execute(
                    "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (k, v)
                )

    # =========================================================================
    # DATA ROWS
    # =========================================================================
    def add_rows(self, rows: list[str]) -> int:
        """Thêm nhiều dòng dữ liệu. Trả về số dòng đã thêm."""
        clean = [r.strip() for r in rows if r.strip()]
        if not clean:
            return 0
        with self._lock, self._conn() as c:
            cur = c.executemany(
                "INSERT INTO data_rows (content) VALUES (?)", [(r,) for r in clean]
            )
            return cur.rowcount

    def pop_row(self, telegram_id: int) -> Optional[dict]:
        """
        Lấy và đánh dấu đã gửi 1 dòng dữ liệu chưa gửi (FIFO).
        Trả về dict hoặc None nếu hết dữ liệu.
        Thread-safe — chỉ 1 user nhận được 1 dòng.
        """
        with self._lock, self._conn() as c:
            row = c.execute(
                "SELECT * FROM data_rows WHERE is_sent = 0 ORDER BY id ASC LIMIT 1"
            ).fetchone()
            if not row:
                return None
            now = datetime.now().isoformat()
            c.execute(
                "UPDATE data_rows SET is_sent=1, sent_to_uid=?, sent_at=? WHERE id=?",
                (telegram_id, now, row["id"]),
            )
            c.execute(
                """UPDATE users
                   SET request_count = request_count + 1, last_request = ?
                   WHERE telegram_id = ?""",
                (now, telegram_id),
            )
            c.execute(
                "INSERT INTO request_logs (telegram_id, row_id) VALUES (?, ?)",
                (telegram_id, row["id"]),
            )
            return dict(row)

    def get_stats(self) -> dict:
        """Thống kê tổng quan dữ liệu."""
        with self._conn() as c:
            total     = c.execute("SELECT COUNT(*) FROM data_rows").fetchone()[0]
            sent      = c.execute("SELECT COUNT(*) FROM data_rows WHERE is_sent=1").fetchone()[0]
            users_cnt = c.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            return {
                "total":       total,
                "sent":        sent,
                "remaining":   total - sent,
                "users_count": users_cnt,
            }

    def get_recent_sent(self, limit: int = 20) -> list[dict]:
        """Lịch sử các dòng đã gửi gần nhất."""
        with self._conn() as c:
            rows = c.execute(
                """SELECT dr.id, dr.content, dr.sent_at, dr.sent_to_uid,
                          u.username
                   FROM data_rows dr
                   LEFT JOIN users u ON dr.sent_to_uid = u.telegram_id
                   WHERE dr.is_sent = 1
                   ORDER BY dr.sent_at DESC LIMIT ?""",
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]

    def clear_rows(self, only_unsent: bool = True) -> int:
        """Xóa dữ liệu. Trả về số dòng bị xóa."""
        with self._lock, self._conn() as c:
            if only_unsent:
                cur = c.execute("DELETE FROM data_rows WHERE is_sent = 0")
            else:
                cur = c.execute("DELETE FROM data_rows")
            return cur.rowcount

    # =========================================================================
    # USERS
    # =========================================================================
    def upsert_user(
        self, telegram_id: int, username: str = None, full_name: str = None
    ) -> None:
        """Tạo mới hoặc cập nhật thông tin user."""
        with self._conn() as c:
            c.execute(
                """INSERT INTO users (telegram_id, username, full_name)
                   VALUES (?, ?, ?)
                   ON CONFLICT(telegram_id) DO UPDATE SET
                       username  = COALESCE(excluded.username,  username),
                       full_name = COALESCE(excluded.full_name, full_name)""",
                (telegram_id, username, full_name),
            )

    def get_user(self, telegram_id: int) -> Optional[dict]:
        with self._conn() as c:
            row = c.execute(
                "SELECT * FROM users WHERE telegram_id = ?", (telegram_id,)
            ).fetchone()
            return dict(row) if row else None

    def get_all_users(self, limit: int = 30, offset: int = 0) -> list[dict]:
        with self._conn() as c:
            rows = c.execute(
                "SELECT * FROM users ORDER BY joined_at DESC LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()
            return [dict(r) for r in rows]

    def ban_user(self, telegram_id: int) -> None:
        with self._conn() as c:
            c.execute("UPDATE users SET is_banned=1 WHERE telegram_id=?", (telegram_id,))

    def unban_user(self, telegram_id: int) -> None:
        with self._conn() as c:
            c.execute("UPDATE users SET is_banned=0 WHERE telegram_id=?", (telegram_id,))

    def set_premium(self, telegram_id: int, value: bool) -> None:
        with self._conn() as c:
            c.execute(
                "UPDATE users SET is_premium=? WHERE telegram_id=?",
                (1 if value else 0, telegram_id),
            )

    def reset_user(self, telegram_id: int) -> None:
        """Reset số lần và cooldown của một user."""
        with self._conn() as c:
            c.execute(
                "UPDATE users SET request_count=0, last_request=NULL WHERE telegram_id=?",
                (telegram_id,),
            )

    # =========================================================================
    # SETTINGS
    # =========================================================================
    def get(self, key: str) -> Optional[str]:
        with self._conn() as c:
            row = c.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
            return row["value"] if row else None

    def set(self, key: str, value: str) -> None:
        with self._conn() as c:
            c.execute(
                "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, value)
            )

    def get_all_settings(self) -> dict:
        with self._conn() as c:
            rows = c.execute("SELECT key, value FROM settings").fetchall()
            return {r["key"]: r["value"] for r in rows}
