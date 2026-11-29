# HƯỚNG DẪN KẾT NỐI FACEBOOK & CẤP LẠI TOKEN

## 1. Chuẩn bị trên Meta for Developers

1. Tạo hoặc mở ứng dụng tại Meta for Developers (chế độ **Business** hoặc **Consumer** hỗ trợ Facebook Login for Business).
2. Thêm sản phẩm **Facebook Login**, cấu hình Valid OAuth Redirect URI:
   `http://localhost:8765/callback`
3. Các quyền (scopes) cần thiết:
   - `pages_show_list` — liệt kê Fanpage được quản lý
   - `pages_read_engagement` — đọc tương tác & bình luận
   - `pages_read_user_content` — đọc nội dung & bình luận người dùng
   - `pages_manage_posts` — đăng & lên lịch Reels
   - `pages_manage_engagement` — phản hồi bình luận
   - `read_insights` — đọc số liệu Insights thật

> Lưu ý: Để xuất bản công khai cho người dùng ngoài danh sách Tester/Admin của App, ứng dụng cần vượt qua **App Review** (Advanced Access) và xác minh doanh nghiệp (Business Verification) theo chính sách hiện hành của Meta.

## 2. Kết nối trong Studio Pro

1. Mở `START_AUTOPILOT.bat` -> chọn Tab **🚀 Autopilot 10.0 (6 Fanpage)** -> **2. Kết nối Facebook**.
2. Nhập `META_APP_ID` và `META_APP_SECRET` rồi bấm **💾 Lưu App ID/Secret** (được lưu vào Windows Credential Manager, không ghi vào mã nguồn).
3. Bấm **🔗 KẾT NỐI 6 FANPAGE**. Trình duyệt sẽ mở trang đăng nhập chính thức của Facebook.
4. Đăng nhập bằng tài khoản quản trị 6 Fanpage và cấp quyền.
5. Sau khi chuyển hướng về `http://localhost:8765/callback`, hệ thống tự động đổi sang Long-Lived Token, đối chiếu 6 Fanpage và cập nhật `page_id` vào `fanpage_profiles.json` & `scheduler_config.json`.

## 3. Xử lý khi Token hết hạn hoặc bị thu hồi

- Hệ thống kiểm tra tự động qua `MetaConnectionManager.check_token_health()` và cảnh báo trước 7 ngày.
- Khi cần cấp lại token: vào Tab **2. Kết nối Facebook** -> bấm **🔗 KẾT NỐI 6 FANPAGE** để xác thực lại.
- Nếu muốn hủy toàn bộ token cục bộ: gọi `MetaConnectionManager().disconnect()`.
