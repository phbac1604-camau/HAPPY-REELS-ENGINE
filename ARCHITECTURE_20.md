# KIẾN TRÚC HỆ THỐNG — HAPPY SOCIAL AI FACTORY 20.0 (CLOUD AUTOPILOT)

## 1. Sơ đồ tổng quan hai lớp (Zero-Secret Public UI + Private Cloud Engine)

```mermaid
flowchart TD
    Admin["Quản trị viên (Điện thoại / Máy tính)"] -->|"HTTPS (Xem trạng thái, thiết kế Workflow, đọc JSON trong RAM)"| Pages["GitHub Pages (Public Repo: HAPPY-REELS-DASHBOARD)"]
    Admin -->|"Fine-grained PAT phiên trình duyệt (workflow_dispatch)"| Actions["GitHub Actions (Private Repo: HAPPY-REELS-ENGINE)"]
    Actions -->|"Điều phối 12 AI Agent + ZeroCostManager"| Factory["Content Factory 20.0 & Adaptive Brain V70"]
    Factory -->|"Pillow + FFmpeg Headless (1080x1920 Loop 16s)"| Renderer["cloud_video_renderer.py"]
    Renderer -->|"FFprobe QC + SHA-256 + Chống nhầm Fanpage"| QC["video_quality_checker.py"]
    QC -->|"Meta Reels API chính thức (Dry Run mặc định)"| Meta["6 Fanpage Facebook Reels"]
    Meta -->|"Insights 7/30/90d & Bình luận"| Analytics["facebook_analytics.py + ai_comment_manager.py"]
    Analytics -->|"Cập nhật 21:30 & Báo cáo 22:00"| Report["ai_daily_report.py (HTML / JSON / Excel)"]
```

## 2. Phân tách bảo mật hai Repository

1. **`HAPPY-REELS-DASHBOARD` (Public — GitHub Pages):**
   - Chỉ chứa mã tĩnh của `web_dashboard/` (`index.html`, `styles.css`, `app.js`, `.nojekyll`).
   - **Tuyệt đối không chứa:** API key, Meta Access Token, dữ liệu Insights riêng tư hoặc thông tin cá nhân người bình luận.
   - Mọi thao tác điều hành từ xa gọi thẳng GitHub REST API `workflow_dispatch` tới kho riêng tư bằng PAT chỉ lưu trong `sessionStorage` (tự xóa khi đóng tab), hoặc mở trực tiếp giao diện GitHub Actions riêng tư.

2. **`HAPPY-REELS-ENGINE` (Private — Cloud Worker & Studio Pro):**
   - Lưu trữ toàn bộ mã nguồn Python điều hành, 10 workflow `.github/workflows/*.yml`, 6 workflow mẫu `workflows/*.workflow.json` và cấu hình không nhạy cảm (`fanpage_profiles.json`, `scheduler_config.json`).
   - Toàn bộ khóa bí mật (`GEMINI_API_KEY`, `DEEPSEEK_API_KEY`, `META_APP_ID`, `META_APP_SECRET`, `META_USER_ACCESS_TOKEN`, `REELS_LIVE_APPROVED`) lưu trong **GitHub Actions Encrypted Secrets** (trên Cloud) và **Windows Credential Manager** (trên máy cục bộ qua `security_vault.py`).
   - Lịch sử Git đẩy lên kho mới được khởi tạo sạch từ cây mã nguồn đã khử 100% khóa cũ.

## 3. Đánh giá năng lực dựng 540 Reels/tháng trong hạn mức miễn phí

- **Kết quả đo thực tế (`test_07`):** Dựng 1 video Reel chuẩn dọc `1080×1920`, thời lượng loop `16.0 giây`, lớp phủ tiếng Việt Pillow + luồng âm thanh AAC `160k` bằng `cloud_video_renderer.py` mất trung bình **~5.71 giây/video**.
- **Tổng thời gian cho 540 Reels/30 ngày (18 Reels/ngày):**
  - Thời gian dựng FFmpeg thuần: `540 × 5.71s ≈ 51.4 phút/tháng`.
  - Cộng thời gian khởi tạo runner & cache (30 lượt chạy gộp buổi sáng): `~24.0 phút/tháng`.
  - **Tổng cộng ước tính:** **~75.4 phút GitHub Actions/tháng** (chỉ chiếm **~3.8%** hạn mức 2.000 phút Linux miễn phí/tháng của tài khoản GitHub Free, ngay cả trên Private Repo).
- **Cơ chế dự phòng đa tầng (`zero_cost_manager.py`):**
  - `< 80%` hạn mức: Chế độ `CLOUD` toàn phần.
  - `80% – 92%` hạn mức: Chuyển sang `HYBRID` (ưu tiên tái sử dụng B-Roll đã chuẩn hóa).
  - `>= 92%` hạn mức: Tự động dừng dựng mới trên Cloud, rút video từ **kho dự phòng 48h** hoặc chuyển về `LOCAL` Studio Pro.

## 4. Phương án sao lưu & Khôi phục thảm họa (Backup & Disaster Recovery)

1. **Sao lưu cục bộ 1 chạm:** Chạy `BACKUP.bat` tạo bản chụp theo dấu thời gian tại `backups/backup_YYYYMMDD_HHMMSS/`.
2. **Sao lưu trên Cloud:** Các workflow xuất Artifact lưu trữ có thời hạn (`publish-ledger`, `daily-reports-22h`, `v70-learning-snapshots`) trong 14–30 ngày trên GitHub Actions Artifacts.
3. **Khôi phục phiên bản chiến lược AI (Rollback V70):** Gọi `V70AdaptiveBrain().rollback_version("v60.1")` hoặc nút **KHÔI PHỤC PHIÊN BẢN** trên Studio để hoàn tác trọng số ngay lập tức nếu một phiên bản chiến lược giảm hiệu quả.
4. **Đối soát chống đăng trùng khi gián đoạn mạng:** `publish_ledger.db` lưu `remote_video_id` ngay từ bước `upload_phase=start`; khi chạy lại, `reconcile_reel()` kiểm tra trạng thái thật trên Meta trước khi quyết định thử lại.
