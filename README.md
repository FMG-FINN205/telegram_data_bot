# Telegram Data Distribution Bot

Bot Telegram dùng để phân phát dữ liệu theo từng dòng một cách có kiểm soát. Admin nạp dữ liệu bằng lệnh hoặc file `.txt`; user nhận dữ liệu bằng lệnh hoặc button. Mỗi dòng chỉ được phát một lần và được lưu lịch sử trong SQLite.

## Mục Lục

- [Tính năng chính](#tính-năng-chính)
- [Kiến trúc dự án](#kiến-trúc-dự-án)
- [Yêu cầu hệ thống](#yêu-cầu-hệ-thống)
- [Cài đặt local](#cài-đặt-local)
- [Cấu hình `.env`](#cấu-hình-env)
- [Chạy bot](#chạy-bot)
- [Nhóm bắt buộc](#nhóm-bắt-buộc)
- [Lệnh người dùng](#lệnh-người-dùng)
- [Lệnh admin](#lệnh-admin)
- [Backup database](#backup-database)
- [Chạy 24/7 trên Windows](#chạy-247-trên-windows)
- [Bảo mật](#bảo-mật)
- [Đưa code lên GitHub](#đưa-code-lên-github)
- [Xử lý lỗi thường gặp](#xử-lý-lỗi-thường-gặp)

## Tính Năng Chính

- Phân phát dữ liệu theo FIFO: dòng thêm trước sẽ được gửi trước.
- Mỗi dòng dữ liệu chỉ được gửi đúng một lần cho một user duy nhất.
- Lưu lịch sử user, dữ liệu đã phát, thời điểm phát và số lượt lấy.
- Giao diện user bằng inline button: `📦 Lấy dữ liệu`, `📊 Trạng thái`, `❓ Hướng dẫn`, `👥 Vào nhóm`.
- Bắt buộc tham gia nhóm Telegram trước khi lấy dữ liệu.
- Kiểm tra membership mỗi lần lấy dữ liệu để chặn user tham gia rồi rời nhóm.
- Cooldown linh hoạt bằng `s`, `m`, `h`, ví dụ `30s`, `15m`, `2h`.
- User Premium bỏ qua cooldown và giới hạn số lượt lấy.
- Admin quản lý dữ liệu, user, premium, cooldown, giới hạn lượt, trạng thái bot.
- Upload dữ liệu hàng loạt bằng file `.txt`, có giới hạn kích thước và số dòng.
- Backup SQLite an toàn bằng SQLite Backup API, phù hợp khi database dùng WAL mode.

## Kiến Trúc Dự Án

```text
telegram_data_bot/
├── bot.py                 # Entry point, đăng ký handler và chạy polling
├── config.py              # Load .env và cấu hình runtime
├── database.py            # SQLite schema và thao tác dữ liệu
├── backup_db.py           # Script backup database an toàn
├── handlers/
│   ├── admin.py           # Lệnh admin
│   └── user.py            # Lệnh/button user
├── utils/
│   └── checks.py          # Kiểm tra quyền, cooldown, duration helper
├── data/                  # Runtime database, không commit
├── backups/               # File backup local, không commit
├── logs/                  # Log local, không commit
├── .env                   # Secret thật, không commit
├── .env.example           # Mẫu cấu hình public
├── .gitignore
├── requirements.txt
└── README.md
```

## Yêu Cầu Hệ Thống

- Python 3.11 khuyến nghị.
- Windows, Linux hoặc VPS đều chạy được.
- Bot token từ `@BotFather`.
- Telegram numeric ID của admin.
- Nếu bật kiểm tra nhóm: bot cần được thêm vào nhóm/supergroup cần kiểm tra.

## Cài Đặt Local

Tại thư mục dự án:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Nếu máy có nhiều Python version, có thể dùng Python 3.11:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
py -3.11 -m pip install -r requirements.txt
```

## Cấu Hình `.env`

Mở `.env` và điền thông tin thật:

```env
BOT_TOKEN=token_lay_tu_BotFather
ADMIN_IDS=123456789
REQUIRED_GROUP_ID=-1001234567890
REQUIRED_GROUP_LINK=https://t.me/your_group
DATABASE_PATH=data/bot_data.db
LOG_LEVEL=INFO
MAX_UPLOAD_BYTES=1048576
MAX_UPLOAD_ROWS=10000
```

| Biến | Bắt buộc | Mô tả |
| --- | --- | --- |
| `BOT_TOKEN` | Có | Token bot lấy từ `@BotFather`. |
| `ADMIN_IDS` | Có | Danh sách Telegram ID admin, cách nhau bằng dấu phẩy. |
| `REQUIRED_GROUP_ID` | Khuyến nghị | ID nhóm/supergroup bắt buộc user phải tham gia. |
| `REQUIRED_GROUP_LINK` | Khuyến nghị | Link nhóm hiển thị trong button `👥 Vào nhóm`. |
| `DATABASE_PATH` | Không | Đường dẫn SQLite database, mặc định `data/bot_data.db`. |
| `LOG_LEVEL` | Không | Nên dùng `INFO` khi chạy production. Không dùng `DEBUG` khi chạy thật. |
| `MAX_UPLOAD_BYTES` | Không | Giới hạn dung lượng file upload, mặc định 1MB. |
| `MAX_UPLOAD_ROWS` | Không | Giới hạn số dòng upload, mặc định 10.000 dòng. |

> Không commit `.env`, `data/`, `backups/`, `logs/` hoặc file dữ liệu thật lên GitHub.

## Chạy Bot

Chạy thủ công:

```powershell
python bot.py
```

Hoặc nếu muốn chắc chắn dùng Python 3.11:

```powershell
py -3.11 bot.py
```

Bot sẽ dừng ngay nếu thiếu `BOT_TOKEN` hoặc `ADMIN_IDS`, tránh trường hợp production chạy mà không có admin.

## Nhóm Bắt Buộc

Để yêu cầu user phải tham gia nhóm trước khi lấy dữ liệu:

1. Thêm bot vào nhóm/supergroup.
2. Lấy group ID, thường có dạng `-100...` với supergroup.
3. Điền `REQUIRED_GROUP_ID` trong `.env`.
4. Điền `REQUIRED_GROUP_LINK` để user có nút vào nhóm.

Bot gọi Telegram `get_chat_member` mỗi lần user bấm lấy dữ liệu. Vì vậy nếu user tham gia nhóm xong rồi rời nhóm, lần lấy dữ liệu tiếp theo sẽ bị chặn.

## Lệnh Người Dùng

- `/start` — bắt đầu dùng bot và hiện menu button.
- `/help` — xem hướng dẫn.
- `/get` — nhận một dòng dữ liệu nếu đủ điều kiện.
- `/status` — xem trạng thái tài khoản, cooldown, lượt lấy và dữ liệu còn lại.

Người dùng cũng có thể dùng các button dưới tin nhắn:

- `📦 Lấy dữ liệu`
- `📊 Trạng thái`
- `❓ Hướng dẫn`
- `👥 Vào nhóm`
- `✅ Kiểm tra tham gia`

## Lệnh Admin

### Dữ Liệu

- `/adddata <nội_dung>` — thêm một hoặc nhiều dòng dữ liệu.
- Gửi file `.txt` — thêm dữ liệu hàng loạt, mỗi dòng là một item.
- `/stats` — xem thống kê hệ thống.
- `/history [n]` — xem các dòng đã gửi gần nhất.
- `/cleardata` — xóa dữ liệu chưa gửi.
- `/cleardata all confirm` — xóa toàn bộ dữ liệu, bao gồm dữ liệu đã gửi.

### Cài Đặt

- `/setcooldown 30s` — đặt cooldown 30 giây.
- `/setcooldown 15m` — đặt cooldown 15 phút.
- `/setcooldown 2h` — đặt cooldown 2 giờ.
- `/setmaxreq <n>` — giới hạn số lần lấy cho user thường, `0` là không giới hạn.
- `/setmode free|paid` — chuyển chế độ miễn phí/trả phí.
- `/togglebot` — bật/tắt bot.
- `/settings` — xem cấu hình hiện tại.

### User Management

- `/users [n]` — danh sách user gần nhất.
- `/userinfo <id>` — xem thông tin một user.
- `/ban <id>` — cấm user.
- `/unban <id>` — bỏ cấm user.
- `/resetuser <id>` — reset cooldown và số lượt lấy.
- `/setpremium <id> on` — bật Premium cho user.
- `/setpremium <id> off` — tắt Premium.

User Premium không bị cooldown và không bị giới hạn bởi `/setmaxreq`.

## Backup Database

SQLite đang dùng WAL mode, nên nên backup bằng SQLite Backup API thay vì chỉ copy file `.db`.

Chạy backup thủ công:

```powershell
python backup_db.py
```

Tuỳ chọn:

```powershell
python backup_db.py --db data/bot_data.db --out backups --keep 14
```

Ý nghĩa:

- `--db` — database nguồn.
- `--out` — thư mục lưu backup.
- `--keep` — số bản backup mới nhất cần giữ.

Thư mục `backups/` đã được ignore và không nên push lên GitHub.

## Chạy 24/7 Trên Windows

Nếu không dùng VPS, có thể chạy trên máy Windows 24/7.

### Điều Kiện

- Máy phải luôn bật.
- Có internet ổn định.
- Tắt sleep/hibernate.
- Không di chuyển thư mục dự án.

Tắt sleep/hibernate:

```powershell
powercfg /change standby-timeout-ac 0
powercfg /change hibernate-timeout-ac 0
powercfg /change monitor-timeout-ac 10
```

### Script Local

Có thể dùng file local:

- `run_bot.bat` — chạy bot và ghi log vào `logs/bot.log`.
- `backup_bot.bat` — chạy backup và ghi log vào `logs/backup.log`.

Các file `.bat` và `logs/` đã được ignore để tránh commit thông tin máy cá nhân.

Xem log:

```powershell
Get-Content logs\bot.log -Tail 100
Get-Content logs\backup.log -Tail 100
```

### Task Scheduler

Có thể dùng Windows Task Scheduler để chạy backup hằng ngày và chạy bot khi đăng nhập. Nếu không tạo được task do quyền Windows, có thể đặt `run_bot.bat` vào Startup folder:

```text
%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup
```

## Bảo Mật

- Không commit `.env`.
- Không commit `data/`, `backups/`, `logs/`.
- Không chia sẻ `BOT_TOKEN` hoặc database thật.
- Dùng `LOG_LEVEL=INFO` khi chạy production.
- Không bật `DEBUG` khi chạy thật vì log có thể chứa thông tin nhạy cảm.
- Chỉ cấp quyền admin cho Telegram ID tin cậy.
- Khi nghi ngờ token bị lộ, revoke token ở `@BotFather` và cập nhật `.env`.
- Backup database định kỳ và lưu ở nơi riêng tư.

## Đưa Code Lên GitHub

Kiểm tra trạng thái:

```powershell
git status --short --ignored
```

Các mục sau phải ở trạng thái ignored:

- `.env`
- `data/`
- `backups/`
- `logs/`
- `AI_CONTEXT.md`
- `*.bat`

Commit file an toàn:

```powershell
git add README.md requirements.txt bot.py config.py database.py backup_db.py handlers utils .gitignore .env.example .gitattributes
git commit -m "Update bot documentation and production setup"
git push
```

Không dùng `git add .` nếu chưa kiểm tra kỹ file nhạy cảm.

## Xử Lý Lỗi Thường Gặp

### `ModuleNotFoundError: No module named 'dotenv'`

Cài dependencies:

```powershell
pip install -r requirements.txt
```

Hoặc chọn đúng Python interpreter trong VS Code.

### `There is no current event loop in thread 'MainThread'`

Dự án đã có helper tạo event loop trong `bot.py`. Nếu vẫn gặp lỗi, kiểm tra version `python-telegram-bot` và cài lại dependencies:

```powershell
pip install -r requirements.txt
```

### Bot Không Kiểm Tra Được Nhóm

- Kiểm tra `REQUIRED_GROUP_ID` đúng chưa.
- Thêm bot vào nhóm/supergroup.
- Với nhóm private, dùng ID dạng `-100...`.
- Kiểm tra user thực sự đã tham gia nhóm chưa.

### Bot Không Online Khi Máy Tắt

Nếu máy tắt hoàn toàn, bot local sẽ offline. Muốn bot vẫn chạy khi máy tắt, cần dùng VPS/server/cloud.

## Checklist Production

- [ ] `.env` đã có token thật và admin ID đúng.
- [ ] `LOG_LEVEL=INFO`.
- [ ] Bot đã được thêm vào nhóm bắt buộc.
- [ ] User chưa vào nhóm bị chặn.
- [ ] User rời nhóm bị chặn lại.
- [ ] User Premium bỏ qua cooldown và max request.
- [ ] `/cleardata all` chỉ cảnh báo, `/cleardata all confirm` mới xóa thật.
- [ ] Backup tạo được file trong `backups/`.
- [ ] `.env`, `data/`, `backups/`, `logs/` không xuất hiện trên GitHub.

