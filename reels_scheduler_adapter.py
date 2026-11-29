# -*- coding: utf-8 -*-
"""
reels_scheduler_adapter.py — Adapter kết nối reels_scheduler.py với các module vận hành thật.

Cung cấp các hàm theo chuẩn của reels_scheduler.py:
- schedule_reel(job) -> {"state": "scheduled", "remote_id": ...}
- reconcile_reel(job) -> {"state": ..., "remote_id": ...}
- collect_insights() -> True
- analyze_trends() -> True
- replenish() -> True
- learn() -> True
- report() -> True
"""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict

import ai_reels_brain as brain
from ai_daily_report import AIDailyReport
from ai_trend_hunter import AITrendHunter
from facebook_analytics import FacebookAnalyticsEngine
from facebook_reels_publisher import FacebookReelsPublisher
from meta_connection_manager import MetaConnectionManager, VN_TZ
from reels_production_adapter import ReelsProductionAdapter
from video_quality_checker import VideoQualityChecker

BASE_DIR = Path(__file__).resolve().parent


def schedule_reel(job: Dict[str, Any]) -> Dict[str, Any]:
    """Đặt lịch xuất bản Reel thật lên Meta Reels API."""
    pub = FacebookReelsPublisher(dry_run=False)
    at_dt = datetime.fromisoformat(job["at"])
    ts = int(at_dt.timestamp())
    res = pub.publish_reel(
        {
            "job_id": job["id"],
            "profile_id": job["page"],
            "page_id": job["page_id"],
            "publish_at": job["at"],
            "video": job["video"],
            "caption": job["caption"],
        },
        check_qc=True,
        scheduled_publish_time=ts,
    )
    if not res.get("ok"):
        raise RuntimeError(res.get("error") or "schedule_reel failed")
    return {"state": "scheduled", "remote_id": res["remote_id"]}


def reconcile_reel(job: Dict[str, Any]) -> Dict[str, Any]:
    """Đối soát trạng thái Reel trên Meta trước khi thử lại."""
    pub = FacebookReelsPublisher(dry_run=False)
    return pub.reconcile_reel(
        {
            "profile_id": job["page"],
            "page_id": job["page_id"],
            "publish_at": job["at"],
            "remote_id": job.get("remote_id"),
        }
    )


def collect_insights() -> bool:
    conn = MetaConnectionManager()
    if not conn.state.get("connected"):
        return False
    eng = FacebookAnalyticsEngine(conn_mgr=conn)
    res = eng.sync_historical(days=30)
    return bool(res.get("ok"))


def analyze_trends() -> bool:
    hunter = AITrendHunter()
    res = hunter.run_daily_research(include_public_trends=True)
    return bool(res.get("trends"))


def replenish() -> bool:
    adapter = ReelsProductionAdapter()
    qc = VideoQualityChecker()
    tomorrow = (datetime.now(VN_TZ) + timedelta(days=1)).strftime("%Y-%m-%d")
    res = adapter.produce_daily_batches(target_date=tomorrow, render_videos=True)
    if not res.get("ok"):
        return False
    for item in res.get("items", []):
        qc_res = qc.check_manifest_item(item, check_black_frames=True)
        item["quality_passed"] = qc_res["passed"]
        item["qc_status"] = "passed" if qc_res["passed"] else "failed"
    return True


def learn() -> bool:
    engine = brain.V60AdaptiveEngine(BASE_DIR)
    res = engine.learn_from_performance()
    return bool(res.get("ok"))


def report() -> bool:
    rep = AIDailyReport()
    out = rep.export_daily_report()
    return bool(out.get("html_path") and out.get("xlsx_path"))
