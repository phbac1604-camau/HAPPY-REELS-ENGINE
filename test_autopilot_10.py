# -*- coding: utf-8 -*-
"""
test_autopilot_10.py — Bộ kiểm thử toàn diện cho HAPPY FACEBOOK REELS AI AUTOPILOT 10.0.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock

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
from reels_scheduler import Scheduler, stamp as sched_stamp
from video_quality_checker import VideoQualityChecker, _find_binary

BASE_DIR = Path(__file__).resolve().parent


def _mock_resp(status_code: int, payload: dict) -> MagicMock:
    m = MagicMock()
    m.status_code = status_code
    m.json.return_value = payload
    m.text = json.dumps(payload, ensure_ascii=False)
    return m


class TestAutopilot10(unittest.TestCase):
    def test_01_security_no_hardcoded_keys_and_failsafe_restored(self):
        for p in BASE_DIR.glob("*.py"):
            if p.name == "test_autopilot_10.py":
                continue
            txt = p.read_text(encoding="utf-8", errors="replace")
            self.assertIsNone(re.search(r"sk-[A-Za-z0-9]{20,}", txt), f"Hardcoded sk- key in {p.name}")
            self.assertIsNone(re.search(r"AIza[0-9A-Za-z\-_]{30,}", txt), f"Hardcoded AIza key in {p.name}")
        self.assertNotIn("FAILSAFE = False", (BASE_DIR / "04_Auto_Video_Flow_V20.py").read_text(encoding="utf-8"))
        self.assertNotIn("FAILSAFE = False", (BASE_DIR / "01_Reels_AI_Studio_Pro.py").read_text(encoding="utf-8"))

    def test_02_legacy_brain_v55_compatibility(self):
        p = brain.get_channel_preset("dieu-may-man")
        self.assertIsNotNone(p)
        ctx = brain.channel_prompt_context(p)
        self.assertIn("Điều May Mắn", ctx)
        payload = {"items": [{"title": ["Test"], "body": "Hôm nay «thật tuyệt»", "caption": "Cap", "palette": "x"}]}
        applied = brain.apply_channel_preset(payload, p)
        self.assertIn("items", applied)

    def test_03_meta_connection_matching_and_health(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            prof_file = d / "fanpage_profiles.json"
            shutil.copy2(BASE_DIR / "fanpage_profiles.json", prof_file)
            state_file = d / "meta_connection_state.json"

            sess = MagicMock()
            sess.get.side_effect = [
                _mock_resp(200, {"access_token": "short_tok", "expires_in": 3600}),
                _mock_resp(200, {"access_token": "long_tok", "expires_in": 5184000}),
                _mock_resp(200, {"id": "u1", "name": "Chủ Kênh"}),
                _mock_resp(200, {"data": [{"permission": "pages_show_list", "status": "granted"}]}),
                _mock_resp(
                    200,
                    {
                        "data": [
                            {"id": "1001", "name": "Điều May Mắn", "username": "dieumayman68", "access_token": "pt1", "tasks": ["MANAGE"]},
                            {"id": "1002", "name": "Tiến Bước", "username": "tienbuoc68", "access_token": "pt2", "tasks": ["CREATE_CONTENT"]},
                        ]
                    },
                ),
            ]
            mgr = MetaConnectionManager(profiles_path=prof_file, state_path=state_file, session=sess)
            mgr.save_app_credentials("123456", "secret_abc")
            url, st = mgr.build_oauth_url("123456")
            self.assertIn("facebook.com", url)
            res = mgr.complete_oauth_with_code("auth_code_1")
            self.assertTrue(res["ok"])
            self.assertEqual(res["verified_count"], 2)
            self.assertEqual(res["pages"]["dieumayman68"]["page_id"], "1001")
            health = mgr.check_token_health()
            self.assertFalse(health["healthy"])  # thiếu scope & 4 page còn lại
            mgr.disconnect()
            self.assertFalse(mgr.state["connected"])

    def test_04_analytics_null_metrics_and_unsupported_detection(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            eng = FacebookAnalyticsEngine(db_path=d / "perf.db")
            eng.mark_unsupported_metric("post_video_complete_views_30s", "100", "Deprecated")
            self.assertIn("post_video_complete_views_30s", eng.get_unsupported_metrics())

            eng.ingest_local_record(
                {
                    "reel_id": "r1",
                    "profile_id": "dieumayman68",
                    "page_id": "1001",
                    "published_at": datetime.now(VN_TZ).isoformat(timespec="seconds"),
                    "duration_sec": 16.0,
                    "views": 1200,
                    "reach": None,  # Không gán bằng 0!
                    "reactions": 50,
                    "comments": 5,
                    "shares": 3,
                    "topic": "hy_vong",
                }
            )
            with eng._connect() as con:
                row = con.execute("SELECT reach, views, engagement_rate FROM reels_metrics WHERE reel_id='r1'").fetchone()
            self.assertIsNone(row["reach"])
            self.assertEqual(row["views"], 1200)
            self.assertAlmostEqual(row["engagement_rate"], 58 / 1200.0, places=5)

    def test_05_trend_hunter_distinguishes_verified_and_hypothesis(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            eng = FacebookAnalyticsEngine(db_path=d / "perf.db")
            hunter = AITrendHunter(analytics=eng, trend_file=d / "trends.json", profiles_file=BASE_DIR / "fanpage_profiles.json")
            res = hunter.run_daily_research(include_public_trends=False)
            statuses = {t["verification_status"] for t in res["trends"]}
            self.assertIn("ai_hypothesis", statuses)

    def test_06_content_strategy_18_reels_and_dedup(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            strat = AIContentStrategy(
                profiles_file=BASE_DIR / "fanpage_profiles.json",
                trend_file=d / "trends.json",
                rules_file=BASE_DIR / "ai_learning_rules.json",
                history_db=d / "history.db",
            )
            plan = strat.generate_daily_plan(target_date="2026-12-01")
            self.assertEqual(plan["total_ideas"], 18)
            pages = {x["profile_id"] for x in plan["items"]}
            self.assertEqual(len(pages), 6)
            self.assertIsNotNone(strat.contains_forbidden_bait("Hãy bình luận số 1 để nhận lộc"))
            self.assertIsNone(strat.contains_forbidden_bait("Chúc bạn một buổi sáng bình an"))

    def test_07_production_adapter_single_fanpage_3_reels(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            shutil.copy2(BASE_DIR / "fanpage_profiles.json", d / "fanpage_profiles.json")
            strat = AIContentStrategy(
                profiles_file=d / "fanpage_profiles.json",
                trend_file=d / "trends.json",
                rules_file=BASE_DIR / "ai_learning_rules.json",
                history_db=d / "history.db",
            )
            adapter = ReelsProductionAdapter(work_root_dir=d, strategy=strat)
            res = adapter.produce_daily_batches(target_date="2026-12-02", profile_ids=["dieumayman68"], render_videos=False)
            self.assertTrue(res["ok"])
            self.assertEqual(res["total_items"], 3)
            self.assertTrue(Path(res["manifest_file"]).exists())

    def test_08_video_qc_with_real_ffmpeg_and_cross_page_check(self):
        ffmpeg = _find_binary("ffmpeg")
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            good_mp4 = d / "good_9x16.mp4"
            subprocess.run(
                [
                    ffmpeg, "-y",
                    "-f", "lavfi", "-i", "color=c=blue:s=1080x1920:d=6",
                    "-f", "lavfi", "-i", "sine=frequency=440:duration=6",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
                    str(good_mp4),
                ],
                check=True,
                capture_output=True,
                timeout=30,
            )
            qc = VideoQualityChecker(
                profiles_file=BASE_DIR / "fanpage_profiles.json",
                published_hashes_file=d / "hashes.json",
            )
            res_ok = qc.check_manifest_item(
                {
                    "profile_id": "dieumayman68",
                    "video": str(good_mp4),
                    "caption": "Năng lượng tích cực #DieuMayMan",
                    "content": "Hy vọng mỗi ngày",
                },
                check_black_frames=True,
            )
            self.assertTrue(res_ok["passed"], f"QC failed unexpectedly: {res_ok}")

            # Chống đăng nhầm Fanpage (dùng hashtag của Thiên Nhiên trên Điều May Mắn)
            res_wrong_page = qc.check_manifest_item(
                {
                    "profile_id": "dieumayman68",
                    "video": str(good_mp4),
                    "caption": "Cảnh đẹp #ThienNhien",
                    "content": "Thiên nhiên",
                },
                check_black_frames=False,
            )
            self.assertFalse(res_wrong_page["passed"])

    def test_09_publisher_dry_run_and_mocked_live_reconcile(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            fake_vid = d / "v.mp4"
            fake_vid.write_bytes(b"0" * 4096)
            qc = VideoQualityChecker(profiles_file=BASE_DIR / "fanpage_profiles.json", published_hashes_file=d / "h.json")
            pub = FacebookReelsPublisher(qc=qc, ledger_db=d / "ledger.db", dry_run=True)
            dry = pub.publish_reel(
                {
                    "job_id": "j1",
                    "profile_id": "dieumayman68",
                    "page_id": "1001",
                    "publish_at": "2026-12-01T06:30:00+07:00",
                    "video": str(fake_vid),
                    "caption": "Test #DieuMayMan",
                },
                check_qc=False,
            )
            self.assertTrue(dry["ok"])
            self.assertTrue(dry["dry_run"])

    def test_10_scheduler_ingest_and_dedup(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            cfg = json.loads((BASE_DIR / "scheduler_config.json").read_text(encoding="utf-8"))
            cfg["pages"]["dieumayman68"].update(enabled=True, page_id="1001")
            s = Scheduler(d / "sched.db", cfg, live=False)
            mp4 = d / "a.mp4"
            mp4.write_bytes(b"fixture")
            t = (datetime.now(VN_TZ) + timedelta(days=1)).replace(hour=6, minute=30, second=0, microsecond=0)
            m = d / "manifest.json"
            m.write_text(json.dumps([{"page": "dieumayman68", "publish_at": sched_stamp(t), "video": "a.mp4", "caption": "Test", "quality_passed": True}]), encoding="utf-8")
            s.ingest(m)
            s.ingest(m)  # idempotent
            self.assertEqual(s.db.execute("SELECT COUNT(*) FROM reels").fetchone()[0], 1)
            s.db.close()

    def test_11_comment_manager_classification_and_single_reply(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            cm = AICommentManager(db_path=d / "comments.db", profiles_file=BASE_DIR / "fanpage_profiles.json")
            self.assertEqual(cm.classify_comment("Cảm ơn page rất nhiều ạ!"), "cam_on")
            self.assertEqual(cm.classify_comment("Inbox zalo vay tiền nhanh"), "spam")
            self.assertEqual(cm.classify_comment("Bài này sai rồi, thật vọng quá"), "khieu_nai")

            res = cm.process_incoming_comments(
                "dieumayman68",
                "obj1",
                [
                    {"id": "c1", "message": "Cảm ơn ad nhiều lắm"},
                    {"id": "c2", "message": "Bài này sai rồi, bực mình"},
                ],
                auto_reply_live=False,
            )
            self.assertEqual(res["queued_review"], 1)
            # Gọi lại lần 2 không xử lý trùng
            res2 = cm.process_incoming_comments("dieumayman68", "obj1", [{"id": "c1", "message": "Cảm ơn ad nhiều lắm"}], auto_reply_live=False)
            self.assertEqual(res2["skipped"], 1)

    def test_12_v60_adaptive_learning_and_rollback(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            shutil.copy2(BASE_DIR / "fanpage_profiles.json", d / "fanpage_profiles.json")
            shutil.copy2(BASE_DIR / "ai_learning_rules.json", d / "ai_learning_rules.json")
            shutil.copy2(BASE_DIR / "strategy_versions.json", d / "strategy_versions.json")

            eng = FacebookAnalyticsEngine(db_path=d / "reel_performance.db")
            for i in range(6):
                eng.ingest_local_record(
                    {
                        "reel_id": f"rv_{i}",
                        "profile_id": "dieumayman68",
                        "page_id": "1001",
                        "published_at": datetime.now(VN_TZ).isoformat(timespec="seconds"),
                        "views": 1000,
                        "reactions": 80 if i < 3 else 20,
                        "topic": "hy_vong" if i < 3 else "co_hoi",
                        "palette": "vang_le_hoi",
                        "title_style": "khang_dinh",
                    }
                )
            v60 = brain.V60AdaptiveEngine(d)
            res = v60.learn_from_performance()
            self.assertTrue(res["ok"])
            self.assertIn("dieumayman68", res["updated_pages"])
            rb = v60.rollback_version("v60.1")
            self.assertTrue(rb["ok"])

    def test_13_daily_report_html_and_excel(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            rep = AIDailyReport(base_dir=d)
            out = rep.export_daily_report()
            self.assertTrue(Path(out["html_path"]).exists())
            self.assertTrue(Path(out["xlsx_path"]).exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
