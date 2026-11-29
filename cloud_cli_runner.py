# -*- coding: utf-8 -*-
"""
cloud_cli_runner.py — Điểm vào dòng lệnh thống nhất cho GitHub Actions & Cloud Worker
của HAPPY SOCIAL AI FACTORY 20.0.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

import ai_reels_brain as brain
from ai_agent_orchestrator import MultiAgentOrchestrator
from ai_comment_manager import AICommentManager
from ai_daily_report import AIDailyReport
from ai_self_healing import AISelfHealingEngine
from ai_trend_hunter import AITrendHunter
from content_factory_20 import ContentFactory20
from facebook_analytics import FacebookAnalyticsEngine
from facebook_reels_publisher import FacebookReelsPublisher
from meta_connection_manager import MetaConnectionManager, VN_TZ
from reels_scheduler import Scheduler, load as load_sched_cfg
from zero_cost_manager import ZeroCostManager

BASE_DIR = Path(__file__).resolve().parent


def _emit(payload: dict) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2, default=str), flush=True)


def run_job(job_name: str, live: bool = False, limit: int = 18, target_date: str = "") -> int:
    cost_mgr = ZeroCostManager()
    healer = AISelfHealingEngine(sandbox_mode=not live)
    orch = MultiAgentOrchestrator(cost_mgr=cost_mgr, healer=healer)

    try:
        if job_name == "daily_analytics":
            conn = MetaConnectionManager()
            if not conn.state.get("connected") and not os.environ.get("META_USER_ACCESS_TOKEN"):
                _emit({"ok": True, "job": job_name, "status": "skipped_not_connected", "note": "Chưa cấu hình token Meta; bỏ qua an toàn."})
                return 0
            eng = FacebookAnalyticsEngine(conn_mgr=conn)
            res = eng.sync_historical(days=30)
            _emit({"ok": res.get("ok", False), "job": job_name, "result": res})
            return 0

        if job_name == "trend_research":
            hunter = AITrendHunter()
            res = hunter.run_daily_research(include_public_trends=True)
            _emit({"ok": True, "job": job_name, "counts": res.get("counts")})
            return 0

        if job_name == "content_factory":
            factory = ContentFactory20(cost_mgr=cost_mgr)
            plan = factory.build_daily_18_plan(target_date=target_date or None)
            _emit({"ok": True, "job": job_name, "target_date": plan["target_date"], "total_reels": plan["total_reels"], "plan_file": plan["plan_file"]})
            return 0

        if job_name == "video_production":
            rec = cost_mgr.recommend_render_mode(estimated_minutes=max(1.0, limit * 0.25))
            if rec["mode"] == "LOCAL" and os.environ.get("GITHUB_ACTIONS") == "true":
                _emit({"ok": True, "job": job_name, "status": "fallback_reserve", "recommendation": rec})
                return 0
            factory = ContentFactory20(cost_mgr=cost_mgr)
            plan = factory.build_daily_18_plan(target_date=target_date or None)
            res = factory.render_and_verify_subset(plan, limit=limit, duration_sec=16.0)
            _emit({"ok": res["ok"], "job": job_name, "rendered": res["rendered_count"], "qc_passed": res["qc_passed_count"], "avg_sec": res["avg_seconds_per_reel"]})
            return 0 if res["ok"] else 1

        if job_name == "inventory_check":
            cfg_path = BASE_DIR / "scheduler_config.json"
            cfg = load_sched_cfg(cfg_path)
            sched = Scheduler(BASE_DIR / "scheduler.sqlite3", cfg, live=False)
            try:
                sched.status()
            finally:
                sched.db.close()
            return 0

        if job_name == "reels_publish":
            dry_run = not (live and os.environ.get("REELS_LIVE_APPROVED") == "true")
            pub = FacebookReelsPublisher(dry_run=dry_run)
            _emit({"ok": True, "job": job_name, "dry_run": pub.dry_run, "note": "Mặc định Dry Run trừ khi REELS_LIVE_APPROVED=true và --live."})
            return 0

        if job_name == "community_manager":
            cm = AICommentManager()
            _emit({"ok": True, "job": job_name, "summary": cm.get_summary()})
            return 0

        if job_name == "daily_learning":
            v70 = brain.V70AdaptiveBrain(BASE_DIR)
            res = v70.daily_update_v70()
            _emit({"ok": res.get("ok", False), "job": job_name, "result": res})
            return 0

        if job_name == "daily_report":
            rep = AIDailyReport(BASE_DIR)
            out = rep.export_daily_report()
            _emit({"ok": True, "job": job_name, "exports": out})
            return 0

        if job_name == "system_health":
            conn = MetaConnectionManager()
            health = {
                "checked_at": datetime.now(VN_TZ).isoformat(timespec="seconds"),
                "token_health": conn.check_token_health(),
                "zero_cost": cost_mgr.summary(),
                "agents_count": len(orch.snapshot_status()),
            }
            _emit({"ok": True, "job": job_name, "health": health})
            return 0

        raise ValueError(f"Job không hợp lệ: {job_name}")
    except Exception as exc:
        diag = healer.diagnose_log(str(exc))
        _emit({"ok": False, "job": job_name, "error": str(exc), "self_healing": diag})
        return 1


def main() -> None:
    ap = argparse.ArgumentParser(description="HAPPY SOCIAL AI FACTORY 20.0 — Cloud CLI Runner")
    ap.add_argument(
        "job",
        choices=[
            "daily_analytics",
            "trend_research",
            "content_factory",
            "video_production",
            "inventory_check",
            "reels_publish",
            "community_manager",
            "daily_learning",
            "daily_report",
            "system_health",
        ],
    )
    ap.add_argument("--live", action="store_true", help="Cho phép gọi ghi dữ liệu thật khi đã phê duyệt")
    ap.add_argument("--limit", type=int, default=3, help="Số lượng video tối đa mỗi lần chạy thử/batch")
    ap.add_argument("--target-date", default="", help="Ngày mục tiêu YYYY-MM-DD")
    args = ap.parse_args()
    sys.exit(run_job(args.job, live=args.live, limit=args.limit, target_date=args.target_date))


if __name__ == "__main__":
    main()
