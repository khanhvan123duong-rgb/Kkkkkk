# 🎮 Ping Ultimate — Fake Lag Key System

Hệ thống cấp key Fake Lag tự động qua Link4m, tích hợp trang Admin đầy đủ.

## 🚀 Deploy lên Render (miễn phí)

### Bước 1: Đưa lên GitHub
1. Tạo repo mới trên GitHub (Private hoặc Public)
2. Upload toàn bộ folder này lên repo
3. Đảm bảo file `server.py`, `requirements.txt`, `render.yaml` có trong root

### Bước 2: Deploy trên Render
1. Vào [render.com](https://render.com) → Đăng nhập
2. Nhấn **New** → **Web Service**
3. Kết nối GitHub repo vừa tạo
4. Render sẽ tự đọc `render.yaml` và cấu hình tự động
5. Nhấn **Deploy** → Chờ build xong (~2 phút)
6. Nhận URL dạng: `https://ping-ultimate-fakelag.onrender.com`

### Bước 3: Cài đặt Persistent Disk (BẮT BUỘC để không mất data)
1. Vào service trên Render → **Settings** → **Disks**
2. Thêm disk: Mount Path = `/data`, Size = 1 GB
3. Nhấn Save — **data sẽ không bao giờ bị mất dù Render ngủ đông**

## 🔐 Tài Khoản Admin

- **Tài khoản:** `hieu-vkhanh`
- **Mật khẩu:** `123`
- **Đường dẫn:** `/admin-login`

## 📋 Tính Năng

### Trang Chủ (`/`)
- ✅ Menu 3 sọc (hamburger) với các mục: Trang Chủ, Admin, Nhóm
- ✅ Nút to **GET KEY FAKE LAG**
- ✅ Chọn app: **FAKE LAG** | Thời hạn: **12 Tiếng**
- ✅ Tạo link Link4m thật — người dùng phải vượt nhiệm vụ
- ✅ Giới hạn **3 key/ngày** theo giờ Việt Nam — có đồng hồ đếm ngược
- ✅ Chống spam: cùng IP + cùng thiết bị mới cấp key
- ✅ Anti-bypass: phát hiện khi không vượt link thật
- ✅ Thông tin Admin + link Telegram + link nhóm

### Trang Admin (`/admin-login`)
- ✅ Màn hình loading VIP khi vào
- ✅ Đăng nhập bảo mật (sai thông báo ngay)
- ✅ **Tab Tổng Quan:** Tổng số key, đang hoạt động, hết hạn, link đã tạo, IP vượt hạn
- ✅ **Tab Quản Lý Key:** Toàn bộ key, tìm kiếm, xóa, reset
- ✅ **Tab Ngày/IP:** Kiểm tra IP nào lấy key hôm nay, reset giới hạn IP
- ✅ **Tab Tạo Link:** Tạo link Link4m admin (không giới hạn)
- ✅ **Tab API & Settings:** Cấu hình key mặc định, đổi mật khẩu admin, tài liệu API

### API Endpoints (cho tool bên ngoài)
| Endpoint | Method | Mô tả |
|---|---|---|
| `/api/verify` | POST | Xác thực key + HWID |
| `/api/check_expiry` | GET/POST | Kiểm tra hạn (chỉ đọc) |
| `/healthz` | GET | Health check server |

### Auto Ping (giữ Render không ngủ)
- 3 luồng ping tự động mỗi 14 phút (offset 0, 4.5, 7 phút)
- Server được ping ~mỗi 4.5 phút → không bao giờ sleep

## 🔑 Cách Hoạt Động

```
User nhấn "GET KEY FAKE LAG"
    → Chọn FAKE LAG + 12 Tiếng → Xác Nhận
    → Server gọi Link4m API tạo link thật
    → Hiển thị link + nút sao chép
    → User nhấn link → làm nhiệm vụ link4m
    → Chuyển về /getkey-page?token=XXX
    → Server kiểm tra: cùng IP + cùng thiết bị + đã vượt thật
    → Cấp key FAKELAG-XXXXXXXXXX
    → User sao chép key dùng trong tool
```

## ⚠️ Lưu Ý

- Phải cài Persistent Disk `/data` trên Render để data không mất
- Không cần thêm file nhạc (.mp3) — có thể thêm sau nếu muốn
- Link4m API token: `69cb3ea598c5fa4c2c4c414d` (đã tích hợp sẵn)
- Nếu deploy trên Render free tier: service sẽ ngủ sau 15 phút không có request — 3 worker ping tự động sẽ ngăn điều này

## 👥 Đội Ngũ

- **ADMIN 1:** Hieu Mod Game — [t.me/Hieumodgamez](https://t.me/Hieumodgamez)
- **ADMIN 2:** Melon VPN - Van Khanh — [t.me/anhnhoem002](https://t.me/anhnhoem002)
- **Nhóm:** [t.me/PingUltimateGr](https://t.me/PingUltimateGr)
