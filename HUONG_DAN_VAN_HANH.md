# HƯỚNG DẪN VẬN HÀNH CLOUD AUTOPILOT 20.0 & KHÔI PHỤC SỰ CỐ

## 1. Kiến trúc vận hành không cần bật máy tính 24/24

1. **Giao diện Web điều khiển từ điện thoại / máy tính:** Mở URL GitHub Pages của kho công khai `HAPPY-REELS-DASHBOARD`.
2. **Kho điều hành tự động trên mây:** Kho riêng tư `HAPPY-REELS-ENGINE` tự động chạy theo lịch `Asia/Ho_Chi_Minh`:
   - `04:30`: Gộp đồng bộ Insights + săn xu hướng + lập kế hoạch 18 Reels + kiểm kho (`content_factory.yml`).
   - `05:00`: Dựng 18 Reels dọc `1080×1920` loop `16s` bằng FFmpeg headless (`video_production.yml`).
   - `06:25 / 11:25 / 19:25`: Xuất bản / kiểm tra lịch đăng (`reels_publish.yml` — lưu ý cron GitHub Actions có thể dao động vài phút; hệ thống ưu tiên đặt lịch `SCHEDULED` trước 48h trên Meta API khi token hỗ trợ).
   - `21:55`: Gộp xử lý bình luận + tự học V70 + xuất báo cáo 22h HTML/JSON/Excel (`daily_report.yml`).

## 2. Thiết lập GitHub Secrets trên `HAPPY-REELS-ENGINE`

Vào `Settings -> Secrets and variables -> Actions` của kho riêng tư `HAPPY-REELS-ENGINE` và thêm:

- `GEMINI_API_KEY`: Khóa Gemini API mới (sau khi đã thu hồi khóa cũ).
- `DEEPSEEK_API_KEY`: Khóa DeepSeek mới (tùy chọn dự phòng).
- `META_APP_ID`: App ID của ứng dụng Meta.
- `META_APP_SECRET`: App Secret của ứng dụng Meta.
- `META_USER_ACCESS_TOKEN`: Long-lived User/System User Token có quyền quản trị 6 Fanpage.
- `REELS_LIVE_APPROVED`: Đặt `false` khi chạy thử Dry Run; chỉ đổi sang `true` sau khi chủ tài khoản đã duyệt bài đăng thử đầu tiên.

## 3. Quy trình nghiệm thu & Đăng thử 1 Reel có phê duyệt

1. Mở `Actions` trên `HAPPY-REELS-ENGINE` -> chạy `Video Production` với `limit = 1` để kiểm tra video xuất ra trong mục Artifacts.
2. Kiểm tra báo cáo QC hoàn tất 100%, tải thử video về xem nội dung và âm thanh.
3. Sau khi xác nhận đạt yêu cầu, đặt `REELS_LIVE_APPROVED = true`, bật `"enabled": true` cho **1 Fanpage thử nghiệm** trong `scheduler_config.json`, rồi bấm `Run workflow` trên `Reels Publish` với `live_mode = true`.
4. Kiểm tra đường dẫn `permalink_url` trên Fanpage thật, sau đó mới bật `"enabled": true` cho đủ 6 Fanpage.
