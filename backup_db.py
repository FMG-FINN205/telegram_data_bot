"""
backup_db.py
Tạo bản backup an toàn cho SQLite database của bot.

Chạy thủ công:
    python backup_db.py

Có thể đưa vào Windows Task Scheduler để chạy định kỳ.
"""
import argparse
import sqlite3
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

from config import DATABASE_PATH


def backup_database(source_path: str, backup_dir: str = "backups", keep: int = 14) -> Path:
    source = Path(source_path)
    if not source.exists():
        raise FileNotFoundError(f"Không tìm thấy database: {source}")

    target_dir = Path(backup_dir)
    target_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    target = target_dir / f"{source.stem}_{timestamp}.db"

    with sqlite3.connect(source) as src, sqlite3.connect(target) as dst:
        src.backup(dst)

    prune_old_backups(target_dir, source.stem, keep)
    return target


def prune_old_backups(backup_dir: Path, db_stem: str, keep: int) -> None:
    if keep <= 0:
        return

    backups = sorted(
        backup_dir.glob(f"{db_stem}_*.db"),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )
    for old_backup in backups[keep:]:
        old_backup.unlink(missing_ok=True)


def main() -> None:
    load_dotenv()

    parser = argparse.ArgumentParser(description="Backup SQLite database của Telegram bot.")
    parser.add_argument("--db", default=DATABASE_PATH, help="Đường dẫn database nguồn.")
    parser.add_argument("--out", default="backups", help="Thư mục lưu backup.")
    parser.add_argument("--keep", type=int, default=14, help="Số bản backup gần nhất cần giữ.")
    args = parser.parse_args()

    target = backup_database(args.db, args.out, args.keep)
    print(f"Backup created: {target}")


if __name__ == "__main__":
    main()

