# -*- coding: utf-8 -*-
"""
autopilot_dashboard_ui.py — Dashboard Trung Tâm cho HAPPY FACEBOOK REELS AI AUTOPILOT 10.0.

Tích hợp vào 01_Reels_AI_Studio_Pro.py như Tab thứ 6, cung cấp đủ 13 màn hình
và 10 nút điều khiển chính kết nối trực tiếp với các module vận hành thật.
"""

from __future__ import annotations

import json
import threading
from datetime import datetime
from pathlib import Path
from typing import Any

import customtkinter as ctk

import ai_reels_brain as brain
import security_vault as vault
from ai_comment_manager import AICommentManager
from ai_content_strategy import AIContentStrategy
from ai_daily_report import AIDailyReport
from ai_trend_hunter import AITrendHunter
from facebook_analytics import FacebookAnalyticsEngine
from facebook_reels_publisher import FacebookReelsPublisher
from meta_connection_manager import MetaConnectionManager, VN_TZ
from reels_production_adapter import ReelsProductionAdapter
from video_quality_checker import VideoQualityChecker

BASE_DIR = Path(__file__).resolve().parent


def build_autopilot_dashboard_tab(parent_frame: ctk.CTkFrame, app: Any) -> None:
    """Xây dựng giao diện Dashboard Trung Tâm Autopilot 10.0 trong Tab 6."""
    parent_frame.grid_columnconfigure(0, weight=1)
    parent_frame.grid_rowconfigure(1, weight=1)

    conn_mgr = MetaConnectionManager()
    analytics = FacebookAnalyticsEngine(conn_mgr=conn_mgr)
    hunter = AITrendHunter(analytics=analytics)
    strategy = AIContentStrategy()
    adapter = ReelsProductionAdapter(strategy=strategy)
    qc = VideoQualityChecker()
    publisher = FacebookReelsPublisher(conn_mgr=conn_mgr, qc=qc, dry_run=True)
    comment_mgr = AICommentManager(conn_mgr=conn_mgr)
    reporter = AIDailyReport(BASE_DIR)
    v60_engine = brain.V60AdaptiveEngine(BASE_DIR)

    # 1. THANH ĐIỀU KHIỂN CHÍNH (10 NÚT ĐIỀU KHIỂN CHÍNH)
    ctrl_bar = ctk.CTkFrame(parent_frame, fg_color="#111827", corner_radius=10, border_width=1, border_color="#2563eb")
    ctrl_bar.grid(row=0, column=0, sticky="ew", padx=6, pady=(4, 6))

    lbl_ap_state = ctk.CTkLabel(
        ctrl_bar,
        text="🛡️ CHẾ ĐỘ: DRY RUN (AN TOÀN) | AUTOPILOT: TẠM DỪNG",
        font=ctk.CTkFont(size=13, weight="bold"),
        text_color="#fbbf24",
    )
    lbl_ap_state.pack(anchor="w", padx=12, pady=(8, 4))

    btn_row1 = ctk.CTkFrame(ctrl_bar, fg_color="transparent")
    btn_row1.pack(fill="x", padx=10, pady=(2, 4))
    btn_row2 = ctk.CTkFrame(ctrl_bar, fg_color="transparent")
    btn_row2.pack(fill="x", padx=10, pady=(2, 8))

    # 2. TABVIEW 13 MÀN HÌNH
    tabs = ctk.CTkTabview(parent_frame, fg_color="#0f172a")
    tabs.grid(row=1, column=0, sticky="nsew", padx=6, pady=(0, 6))

    screen_names = [
        "1. Tổng quan 6 Fanpage",
        "2. Kết nối Facebook",
        "3. Phân tích hiệu suất",
        "4. AI săn xu hướng",
        "5. Kế hoạch nội dung",
        "6. Xưởng sản xuất",
        "7. Kho video chờ đăng",
        "8. Lịch đăng tự động",
        "9. Quản lý bình luận",
        "10. AI tự học V60",
        "11. Báo cáo hằng ngày",
        "12. Nhật ký lỗi",
        "13. Cài đặt",
    ]
    tab_frames = {name: tabs.add(name) for name in screen_names}

    def _make_textbox(frame: ctk.CTkFrame) -> ctk.CTkTextbox:
        tb = ctk.CTkTextbox(frame, font=ctk.CTkFont(family="Consolas", size=13), fg_color="#090d16")
        tb.pack(fill="both", expand=True, padx=8, pady=8)
        return tb

    txt_overview = _make_textbox(tab_frames["1. Tổng quan 6 Fanpage"])
    txt_analytics = _make_textbox(tab_frames["3. Phân tích hiệu suất"])
    txt_trends = _make_textbox(tab_frames["4. AI săn xu hướng"])
    txt_plan = _make_textbox(tab_frames["5. Kế hoạch nội dung"])
    txt_factory = _make_textbox(tab_frames["6. Xưởng sản xuất"])
    txt_queue = _make_textbox(tab_frames["7. Kho video chờ đăng"])
    txt_schedule = _make_textbox(tab_frames["8. Lịch đăng tự động"])
    txt_comments = _make_textbox(tab_frames["9. Quản lý bình luận"])
    txt_learn = _make_textbox(tab_frames["10. AI tự học V60"])
    txt_report = _make_textbox(tab_frames["11. Báo cáo hằng ngày"])
    txt_errors = _make_textbox(tab_frames["12. Nhật ký lỗi"])

    def _log_ui(tb: ctk.CTkTextbox, text: str) -> None:
        def _do():
            tb.delete("1.0", "end")
            tb.insert("1.0", text)
        app.after(0, _do)

    def _refresh_overview():
        profiles = conn_mgr.load_profiles().get("fanpages", {})
        health = conn_mgr.check_token_health()
        lines = [
            f"=== TỔNG QUAN 6 FANPAGE (Cập nhật: {datetime.now(VN_TZ).strftime('%Y-%m-%d %H:%M:%S')}) ===",
            f"Trạng thái kết nối Facebook: {'ĐÃ KẾT NỐI' if health.get('connected') else 'CHƯA KẾT NỐI'}",
            f"Cảnh báo Token: {', '.join(health.get('warnings') or ['Không có'])}",
            "",
        ]
        for pid, prof in profiles.items():
            lines.append(
                f"• {prof.get('display_name')} ({pid}) | Page ID: {prof.get('page_id') or '(chưa xác minh)'} "
                f"| Xác minh: {'✅' if prof.get('verified') else '❌'} | Phiên bản: {prof.get('strategy_version')}"
            )
        _log_ui(txt_overview, "\n".join(lines))

    # --- Màn hình 2: Kết nối Facebook ---
    f_conn = tab_frames["2. Kết nối Facebook"]
    ctk.CTkLabel(
        f_conn,
        text="Kết nối chính thức qua Facebook OAuth 2.0 & Meta Graph API (không lưu mật khẩu, không lấy cookie).",
        font=ctk.CTkFont(size=13, weight="bold"),
    ).pack(anchor="w", padx=10, pady=(10, 4))
    row_app = ctk.CTkFrame(f_conn, fg_color="transparent")
    row_app.pack(fill="x", padx=10, pady=4)
    ent_app_id = ctk.CTkEntry(row_app, placeholder_text="META_APP_ID", width=220)
    ent_app_id.pack(side="left", padx=4)
    ent_app_secret = ctk.CTkEntry(row_app, placeholder_text="META_APP_SECRET", show="*", width=240)
    ent_app_secret.pack(side="left", padx=4)
    cur_id, cur_sec = conn_mgr.get_app_credentials()
    if cur_id:
        ent_app_id.insert(0, cur_id)
    if cur_sec:
        ent_app_secret.insert(0, cur_sec)

    def _save_meta_creds():
        conn_mgr.save_app_credentials(ent_app_id.get(), ent_app_secret.get())
        app._append_step_log("✅ Đã lưu META_APP_ID và META_APP_SECRET vào Windows Credential Manager.", "ok")

    ctk.CTkButton(row_app, text="💾 Lưu App ID/Secret", command=_save_meta_creds, fg_color="#2563eb").pack(side="left", padx=4)
    txt_conn = _make_textbox(f_conn)

    # --- Màn hình 13: Cài đặt ---
    f_cfg = tab_frames["13. Cài đặt"]
    ctk.CTkLabel(
        f_cfg,
        text="Cấu hình an toàn & Bảo mật (khóa lưu trong Windows Credential Manager / .env).",
        font=ctk.CTkFont(size=13, weight="bold"),
    ).pack(anchor="w", padx=10, pady=8)
    txt_cfg = _make_textbox(f_cfg)
    guard = vault.check_resource_guard()
    _log_ui(
        txt_cfg,
        f"Tài nguyên hệ thống: Ổ đĩa trống {guard['disk_free_gb']} GB | RAM {guard['ram_percent']}%\n"
        f"GEMINI_API_KEY: {vault.mask_secret(vault.get_secret('GEMINI_API_KEY'))}\n"
        f"DEEPSEEK_API_KEY: {vault.mask_secret(vault.get_secret('DEEPSEEK_API_KEY'))}\n"
        f"META_APP_ID: {vault.mask_secret(vault.get_secret('META_APP_ID'))}",
    )

    # --- Hành động các nút điều khiển ---
    def _run_bg(fn):
        threading.Thread(target=fn, daemon=True).start()

    def _on_connect_fb():
        tabs.set("2. Kết nối Facebook")
        _log_ui(txt_conn, "⏳ Đang mở trang xác thực Facebook chính thức trên trình duyệt...")
        def _work():
            res = conn_mgr.start_oauth_login()
            _log_ui(txt_conn, json.dumps(res, ensure_ascii=False, indent=2))
            _refresh_overview()
        _run_bg(_work)

    def _on_sync_data():
        tabs.set("3. Phân tích hiệu suất")
        _log_ui(txt_analytics, "⏳ Đang đồng bộ dữ liệu Reels (30 ngày) từ Meta Graph API...")
        def _work():
            res = analytics.sync_historical(days=30)
            summary = analytics.get_summary_by_page(days=30)
            _log_ui(txt_analytics, json.dumps({"sync_result": res, "summary_30d": summary}, ensure_ascii=False, indent=2))
        _run_bg(_work)

    def _on_hunt_trends():
        tabs.set("4. AI săn xu hướng")
        _log_ui(txt_trends, "⏳ Đang nghiên cứu xu hướng (Nội bộ + Lịch VN + Google Trends VN)...")
        def _work():
            res = hunter.run_daily_research(include_public_trends=True)
            _log_ui(txt_trends, json.dumps(res, ensure_ascii=False, indent=2))
        _run_bg(_work)

    def _on_create_18_reels():
        tabs.set("5. Kế hoạch nội dung")
        _log_ui(txt_plan, "⏳ Đang lập kế hoạch & tạo lô 18 Reels cho 6 Fanpage...")
        def _work():
            res = adapter.produce_daily_batches(render_videos=False)
            _log_ui(txt_plan, json.dumps(res, ensure_ascii=False, indent=2))
            _log_ui(txt_factory, f"Đã tạo manifest: {res.get('manifest_file')} ({res.get('total_items')} Reels).")
        _run_bg(_work)

    def _on_dry_run():
        publisher.dry_run = True
        app.after(0, lambda: lbl_ap_state.configure(text="🛡️ CHẾ ĐỘ: DRY RUN (AN TOÀN) | CHẠY THỬ", text_color="#fbbf24"))
        tabs.set("7. Kho video chờ đăng")
        _log_ui(txt_queue, "✅ Đang ở chế độ CHẠY THỬ AN TOÀN (DRY RUN). Không có bài nào được đăng thật lên Facebook.")

    def _on_enable_autopilot():
        publisher.dry_run = False
        app.after(0, lambda: lbl_ap_state.configure(text="🚀 CHẾ ĐỘ: LIVE | AUTOPILOT: ĐANG BẬT", text_color="#10b981"))
        tabs.set("8. Lịch đăng tự động")
        _log_ui(txt_schedule, "✅ Đã bật chế độ Autopilot (06:30 | 11:30 | 19:30 Asia/Ho_Chi_Minh).")

    def _on_pause_autopilot():
        comment_mgr.paused = True
        app.after(0, lambda: lbl_ap_state.configure(text="⏸️ AUTOPILOT: TẠM DỪNG", text_color="#f59e0b"))

    def _on_emergency_stop():
        publisher.dry_run = True
        comment_mgr.paused = True
        app.after(0, lambda: lbl_ap_state.configure(text="🛑 DỪNG KHẨN CẤP — ĐÃ KHÓA XUẤT BẢN", text_color="#ef4444"))
        _log_ui(txt_errors, f"🛑 Dừng khẩn cấp kích hoạt lúc {datetime.now(VN_TZ).isoformat(timespec='seconds')}.")

    def _on_export_report():
        tabs.set("11. Báo cáo hằng ngày")
        def _work():
            out = reporter.export_daily_report()
            _log_ui(txt_report, f"✅ Đã xuất báo cáo tiếng Việt:\n- HTML: {out['html_path']}\n- Excel: {out['xlsx_path']}")
        _run_bg(_work)

    def _on_rollback_version():
        tabs.set("10. AI tự học V60")
        res = v60_engine.rollback_version("v60.1")
        _log_ui(txt_learn, json.dumps(res, ensure_ascii=False, indent=2))

    # 10 nút điều khiển chính
    buttons_1 = [
        ("🔗 KẾT NỐI 6 FANPAGE", _on_connect_fb, "#1877f2"),
        ("📊 ĐỒNG BỘ DỮ LIỆU", _on_sync_data, "#0284c7"),
        ("🔥 AI PHÂN TÍCH XU HƯỚNG", _on_hunt_trends, "#7c3aed"),
        ("🎬 TẠO 18 REELS", _on_create_18_reels, "#059669"),
        ("🧪 CHẠY THỬ AN TOÀN", _on_dry_run, "#d97706"),
    ]
    buttons_2 = [
        ("🚀 BẬT AUTOPILOT", _on_enable_autopilot, "#16a34a"),
        ("⏸️ TẠM DỪNG AUTOPILOT", _on_pause_autopilot, "#ca8a04"),
        ("🛑 DỪNG KHẨN CẤP", _on_emergency_stop, "#dc2626"),
        ("📑 XUẤT BÁO CÁO", _on_export_report, "#0d9488"),
        ("⏪ KHÔI PHỤC PHIÊN BẢN", _on_rollback_version, "#4f46e5"),
    ]
    for label, cmd, color in buttons_1:
        ctk.CTkButton(btn_row1, text=label, command=cmd, fg_color=color, height=34, font=ctk.CTkFont(size=12, weight="bold")).pack(side="left", padx=4, expand=True, fill="x")
    for label, cmd, color in buttons_2:
        ctk.CTkButton(btn_row2, text=label, command=cmd, fg_color=color, height=34, font=ctk.CTkFont(size=12, weight="bold")).pack(side="left", padx=4, expand=True, fill="x")

    _refresh_overview()
