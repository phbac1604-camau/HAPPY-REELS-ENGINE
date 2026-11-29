# -*- coding: utf-8 -*-
"""
ai_agent_orchestrator.py — Điều phối 12 AI Agent chuyên biệt cho HAPPY SOCIAL AI FACTORY 20.0.

Danh sách 12 Agent:
1. CEOAgent            — Điều phối mục tiêu 18 Reels/ngày & phân bổ hạn mức
2. ResearchAgent       — Săn xu hướng đa nguồn hợp pháp
3. AnalyticsAgent      — Đồng bộ & chuẩn hóa dữ liệu Meta Insights
4. StrategyAgent       — Hoạch định ma trận 70-20-10 cho 6 Fanpage
5. CopywriterAgent     — Biên tập Hook, Nội dung, Caption, Hashtag & Câu hỏi thảo luận
6. DesignerAgent       — Chọn bảng màu V50/V70 & dựng bố cục overlay 1080x1920
7. VideoProducerAgent  — Điều hành Cloud/Local/Hybrid Video Renderer (loop 16s)
8. QualityControlAgent — Kiểm định kỹ thuật FFprobe/FFmpeg & chống đăng nhầm kênh
9. PublisherAgent      — Đặt lịch / xuất bản Meta Reels API & đối soát ID
10. CommunityAgent     — Phân loại & phản hồi bình luận an toàn
11. LearningAgent      — Cập nhật Adaptive Brain V70 từ dữ liệu thật
12. TechnicianAgent    — Giám sát sức khỏe hệ thống, Zero-Cost & AI Self-Healing

Mỗi Agent có: role, allowed_inputs, expected_outputs, permissions, state,
execution_log, timeout_sec, max_retries, success_condition, stop_condition,
và dùng chung model qua ZeroCostManager để tối ưu hạn mức miễn phí.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from ai_self_healing import AISelfHealingEngine
from meta_connection_manager import VN_TZ
from zero_cost_manager import ZeroCostManager

BASE_DIR = Path(__file__).resolve().parent


@dataclass
class AgentSpec:
    agent_id: str
    name: str
    role: str
    allowed_inputs: List[str]
    expected_outputs: List[str]
    permissions: List[str]
    timeout_sec: float = 120.0
    max_retries: int = 2
    success_condition: str = "output.get('ok') is True"
    stop_condition: str = "quota_stopped or fatal_auth_error or retries_exceeded"
    shared_model_tier: str = "gemini-2.5-flash-shared"
    state: str = "idle"
    execution_log: List[Dict[str, Any]] = field(default_factory=list)


def build_default_12_agents() -> Dict[str, AgentSpec]:
    specs = [
        AgentSpec(
            "ceo", "CEO Agent",
            "Điều phối tổng thể mục tiêu 18 Reels/ngày (540 Reels/30 ngày), kiểm tra tồn kho 48h và ngân sách Zero-Cost.",
            ["system_status", "inventory_summary", "quota_summary"],
            ["daily_directive", "selected_render_mode"],
            ["read:all_summaries", "dispatch:agents"],
            timeout_sec=30.0, max_retries=1,
        ),
        AgentSpec(
            "research", "Research Agent",
            "Nghiên cứu xu hướng từ dữ liệu nội bộ 6 Fanpage, lịch sự kiện Việt Nam và Google Trends RSS công khai.",
            ["fanpage_profiles", "analytics_summary"],
            ["trends", "counts"],
            ["read:analytics", "net:public_rss", "write:trend_memory"],
            timeout_sec=45.0, max_retries=2,
        ),
        AgentSpec(
            "analytics", "Analytics Agent",
            "Thu thập Insights 7/30/90 ngày từ Meta API, chuẩn hóa theo độ tuổi bài đăng và ghi NULL cho metric thiếu.",
            ["page_ids", "days_window"],
            ["pages_synced", "reels_upserted"],
            ["read:meta_insights", "write:reel_performance_db"],
            timeout_sec=90.0, max_retries=2,
        ),
        AgentSpec(
            "strategy", "Strategy Agent",
            "Lập kế hoạch 18 ý tưởng/ngày theo tỷ lệ 70% hiệu quả - 20% xu hướng - 10% thử nghiệm, chống trùng chéo 6 kênh.",
            ["fanpage_profiles", "trends", "content_history"],
            ["target_date", "items"],
            ["read:profiles", "read:trends", "write:content_history_db"],
            timeout_sec=45.0, max_retries=2,
        ),
        AgentSpec(
            "copywriter", "Copywriter Agent",
            "Soạn Hook, nội dung hiển thị trên video, Caption, Hashtag riêng từng kênh và câu hỏi gợi mở thảo luận.",
            ["plan_items", "brand_dna"],
            ["scripts", "captions"],
            ["call:shared_llm", "read:profiles"],
            timeout_sec=90.0, max_retries=2,
        ),
        AgentSpec(
            "designer", "Designer Agent",
            "Chọn bảng màu V50/V70 tương phản cao và kết xuất lớp phủ PNG 1080x1920 tiếng Việt sắc nét.",
            ["scripts", "palette_strategy"],
            ["png_overlays"],
            ["read:fonts", "write:output_png"],
            timeout_sec=60.0, max_retries=2,
        ),
        AgentSpec(
            "video_producer", "Video Producer Agent",
            "Dựng video dọc 1080x1920 loop 16s bằng Cloud FFmpeg headless hoặc phối hợp Local/Hybrid.",
            ["png_overlays", "broll_pool", "audio_pool", "render_mode"],
            ["mp4_files", "manifest"],
            ["exec:ffmpeg_bounded", "write:output_mp4"],
            timeout_sec=300.0, max_retries=1,
        ),
        AgentSpec(
            "quality_control", "Quality Control Agent",
            "Kiểm định video bằng FFprobe/FFmpeg (9:16, thời lượng, âm thanh, màn hình đen, SHA-256, chống nhầm kênh).",
            ["manifest_items"],
            ["qc_results", "approved_items"],
            ["exec:ffprobe", "read:output_mp4"],
            timeout_sec=120.0, max_retries=1,
        ),
        AgentSpec(
            "publisher", "Publisher Agent",
            "Đặt lịch trước 48h hoặc xuất bản đúng khung giờ 06:30/11:30/19:30 qua Meta Reels API, mặc định Dry Run.",
            ["approved_items", "live_enabled"],
            ["published_or_scheduled", "ledger_entries"],
            ["write:meta_reels_publish", "write:publish_ledger_db"],
            timeout_sec=180.0, max_retries=2,
        ),
        AgentSpec(
            "community", "Community Agent",
            "Đọc bình luận, phân loại 8 nhóm, trả lời tự động nhóm an toàn và chuyển nhạy cảm cho quản trị viên.",
            ["page_objects", "auto_reply_policy"],
            ["auto_replied", "queued_review"],
            ["read:meta_comments", "write:meta_comment_replies"],
            timeout_sec=90.0, max_retries=2,
        ),
        AgentSpec(
            "learning", "Learning Agent",
            "Phân tích hiệu suất thật để cập nhật Adaptive Brain V70 (trọng số chủ đề, màu sắc, hook) có cơ chế rollback.",
            ["reel_performance_db", "fanpage_profiles"],
            ["updated_pages", "current_version"],
            ["read:reel_performance_db", "write:fanpage_profiles", "write:strategy_versions"],
            timeout_sec=60.0, max_retries=1,
        ),
        AgentSpec(
            "technician", "Technician Agent",
            "Theo dõi sức khỏe hệ thống, kiểm soát chi phí Zero-Cost và kích hoạt AI Self-Healing khi có sự cố.",
            ["system_logs", "quota_ledger"],
            ["health_report", "healing_actions"],
            ["read:logs", "write:self_healing_proposals"],
            timeout_sec=45.0, max_retries=1,
        ),
    ]
    return {s.agent_id: s for s in specs}


class MultiAgentOrchestrator:
    """Bộ điều phối trung tâm quản lý vòng đời, retry, timeout và nhật ký của 12 AI Agent."""

    def __init__(
        self,
        cost_mgr: Optional[ZeroCostManager] = None,
        healer: Optional[AISelfHealingEngine] = None,
    ):
        self.agents: Dict[str, AgentSpec] = build_default_12_agents()
        self.cost_mgr = cost_mgr or ZeroCostManager()
        self.healer = healer or AISelfHealingEngine(sandbox_mode=True)
        self._handlers: Dict[str, Callable[[Dict[str, Any]], Dict[str, Any]]] = {}

    def register_handler(self, agent_id: str, fn: Callable[[Dict[str, Any]], Dict[str, Any]]) -> None:
        if agent_id not in self.agents:
            raise KeyError(f"Agent không tồn tại: {agent_id}")
        self._handlers[agent_id] = fn

    def run_agent(self, agent_id: str, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        if agent_id not in self.agents:
            raise KeyError(f"Agent không tồn tại: {agent_id}")
        spec = self.agents[agent_id]
        inp = payload or {}

        # Kiểm tra điều kiện dừng do hết quota AI nếu agent gọi LLM
        if "call:shared_llm" in spec.permissions:
            chk = self.cost_mgr.check_allowance("gemini_api_requests", 1.0)
            if not chk["allowed"]:
                spec.state = "stopped_quota"
                rec = {
                    "at": datetime.now(VN_TZ).isoformat(timespec="seconds"),
                    "state": spec.state,
                    "error": "Đã chạm ngưỡng dừng hạn mức Gemini API.",
                }
                spec.execution_log.append(rec)
                return {"ok": False, "agent_id": agent_id, "state": spec.state, "quota": chk}

        handler = self._handlers.get(agent_id)
        attempts = 0
        last_err = ""
        spec.state = "running"

        while attempts <= spec.max_retries:
            attempts += 1
            t0 = time.perf_counter()
            try:
                if handler is not None:
                    out = handler(inp)
                else:
                    out = {"ok": True, "agent_id": agent_id, "note": f"{spec.name} sẵn sàng (default handler)."}

                elapsed = round(time.perf_counter() - t0, 3)
                if elapsed > spec.timeout_sec:
                    raise TimeoutError(f"{spec.name} vượt giới hạn thời gian ({elapsed}s > {spec.timeout_sec}s)")

                if out.get("ok") is True:
                    spec.state = "succeeded"
                    if "call:shared_llm" in spec.permissions:
                        self.cost_mgr.record_usage("gemini_api_requests", 1.0, note=spec.name)
                    spec.execution_log.append(
                        {
                            "at": datetime.now(VN_TZ).isoformat(timespec="seconds"),
                            "attempt": attempts,
                            "elapsed_sec": elapsed,
                            "state": "succeeded",
                        }
                    )
                    return {"ok": True, "agent_id": agent_id, "attempts": attempts, "elapsed_sec": elapsed, "output": out}

                last_err = str(out.get("error") or "Điều kiện thành công chưa đạt")
            except Exception as exc:
                last_err = f"{type(exc).__name__}: {exc}"

            # Kiểm tra lỗi xác thực nghiêm trọng -> dừng ngay không retry vô ích
            diag = self.healer.diagnose_log(last_err)
            if diag["error_type"] in ("token_expired", "token_revoked"):
                spec.state = "stopped_auth"
                spec.execution_log.append(
                    {"at": datetime.now(VN_TZ).isoformat(timespec="seconds"), "attempt": attempts, "state": spec.state, "error": last_err}
                )
                return {"ok": False, "agent_id": agent_id, "state": spec.state, "error": last_err, "diagnosis": diag}

        spec.state = "failed"
        diag = self.healer.diagnose_log(last_err)
        spec.execution_log.append(
            {"at": datetime.now(VN_TZ).isoformat(timespec="seconds"), "attempt": attempts, "state": "failed", "error": last_err}
        )
        return {"ok": False, "agent_id": agent_id, "attempts": attempts, "state": "failed", "error": last_err, "diagnosis": diag}

    def snapshot_status(self) -> List[Dict[str, Any]]:
        return [
            {
                "agent_id": s.agent_id,
                "name": s.name,
                "role": s.role,
                "shared_model_tier": s.shared_model_tier,
                "timeout_sec": s.timeout_sec,
                "max_retries": s.max_retries,
                "permissions": s.permissions,
                "state": s.state,
                "runs_logged": len(s.execution_log),
                "last_log": s.execution_log[-1] if s.execution_log else None,
            }
            for s in self.agents.values()
        ]
