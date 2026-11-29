# -*- coding: utf-8 -*-
"""
ai_daily_report.py — Xuất báo cáo tổng hợp hằng ngày tiếng Việt (HTML + Excel .xlsx).

Đáp ứng đủ 15 mục báo cáo, so sánh 7 ngày và 30 ngày trước, ghi rõ thời điểm đồng bộ,
nguồn dữ liệu và các chỉ số chưa có (lưu NULL/unavailable, không làm giả).
"""

from __future__ import annotations

import contextlib
import html
import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

import openpyxl
from openpyxl.styles import Font, PatternFill

from ai_comment_manager import AICommentManager
from facebook_analytics import FacebookAnalyticsEngine
from meta_connection_manager import VN_TZ
from zero_cost_manager import ZeroCostManager

BASE_DIR = Path(__file__).resolve().parent
REPORTS_DIR = BASE_DIR / "reports"


class AIDailyReport:
    def __init__(self, base_dir: Path = BASE_DIR):
        self.base_dir = Path(base_dir)
        self.reports_dir = self.base_dir / "reports"
        self.reports_dir.mkdir(parents=True, exist_ok=True)
        self.analytics = FacebookAnalyticsEngine(db_path=self.base_dir / "reel_performance.db")
        self.comments = AICommentManager(db_path=self.base_dir / "comments_manager.db")
        self.cost_mgr = ZeroCostManager(ledger_path=self.base_dir / "zero_cost_ledger.json")

    def collect_report_data(self) -> Dict[str, Any]:
        now_dt = datetime.now(VN_TZ)
        today_str = now_dt.strftime("%Y-%m-%d")

        # 1-3. Lịch đăng & xuất bản từ publish_ledger.db / scheduler.sqlite3
        scheduled_count = 0
        published_count = 0
        failed_count = 0
        api_errors: List[str] = []

        sched_db = self.base_dir / "scheduler.sqlite3"
        if sched_db.exists():
            with contextlib.closing(sqlite3.connect(sched_db)) as con:
                con.row_factory = sqlite3.Row
                scheduled_count = con.execute("SELECT COUNT(*) FROM reels WHERE state='scheduled'").fetchone()[0]
                failed_count += con.execute("SELECT COUNT(*) FROM reels WHERE state IN ('blocked','missed','uncertain')").fetchone()[0]
                for r in con.execute("SELECT id, error FROM reels WHERE error IS NOT NULL LIMIT 20"):
                    api_errors.append(f"{r['id']}: {r['error']}")

        ledger_db = self.base_dir / "publish_ledger.db"
        if ledger_db.exists():
            with contextlib.closing(sqlite3.connect(ledger_db)) as con:
                con.row_factory = sqlite3.Row
                published_count = con.execute("SELECT COUNT(*) FROM publish_ledger WHERE state='published'").fetchone()[0]
                for r in con.execute("SELECT job_id, last_error FROM publish_ledger WHERE last_error IS NOT NULL LIMIT 20"):
                    api_errors.append(f"{r['job_id']}: {r['last_error']}")

        # 4-9. Hiệu suất 7 ngày & 30 ngày
        sum_7 = self.analytics.get_summary_by_page(days=7)
        sum_30 = self.analytics.get_summary_by_page(days=30)

        top_reels: List[Dict[str, Any]] = []
        low_reels: List[Dict[str, Any]] = []
        perf_db = self.base_dir / "reel_performance.db"
        if perf_db.exists():
            with contextlib.closing(sqlite3.connect(perf_db)) as con:
                con.row_factory = sqlite3.Row
                top_reels = [
                    dict(r)
                    for r in con.execute(
                        "SELECT reel_id, profile_id, views, reach, engagement_rate, caption FROM reels_metrics ORDER BY engagement_rate DESC NULLS LAST, views DESC NULLS LAST LIMIT 5"
                    ).fetchall()
                ]
                low_reels = [
                    dict(r)
                    for r in con.execute(
                        "SELECT reel_id, profile_id, views, reach, engagement_rate, caption FROM reels_metrics WHERE views IS NOT NULL ORDER BY engagement_rate ASC NULLS LAST, views ASC LIMIT 5"
                    ).fetchall()
                ]

        # 10-11. Bình luận
        comment_sum = self.comments.get_summary()

        # 12. Xu hướng mới
        trend_file = self.base_dir / "trend_memory.json"
        trends = []
        if trend_file.exists():
            try:
                trends = json.loads(trend_file.read_text(encoding="utf-8")).get("trends", [])[:5]
            except Exception:
                pass

        # 13. Chiến lược đã cập nhật
        ver_file = self.base_dir / "strategy_versions.json"
        strategy_ver = "v60.1"
        if ver_file.exists():
            try:
                strategy_ver = json.loads(ver_file.read_text(encoding="utf-8")).get("current_global_version", "v60.1")
            except Exception:
                pass

        return {
            "report_date": today_str,
            "generated_at": now_dt.isoformat(timespec="seconds"),
            "data_source": "SQLite (scheduler.sqlite3, publish_ledger.db, reel_performance.db, comments_manager.db)",
            "last_analytics_sync": sum_30.get("last_sync_at"),
            "unsupported_metrics": sum_30.get("unsupported_metrics", []),
            "delay_notice": "Số liệu Meta Graph API có thể cập nhật trễ 1-24 giờ đối với các Reel mới đăng.",
            "scheduled_count": scheduled_count,
            "published_count": published_count,
            "failed_count": failed_count,
            "summary_7d": sum_7,
            "summary_30d": sum_30,
            "top_reels": top_reels,
            "low_reels": low_reels,
            "comments": comment_sum,
            "trends": trends,
            "strategy_version": strategy_ver,
            "reserve_inventory_target_hours": 48,
            "cloud_quota": self.cost_mgr.summary(),
            "api_errors": api_errors,
            "next_day_plan": "Sản xuất 18 Reels (3 Reels/Fanpage cho khung giờ 06:30, 11:30, 19:30).",
        }

    def export_daily_report(self, prefix: str = "Bao_Cao_Ngay") -> Dict[str, str]:
        data = self.collect_report_data()
        stamp = datetime.now(VN_TZ).strftime("%Y%m%d_%H%M%S")
        html_path = self.reports_dir / f"{prefix}_{stamp}.html"
        json_path = self.reports_dir / f"{prefix}_{stamp}.json"
        xlsx_path = self.reports_dir / f"{prefix}_{stamp}.xlsx"

        self._write_html(data, html_path)
        json_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        self._write_excel(data, xlsx_path)
        return {"html_path": str(html_path), "json_path": str(json_path), "xlsx_path": str(xlsx_path)}

    def _write_html(self, data: Dict[str, Any], out_path: Path) -> None:
        pages_rows = ""
        for pid, stats in data["summary_30d"].get("pages", {}).items():
            pages_rows += (
                f"<tr><td>{html.escape(pid)}</td>"
                f"<td>{stats.get('total_reels')}</td>"
                f"<td>{stats.get('total_views') if stats.get('total_views') is not None else 'N/A'}</td>"
                f"<td>{stats.get('total_reach') if stats.get('total_reach') is not None else 'N/A'}</td>"
                f"<td>{stats.get('total_shares') if stats.get('total_shares') is not None else 'N/A'}</td>"
                f"<td>{stats.get('total_comments') if stats.get('total_comments') is not None else 'N/A'}</td></tr>"
            )
        if not pages_rows:
            pages_rows = "<tr><td colspan='6'>Chưa có dữ liệu đồng bộ từ Meta API.</td></tr>"

        html_doc = f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="utf-8">
<title>Báo cáo hằng ngày Happy Reels AI Autopilot 10.0 — {data['report_date']}</title>
<style>
body {{ font-family: 'Segoe UI', Arial, sans-serif; margin: 28px; color: #1f2937; background: #f8fafc; }}
h1 {{ color: #0f172a; }}
.meta {{ background: #e2e8f0; padding: 12px 16px; border-radius: 8px; margin-bottom: 20px; font-size: 14px; }}
.grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin-bottom: 20px; }}
.card {{ background: #fff; padding: 14px; border-radius: 8px; box-shadow: 0 1px 3px rgba(0,0,0,0.08); }}
table {{ width: 100%; border-collapse: collapse; background: #fff; margin-bottom: 20px; }}
th, td {{ border: 1px solid #cbd5e1; padding: 8px 10px; text-align: left; }}
th {{ background: #0f172a; color: #fff; }}
</style>
</head>
<body>
<h1>BÁO CÁO VẬN HÀNH HAPPY FACEBOOK REELS AI AUTOPILOT 10.0</h1>
<div class="meta">
  <b>Ngày báo cáo:</b> {data['report_date']} |
  <b>Thời điểm xuất:</b> {data['generated_at']} |
  <b>Đồng bộ Meta gần nhất:</b> {data['last_analytics_sync'] or 'Chưa đồng bộ'}<br>
  <b>Nguồn dữ liệu:</b> {html.escape(data['data_source'])}<br>
  <b>Lưu ý:</b> {html.escape(data['delay_notice'])} |
  <b>Metric không hỗ trợ:</b> {', '.join(data['unsupported_metrics']) or 'Không có'}
</div>
<div class="grid">
  <div class="card"><b>Đã lên lịch</b><br><h2>{data['scheduled_count']}</h2></div>
  <div class="card"><b>Xuất bản thành công</b><br><h2>{data['published_count']}</h2></div>
  <div class="card"><b>Lỗi / Cần kiểm tra</b><br><h2>{data['failed_count']}</h2></div>
  <div class="card"><b>Phiên bản chiến lược</b><br><h2>{html.escape(data['strategy_version'])}</h2></div>
</div>
<h2>Kết quả từng Fanpage (30 ngày)</h2>
<table>
  <tr><th>Fanpage</th><th>Số Reel</th><th>Lượt xem</th><th>Tiếp cận</th><th>Chia sẻ</th><th>Bình luận</th></tr>
  {pages_rows}
</table>
<h2>Bình luận & Cộng đồng</h2>
<p>Đã tự động trả lời: <b>{data['comments']['auto_replied']}</b> | Cần quản trị viên duyệt: <b>{data['comments']['needs_review']}</b> | Sẵn sàng trả lời: <b>{data['comments']['ready_to_reply']}</b></p>
<h2>Kế hoạch ngày tiếp theo</h2>
<p>{html.escape(data['next_day_plan'])}</p>
</body>
</html>"""
        out_path.write_text(html_doc, encoding="utf-8")

    def _write_excel(self, data: Dict[str, Any], out_path: Path) -> None:
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Tong_Quan"
        header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
        header_font = Font(color="FFFFFF", bold=True)

        rows = [
            ("Chỉ mục", "Giá trị"),
            ("Ngày báo cáo", data["report_date"]),
            ("Thời điểm xuất", data["generated_at"]),
            ("Đồng bộ Meta gần nhất", data["last_analytics_sync"] or "Chưa đồng bộ"),
            ("Nguồn dữ liệu", data["data_source"]),
            ("Số Reel đã lên lịch", data["scheduled_count"]),
            ("Số Reel xuất bản thành công", data["published_count"]),
            ("Số Reel lỗi / cần duyệt", data["failed_count"]),
            ("Bình luận đã trả lời", data["comments"]["auto_replied"]),
            ("Bình luận cần quản trị duyệt", data["comments"]["needs_review"]),
            ("Phiên bản chiến lược AI", data["strategy_version"]),
            ("Kế hoạch ngày tiếp theo", data["next_day_plan"]),
        ]
        for r_idx, (k, v) in enumerate(rows, start=1):
            ws.cell(row=r_idx, column=1, value=k)
            ws.cell(row=r_idx, column=2, value=v)
            if r_idx == 1:
                ws.cell(row=1, column=1).fill = header_fill
                ws.cell(row=1, column=1).font = header_font
                ws.cell(row=1, column=2).fill = header_fill
                ws.cell(row=1, column=2).font = header_font

        ws_pages = wb.create_sheet("Hieu_Suat_Fanpage")
        headers = ["Fanpage", "Số Reel (30d)", "Lượt xem (30d)", "Tiếp cận (30d)", "Chia sẻ (30d)", "Bình luận (30d)", "Lượt xem (7d)"]
        for c_idx, h in enumerate(headers, start=1):
            cell = ws_pages.cell(row=1, column=c_idx, value=h)
            cell.fill = header_fill
            cell.font = header_font

        p30 = data["summary_30d"].get("pages", {})
        p7 = data["summary_7d"].get("pages", {})
        for r_idx, (pid, st30) in enumerate(p30.items(), start=2):
            st7 = p7.get(pid, {})
            ws_pages.cell(row=r_idx, column=1, value=pid)
            ws_pages.cell(row=r_idx, column=2, value=st30.get("total_reels"))
            ws_pages.cell(row=r_idx, column=3, value=st30.get("total_views"))
            ws_pages.cell(row=r_idx, column=4, value=st30.get("total_reach"))
            ws_pages.cell(row=r_idx, column=5, value=st30.get("total_shares"))
            ws_pages.cell(row=r_idx, column=6, value=st30.get("total_comments"))
            ws_pages.cell(row=r_idx, column=7, value=st7.get("total_views"))

        wb.save(out_path)
