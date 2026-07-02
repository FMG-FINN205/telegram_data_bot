# Telegram Data Distribution Bot

Bot Telegram phân phát dữ liệu theo từng dòng. Admin nạp dữ liệu bằng lệnh hoặc file `.txt`; user dùng `/get` để nhận 1 dòng chưa từng phát.

## Tính năng

- Mỗi dòng dữ liệu chỉ được gửi đúng 1 lần.
- Lưu lịch sử user nhận dữ liệu trong SQLite.
- Admin quản lý dữ liệu, cooldown, giới hạn lượt lấy, trạng thái bot và user.
- Hỗ trợ chế độ miễn phí/trả phí bằng cờ `is_premium`; user Premium bỏ qua cooldown và giới hạn số lần lấy.
- Có giới hạn upload file để giảm rủi ro nghẽn tài nguyên.
- Lệnh xóa toàn bộ yêu cầu xác nhận bằng `/cleardata all confirm`.

## Cài đặt

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Sau đó sửa `.env`:

```env
BOT_TOKEN=token_lay_tu_BotFather
ADMIN_IDS=telegram_id_admin
DATABASE_PATH=data/bot_data.db
LOG_LEVEL=INFO
MAX_UPLOAD_BYTES=1048576
REQUIRED_GROUP_ID=-1001234567890
REQUIRED_GROUP_LINK=https://t.me/your_group
MAX_UPLOAD_ROWS=10000
```

> Không commit `.env` hoặc database thật. Các file này đã được chặn trong `.gitignore`.

## Chạy bot

```powershell
python bot.py
```

Bot sẽ dừng khi thiếu `BOT_TOKEN` hoặc `ADMIN_IDS` để tránh chạy production mà không có admin.

## Nhóm bắt buộc

- Điền `REQUIRED_GROUP_ID` để bot kiểm tra user đã tham gia nhóm trước khi cho lấy dữ liệu.
- Điền `REQUIRED_GROUP_LINK` để hiện nút `👥 Vào nhóm` cho user.
- Bot gọi Telegram `get_chat_member` mỗi lần user bấm lấy dữ liệu, nên user tham gia xong rời nhóm sẽ bị chặn lại.
- Bot phải có quyền xem thành viên nhóm; nên thêm bot vào nhóm/supergroup trước khi bật kiểm tra.

## Lệnh user

- `/start` — bắt đầu dùng bot.
- `/help` — xem hướng dẫn.
- `/get` — nhận 1 dòng dữ liệu.
- `/status` — xem trạng thái tài khoản và kho dữ liệu.
- Người dùng cũng có thể thao tác bằng button nhỏ gọn dưới mỗi phản hồi.

## Lệnh admin chính

- `/adddata <nội_dung>` — thêm một hoặc nhiều dòng dữ liệu.
- Gửi file `.txt` — thêm hàng loạt, tối đa theo `MAX_UPLOAD_BYTES` và `MAX_UPLOAD_ROWS`.
- `/stats` — xem thống kê hệ thống.
- `/history [n]` — xem các dòng đã gửi gần nhất.
- `/cleardata` — xóa dữ liệu chưa gửi.
- `/cleardata all confirm` — xóa toàn bộ dữ liệu, gồm dữ liệu đã gửi.
- `/setcooldown <time>` — đặt cooldown bằng `s`, `m`, `h` như `30s`, `15m`, `2h`.
- `/setmaxreq <n>` — đặt giới hạn số lần lấy cho user thường; Premium không bị giới hạn.
- `/setmode free|paid` — chuyển chế độ miễn phí/trả phí.
- `/togglebot` — bật/tắt bot.
- `/users`, `/userinfo`, `/ban`, `/unban`, `/resetuser`, `/setpremium` — quản lý user; `/setpremium <id> on` cho user bỏ qua cooldown và giới hạn lượt.

## Bảo mật

- `BOT_TOKEN` chỉ đặt trong `.env`; không hard-code vào Python hoặc README.
- `ADMIN_IDS` là bắt buộc; bot sẽ không khởi động nếu thiếu admin hợp lệ.
- `.gitignore` chặn `.env`, database SQLite, cache Python và log runtime.
- `REQUIRED_GROUP_ID` giúp kiểm tra membership trực tiếp trước mỗi lần lấy dữ liệu.
- File upload chỉ nhận `.txt`/`text/*` và bị giới hạn bởi `MAX_UPLOAD_BYTES`, `MAX_UPLOAD_ROWS`.
- Nội dung dữ liệu có thể nhạy cảm; bảo vệ `data/bot_data.db` và backup ở nơi riêng tư.
- Không gửi token, database hoặc file dữ liệu thật vào chat công khai/log không kiểm soát.

## Checklist trước production

- Tạo bot bằng @BotFather và điền `BOT_TOKEN`.
- Lấy Telegram ID admin và điền `ADMIN_IDS`.
- Chạy thử `/adminhelp`, `/adddata`, `/stats`, `/get`, `/status`.
- Kiểm tra `/cleardata all` chỉ cảnh báo, `/cleardata all confirm` mới xóa thật.
- Thử upload file vượt giới hạn để xác nhận bot từ chối đúng.
- Backup định kỳ `data/bot_data.db`.
- Chạy bot bằng service/process manager trên server riêng.
- Giữ kín token, `.env` và database vì có thể chứa dữ liệu nhạy cảm.

## Gợi ý chạy lâu dài trên Windows

- Dùng Task Scheduler hoặc NSSM để chạy `python bot.py` sau khi máy khởi động.
- Đặt working directory là thư mục dự án để `DATABASE_PATH=data/bot_data.db` hoạt động đúng.
- Theo dõi log định kỳ và xoay vòng log nếu redirect output ra file.
