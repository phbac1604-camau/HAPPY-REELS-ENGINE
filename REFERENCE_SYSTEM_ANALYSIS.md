# PHÂN TÍCH HỆ THỐNG THAM KHẢO (`https://lephucnhat.vn/he-thong-ai/`)

> **Nguồn kiểm chứng:** Truy cập trực tiếp nội dung công khai tại `https://lephucnhat.vn/he-thong-ai/` (HTTP 200 OK).  
> **Nguyên tắc:** Không sao chép mã nguồn độc quyền, thương hiệu, văn bản bản quyền hoặc tài nguyên riêng của trang tham khảo. Phân biệt rõ **(A) Chức năng quan sát được trực tiếp**, **(B) Tuyên bố/chức năng chưa thể xác minh từ frontend**, và **(C) Đề xuất kiến trúc riêng cho HAPPY SOCIAL AI FACTORY 20.0**.

---

## 1. Tổng quan & Mô hình điều hành của trang tham khảo

- **Tên hiển thị trên trang:** `MASTER COMMAND 3.0 (WEB-OS)` — thuộc hệ sinh thái Happy Run 108.
- **Mô hình vận hành 2 lớp (Web-OS + Local Agent):**
  - **Lớp 1 — Web-OS tĩnh (GitHub Pages):** Trang HTML/JS một trang (Single-Page) đóng vai trò trung tâm hướng dẫn, sinh bộ cài đặt cục bộ (`.bat`, `.ps1`, `.env.template`, `.py`), kiểm tra quy tắc caption, tra cứu lỗi và đọc file JSON lịch sử chạy chiến dịch do người dùng tải lên từ máy tính.
  - **Lớp 2 — Local Agent trên máy Windows cá nhân:** Đòi hỏi máy tính cá nhân bật vào giờ chạy (qua Windows Task Scheduler), dùng Playwright mở Chrome Profile đã đăng nhập sẵn để thao tác giao diện Meta Business Suite (`reels_composer`), chụp màn hình gửi Telegram và điều khiển từ xa qua Chrome Remote Desktop.

---

## 2. Phân loại: Quan sát thực tế vs. Chưa xác minh vs. Đề xuất riêng cho 20.0

### A. Chức năng quan sát & kiểm chứng được trực tiếp trên trình duyệt (Verified Public UI)

| Nhóm | Nội dung quan sát thực tế |
| :--- | :--- |
| **Giao diện & Bố cục** | Single-page chia thành: Thanh hệ sinh thái → Thanh trạng thái → Header (nút Sáng/Tối `🌙`/`☀️` chuyển class `dark` trên `<html>`, 3 nút chọn góc nhìn người dùng) → Hero KPI → Sơ đồ luồng 6 khối → 8 Trụ cột (có lọc tab) → 12 Mô-đun tương tác. |
| **Công nghệ Frontend xác minh được** | HTML5 + Vanilla JS inline, Tailwind CSS Play CDN (`cdn.tailwindcss.com/3.4.17`), Google Fonts (`Be Vietnam Pro`, `Plus Jakarta Sans`, `JetBrains Mono`), `localStorage`, FileReader API để đọc JSON cục bộ, triển khai qua GitHub Pages. |
| **Các công cụ Client-side hoạt động thật** | • **Mô-đun 01:** Form sinh câu lệnh & tải 4 tệp mẫu cài đặt.<br>• **Mô-đun 02:** Bộ đếm ký tự caption real-time (`/100`), kiểm tra câu hỏi mở và tạo hashtag.<br>• **Mô-đun 03:** Sơ đồ 6 khối bấm xem chi tiết.<br>• **Mô-đun 04:** Checklist 10 bước lưu vào `localStorage`.<br>• **Mô-đun 05:** Tìm kiếm/lọc nhanh mã lỗi (401, 402, FFmpeg PATH...).<br>• **Mô-đun 06 & 08:** Lắp ghép 5 bước workflow dropdown và xuất JSON / System Prompt.<br>• **Mô-đun 11 & 12:** Đọc file `browser_publish_history.json` từ máy người dùng; xuất/nhập JSON cấu hình. |

### B. Chức năng chỉ dừng ở mức mô phỏng tĩnh hoặc chưa thể xác minh từ trang công khai (Unverified / Simulated)

1. **Mô-đun 09 (Multi-AI Simulator) là mô phỏng tĩnh:** Khi bấm *"Thử nghiệm kết nối"*, giao diện in ra thông báo `HTTP 200 OK (340ms)` giả lập bằng JavaScript, **không phát sinh request mạng thực tế** tới DeepSeek, Gemini hay Vertex AI.
2. **Số liệu trạng thái *"HOẠT ĐỘNG 100%"* và bảng mẫu *"19/24 kênh"*:** Là dữ liệu mẫu tĩnh nhúng trong HTML (bảng mẫu hiển thị từ `#02` đến `#25`, thiếu `#01`), không có kết nối telemetry thời gian thực tới backend khi chưa nạp file thủ công.
3. **Độ ổn định dài hạn của cơ chế Playwright điều khiển Meta Business Suite:** Chưa thể kiểm chứng từ trang tĩnh; bản thân tài liệu trên trang cũng ghi nhận rủi ro *UI Drift* (Facebook đổi giao diện làm gãy selector), popup che nút upload và nguy cơ checkpoint khi tự động hóa trình duyệt.

### C. Ưu điểm & Hạn chế rút ra

- **Ưu điểm:**
  - Trải nghiệm giao diện tiếng Việt trực quan, phân chia card/mô-đun rõ ràng, hỗ trợ tốt Dark/Light theme.
  - Không nhúng khóa bí mật vào trang tĩnh công khai; tận dụng tốt GitHub Pages miễn phí.
  - Có bộ công cụ kiểm tra quy tắc nội dung (hook/caption/hashtag) và tra cứu lỗi ngay trên trình duyệt.
- **Hạn chế nếu áp dụng nguyên trạng cho mục tiêu Cloud Autopilot 20.0:**
  - Phụ thuộc vào **máy tính Windows bật sẵn** và **Playwright tự động hóa trình duyệt** (trái với yêu cầu *không cần bật PC 24/24* và *tuân thủ Meta Graph API chính thức, không lấy cookie/session trình duyệt*).
  - Workflow Builder trên trang tham khảo chỉ là 5 ô dropdown tuyến tính, chưa phải trình thiết kế node có nhánh điều kiện (`Condition`), vòng lặp có giới hạn và kiểm duyệt (`Human Approval`).
  - Có nút mô phỏng kết nối trả về kết quả giả lập — điều mà **HAPPY SOCIAL AI FACTORY 20.0** nghiêm cấm (mọi nút phải thực thi thật hoặc ghi rõ trạng thái `Chưa kết nối` / kích hoạt qua `workflow_dispatch` xác thực).

---

## 3. Đề xuất kiến trúc nâng cấp độc lập cho HAPPY SOCIAL AI FACTORY 20.0

Để khắc phục triệt để các hạn chế trên và đáp ứng 100% yêu cầu vận hành 6 Fanpage (18 Reels/ngày, 540 Reels/30 ngày, không cần bật PC 24/24, không thuê VPS):

1. **Thay Playwright trình duyệt bằng Meta Graph Reels Publishing API chính thức:** Đặt lịch trước tối đa 48h hoặc xuất bản qua GitHub Actions cron (`reels_publish.yml`) với cơ chế khóa chống trùng và đối soát `reconcile_reel`.
2. **Tách đôi Public Dashboard (GitHub Pages) và Private Cloud Engine (GitHub Actions):**
   - Website công khai tuyệt đối không chứa token, API key hay dữ liệu người bình luận; kết nối điều khiển thật thông qua **GitHub REST `workflow_dispatch` API** (với Fine-grained PAT do quản trị viên nhập phiên làm việc, chỉ giữ trong RAM/session hoặc gọi trực tiếp tới GitHub Actions UI riêng tư) — không tạo nút giả.
3. **Cloud Headless Video Renderer (`cloud_video_renderer.py`):** Dùng Pillow + FFmpeg + FFprobe dựng video 1080×1920 loop 16s trực tiếp trên Ubuntu/Windows runner của GitHub Actions (chế độ `CLOUD`), kết hợp linh hoạt với Studio Pro cục bộ (`LOCAL` / `HYBRID`).
4. **12-Agent Orchestrator + Node-based Workflow Builder thực chất:** Thực thi đồ thị DAG có kiểm soát quyền, timeout, retry, điều kiện rẽ nhánh và giới hạn vòng lặp an toàn (cấm `eval`/`exec` tùy ý).
5. **Zero Cost Manager & AI Self-Healing:** Giám sát phút chạy GitHub Actions (2.000 phút/tháng miễn phí cho tài khoản Free), hạn mức Gemini API, dung lượng lưu trữ và tự động chuyển sang kho dự phòng khi chạm ngưỡng an toàn.
