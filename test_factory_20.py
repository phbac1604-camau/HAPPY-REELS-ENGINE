# -*- coding: utf-8 -*-
"""
test_factory_20.py — Kiểm thử toàn diện 15 kịch bản + Đo tốc độ Render thực tế (540 Reels/tháng)
cho HAPPY SOCIAL AI FACTORY 20.0 – CLOUD AUTOPILOT.
"""

from __future__ import annotations

import json
import re
import shutil
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock

import ai_reels_brain as brain
from ai_agent_orchestrator import MultiAgentOrchestrator
from ai_content_strategy import AIContentStrategy
from ai_daily_report import AIDailyReport
from ai_self_healing import AISelfHealingEngine
from cloud_video_renderer import CloudVideoRenderer
from content_factory_20 import ContentFactory20
from facebook_analytics import FacebookAnalyticsEngine
from facebook_reels_publisher import FacebookReelsPublisher
from meta_connection_manager import MetaConnectionManager, VN_TZ
from reels_scheduler import Scheduler, stamp as sched_stamp
from video_quality_checker import VideoQualityChecker
from workflow_engine import WorkflowEngine
from zero_cost_manager import ZeroCostManager

BASE_DIR = Path(__file__).resolve().parent


def _mock_resp(status_code: int, payload: dict) -> MagicMock:
    m = MagicMock()
    m.status_code = status_code
    m.json.return_value = payload
    m.text = json.dumps(payload, ensure_ascii=False)
    return m


class TestHappySocialAIFactory20(unittest.TestCase):
    """Kiểm thử lần lượt đủ 15 mục theo Mục 22 của Master Prompt."""

    def test_01_responsive_web_dashboard_18_menus_and_zero_secrets(self):
        html = (BASE_DIR / "web_dashboard" / "index.html").read_text(encoding="utf-8")
        css = (BASE_DIR / "web_dashboard" / "styles.css").read_text(encoding="utf-8")
        js = (BASE_DIR / "web_dashboard" / "app.js").read_text(encoding="utf-8")

        self.assertIn('name="viewport"', html)
        self.assertIn('data-theme="dark"', html)
        self.assertIn('[data-theme="light"]', css)
        self.assertIn("@media (max-width: 900px)", css)

        for idx in range(1, 19):
            self.assertIn(f"{idx}. ", js, f"Thiếu mục menu #{idx} trên Web Dashboard")

        # Đảm bảo không nhúng khóa thật vào trang công khai
        for content in (html, css, js):
            self.assertIsNone(re.search(r"sk-[A-Za-z0-9]{20,}", content))
            self.assertIsNone(re.search(r"AIza[0-9A-Za-z\-_]{30,}", content))
            self.assertIsNone(re.search(r"ghp_[A-Za-z0-9]{20,}", content))
            self.assertIsNone(re.search(r"EAA[A-Za-z0-9]{20,}", content))

    def test_02_workflow_builder_nodes_branching_and_arbitrary_code_block(self):
        with tempfile.TemporaryDirectory() as td:
            eng = WorkflowEngine(workflows_dir=Path(td))
            files = eng.generate_6_fanpage_workflows(BASE_DIR / "fanpage_profiles.json")
            self.assertEqual(len(files), 6)

            # Chặn thực thi mã tùy ý
            bad_wf = {
                "workflow_id": "malicious",
                "nodes": [{"id": "n1", "type": "AIPrompt", "config": {"eval": "__import__('os').system('calc')"}}],
                "edges": [],
            }
            chk = eng.validate_workflow(bad_wf)
            self.assertFalse(chk["valid"])

            # Kiểm tra rẽ nhánh Condition + tạm dừng HumanApproval
            wf = eng.load_workflow(files[0])
            paused = eng.execute(wf, initial_context={"qc_passed": True, "human_approved": False})
            self.assertEqual(paused["status"], "paused_for_approval")
            self.assertEqual(paused["paused_at"], "n_approval")

            done = eng.execute(wf, initial_context={"qc_passed": True, "human_approved": True})
            self.assertEqual(done["status"], "completed")

    def test_03_six_fanpages_v70_configuration_and_12_agents(self):
        v70 = brain.V70AdaptiveBrain(BASE_DIR)
        doc = v70.ensure_v70_profiles()
        fanpages = doc["fanpages"]
        self.assertEqual(len(fanpages), 6)
        for pid, prof in fanpages.items():
            for req_field in brain.V70AdaptiveBrain.REQUIRED_V70_FIELDS:
                self.assertIn(req_field, prof, f"Thiếu trường V70 {req_field} ở {pid}")

        orch = MultiAgentOrchestrator()
        self.assertEqual(len(orch.snapshot_status()), 12)

    def test_04_meta_authentication_verification(self):
        mgr = MetaConnectionManager()
        url, st = mgr.build_oauth_url("999888777")
        self.assertIn("dialog/oauth", url)
        self.assertIn("pages_manage_posts", url)
        self.assertTrue(len(st) >= 16)

    def test_05_insights_sync_and_null_handling(self):
        with tempfile.TemporaryDirectory() as td:
            eng = FacebookAnalyticsEngine(db_path=Path(td) / "perf.db")
            eng.ingest_local_record(
                {
                    "reel_id": "v20_r1",
                    "profile_id": "songthuannhip68",
                    "page_id": "2004",
                    "published_at": datetime.now(VN_TZ).isoformat(timespec="seconds"),
                    "views": 2500,
                    "reach": None,
                    "shares": 15,
                }
            )
            summary = eng.get_summary_by_page(days=30)
            self.assertIn("songthuannhip68", summary["pages"])

    def test_06_ai_script_factory_18_reels_plan(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            strat = AIContentStrategy(
                profiles_file=BASE_DIR / "fanpage_profiles.json",
                trend_file=d / "trends.json",
                rules_file=BASE_DIR / "ai_learning_rules.json",
                history_db=d / "hist.db",
            )
            cost = ZeroCostManager(ledger_path=d / "cost.json")
            factory = ContentFactory20(strategy=strat, cost_mgr=cost, out_root=d / "out")
            plan = factory.build_daily_18_plan(target_date="2026-12-05")
            self.assertEqual(plan["total_reels"], 18)
            required_14 = {
                "content_id", "fanpage_id", "topic", "hook", "on_screen_text",
                "caption", "hashtags", "discussion_question", "background_video",
                "audio_track", "time_slot", "strategy_version", "asset_license_source", "qc_result",
            }
            for item in plan["items"]:
                self.assertTrue(required_14.issubset(item.keys()))

    def test_07_cloud_headless_video_render_16s_and_540_benchmark(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            renderer = CloudVideoRenderer(mode="CLOUD", out_root=d)
            out_mp4 = d / "sample_16s.mp4"
            res = renderer.render_reel(
                {
                    "content_id": "bench_01",
                    "fanpage_id": "dieumayman68",
                    "fanpage_name": "Điều May Mắn",
                    "hook": "Ba điều mang lại bình an mỗi sáng",
                    "on_screen_text": "1. Mỉm cười khi thức dậy\n2. Biết ơn gia đình\n3. Làm một việc tử tế",
                    "discussion_question": "Hôm nay bạn biết ơn điều gì nhất?",
                    "palette": "vang_le_hoi",
                    "caption": "Năng lượng tích cực #DieuMayMan",
                },
                out_mp4,
                duration_sec=16.0,
                watermark_text="Happy Reels AI 20.0",
            )
            self.assertTrue(res["ok"], f"Cloud render failed: {res}")
            self.assertTrue(out_mp4.exists())

            cost = ZeroCostManager(ledger_path=d / "cost.json")
            cap = cost.estimate_monthly_capacity(res["render_seconds"], target_reels_per_month=540)
            print(f"\n[BENCHMARK] 16s 1080x1920 Reel rendered in {res['render_seconds']}s -> 540 Reels/mo est: {cap['estimated_total_github_minutes']} GH min (feasible={cap['feasible_within_free_tier']})")
            self.assertTrue(cap["feasible_within_free_tier"])

    def test_08_cross_page_content_deduplication(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            strat = AIContentStrategy(
                profiles_file=BASE_DIR / "fanpage_profiles.json",
                trend_file=d / "trends.json",
                rules_file=BASE_DIR / "ai_learning_rules.json",
                history_db=d / "hist.db",
            )
            plan = strat.generate_daily_plan(target_date="2026-12-06")
            titles = [it["title_idea"] for it in plan["items"]]
            self.assertEqual(len(titles), len(set(titles)))

    def test_09_video_quality_control_9x16_and_audio(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            renderer = CloudVideoRenderer(mode="CLOUD", out_root=d)
            mp4 = d / "qc_test.mp4"
            renderer.render_reel(
                {
                    "fanpage_id": "thiennhien68",
                    "fanpage_name": "Thiên Nhiên",
                    "hook": "Tiếng rừng mưa tĩnh lặng",
                    "on_screen_text": "Thở chậm và lắng nghe thiên nhiên",
                    "palette": "xanh_la_cay",
                    "caption": "Bình yên #ThienNhien",
                },
                mp4,
                duration_sec=6.0,
            )
            qc = VideoQualityChecker(profiles_file=BASE_DIR / "fanpage_profiles.json", published_hashes_file=d / "h.json")
            chk = qc.check_manifest_item(
                {"profile_id": "thiennhien68", "video": str(mp4), "caption": "Bình yên #ThienNhien", "content": "Thiên nhiên"},
                check_black_frames=False,
            )
            self.assertTrue(chk["passed"], f"QC errors: {chk['errors']}")
            self.assertEqual((chk["width"], chk["height"]), (1080, 1920))
            self.assertTrue(chk["has_audio"])

    def test_10_scheduler_10_github_workflows_present(self):
        expected_ymls = [
            "daily_analytics.yml",
            "trend_research.yml",
            "content_factory.yml",
            "video_production.yml",
            "inventory_check.yml",
            "reels_publish.yml",
            "community_manager.yml",
            "daily_learning.yml",
            "daily_report.yml",
            "system_health.yml",
        ]
        for yml in expected_ymls:
            p = BASE_DIR / ".github" / "workflows" / yml
            self.assertTrue(p.exists(), f"Thiếu workflow: {yml}")
            self.assertIn("workflow_dispatch", p.read_text(encoding="utf-8"))

    def test_11_default_dry_run_safety(self):
        with tempfile.TemporaryDirectory() as td:
            pub = FacebookReelsPublisher(ledger_db=Path(td) / "l.db")
            self.assertTrue(pub.dry_run)

    def test_12_daily_report_html_json_and_excel(self):
        with tempfile.TemporaryDirectory() as td:
            rep = AIDailyReport(base_dir=Path(td))
            out = rep.export_daily_report()
            self.assertTrue(Path(out["html_path"]).exists())
            self.assertTrue(Path(out["json_path"]).exists())
            self.assertTrue(Path(out["xlsx_path"]).exists())

    def test_13_self_healing_error_recovery(self):
        with tempfile.TemporaryDirectory() as td:
            healer = AISelfHealingEngine(proposals_path=Path(td) / "props.json", sandbox_mode=True)
            d1 = healer.diagnose_log("OAuthException: Error validating access token: Session has expired")
            self.assertEqual(d1["error_type"], "token_expired")
            self.assertTrue(d1["requires_human"])

            d2 = healer.diagnose_log("HTTP 429 Too Many Requests: quota exceeded")
            self.assertEqual(d2["error_type"], "quota_exhausted")
            rec = healer.execute_sandbox_recovery(d2)
            self.assertTrue(rec["recovered"])

    def test_14_zero_cost_manager_thresholds_and_fallback(self):
        with tempfile.TemporaryDirectory() as td:
            cost = ZeroCostManager(ledger_path=Path(td) / "ledger.json")
            self.assertEqual(cost.recommend_render_mode(5.0)["mode"], "CLOUD")
            cost.record_usage("video_render_minutes", 1000.0, note="Reach warning zone")
            self.assertEqual(cost.recommend_render_mode(5.0)["mode"], "HYBRID")
            cost.record_usage("video_render_minutes", 110.0, note="Reach stop zone")
            self.assertEqual(cost.recommend_render_mode(10.0)["mode"], "LOCAL")

    def test_15_approved_test_publish_flow_with_mock_meta_api(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            prof_file = d / "fanpage_profiles.json"
            shutil.copy2(BASE_DIR / "fanpage_profiles.json", prof_file)
            state_file = d / "state.json"

            sess = MagicMock()
            # 1) start upload -> 2) binary upload -> 3) finish publish -> 4) reconcile verify
            sess.request.side_effect = [
                _mock_resp(200, {"video_id": "vid_999", "upload_url": "https://rupload.facebook.com/video-upload/vid_999"}),
                _mock_resp(200, {"success": True}),
                _mock_resp(200, {"success": True}),
                _mock_resp(200, {"id": "vid_999", "status": {"video_status": "ready"}, "permalink_url": "https://www.facebook.com/reel/vid_999"}),
            ]
            conn = MetaConnectionManager(profiles_path=prof_file, state_path=state_file, session=sess)
            conn.get_page_token = MagicMock(return_value="mock_page_token_for_test")

            vid = d / "approved_test.mp4"
            vid.write_bytes(b"0" * 8192)
            qc = VideoQualityChecker(profiles_file=prof_file, published_hashes_file=d / "hashes.json")
            pub = FacebookReelsPublisher(conn_mgr=conn, qc=qc, ledger_db=d / "ledger.db", session=sess, dry_run=False)

            res = pub.publish_reel(
                {
                    "job_id": "approved_job_01",
                    "profile_id": "dieumayman68",
                    "page_id": "1001",
                    "publish_at": "2026-12-05T06:30:00+07:00",
                    "video": str(vid),
                    "caption": "Bài đăng thử có phê duyệt #DieuMayMan",
                },
                check_qc=False,
            )
            self.assertTrue(res["ok"])
            self.assertEqual(res["state"], "published")
            self.assertEqual(res["permalink_url"], "https://www.facebook.com/reel/vid_999")


if __name__ == "__main__":
    unittest.main(verbosity=2)
