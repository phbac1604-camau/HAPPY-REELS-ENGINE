# HAPPY SOCIAL AI FACTORY 20.0 – CLOUD AUTOPILOT

Nhà máy sản xuất, kiểm định chất lượng, lập lịch xuất bản, chăm sóc bình luận, phân tích dữ liệu và tự học chiến lược nội dung cho **6 Fanpage Facebook Reels** (18 Reels/ngày • 540 Reels/30 ngày • Múi giờ `Asia/Ho_Chi_Minh`), vận hành tự động trên Cloud mà không cần bật máy tính cá nhân 24/24.

## 1. Danh sách 6 Fanpage mục tiêu

| STT | Tên Fanpage | Username | Khung giờ cố định |
| :--- | :--- | :--- | :--- |
| 1 | **Điều May Mắn** | `dieumayman68` | `06:30` • `11:30` • `19:30` |
| 2 | **Tiến Bước** | `tienbuoc68` | `06:30` • `11:30` • `19:30` |
| 3 | **Lòng Biết Ơn** | `longbieton68` | `06:30` • `11:30` • `19:30` |
| 4 | **Sống Thuận Nhịp** | `songthuannhip68` | `06:30` • `11:30` • `19:30` |
| 5 | **Điều Tuyệt Vời** | `dieutuyetvoi168` | `06:30` • `11:30` • `19:30` |
| 6 | **Thiên Nhiên** | `thiennhien68` | `06:30` • `11:30` • `19:30` |

## 2. Toàn bộ các Module cốt lõi

- **Giao diện Web Cloud 18 màn hình (Responsive Sáng/Tối):** `web_dashboard/index.html`, `web_dashboard/styles.css`, `web_dashboard/app.js`
- **Giao diện Desktop Studio Pro (Giữ nguyên 5 bước + Tab 6 Autopilot):** `01_Reels_AI_Studio_Pro.py`, `autopilot_dashboard_ui.py`
- **Điều phối 12 AI Agent:** `ai_agent_orchestrator.py`
- **Trình thiết kế & thực thi Workflow Node-based (16 loại node + 6 mẫu Fanpage):** `workflow_engine.py`, `workflows/*.workflow.json`
- **Adaptive Brain V70 (Hồ sơ 11 chiều + Chiến lược 70-20-10 + Rollback):** `ai_reels_brain.py`, `fanpage_profiles.json`
- **Headless Cloud Video Studio (Pillow + FFmpeg + FFprobe):** `cloud_video_renderer.py`, `content_factory_20.py`
- **Kiểm soát hạn mức & Tự phục hồi:** `zero_cost_manager.py`, `ai_self_healing.py`
- **Meta Graph API (OAuth, Insights, Publish, Comments, Scheduler, Report):** `meta_connection_manager.py`, `facebook_analytics.py`, `ai_trend_hunter.py`, `ai_content_strategy.py`, `video_quality_checker.py`, `facebook_reels_publisher.py`, `reels_scheduler.py`, `ai_comment_manager.py`, `ai_daily_report.py`
- **10 GitHub Actions Workflows:** `.github/workflows/*.yml` + `cloud_cli_runner.py`
- **Phân tích hệ thống tham khảo & Kiến trúc:** `REFERENCE_SYSTEM_ANALYSIS.md`, `ARCHITECTURE_20.md`

## 3. Lưu ý Bảo mật bắt buộc trước khi vận hành Live

1. **Thu hồi khóa cũ:** Mọi API key từng xuất hiện trong mã nguồn gốc trước đây đã được gỡ bỏ hoàn toàn khỏi mã nguồn và không được đẩy lên GitHub. Chủ tài khoản cần thu hồi (revoke) khóa cũ trên Google AI Studio / DeepSeek và tạo khóa mới.
2. **Cấu hình GitHub Secrets trên `HAPPY-REELS-ENGINE`:**
   - `GEMINI_API_KEY`, `DEEPSEEK_API_KEY`
   - `META_APP_ID`, `META_APP_SECRET`, `META_USER_ACCESS_TOKEN`
   - `REELS_LIVE_APPROVED` (chỉ đặt `true` sau khi chủ tài khoản đã duyệt bài đăng thử đầu tiên).
