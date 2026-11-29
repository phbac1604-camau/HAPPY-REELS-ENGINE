# -*- coding: utf-8 -*-
"""
reels_production_adapter.py — Kết nối hệ thống quản lý 6 Fanpage với Engine sản xuất Reels V50/V51/V55.

Mỗi Fanpage có lô sản xuất riêng gồm 3 Reel/ngày (06:30, 11:30, 19:30),
tương thích hoàn toàn với định dạng JSON V50/V51/V55 và xuất manifest chuẩn cho Scheduler.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import ai_reels_brain as brain
import security_vault as vault
from ai_content_strategy import AIContentStrategy, DAILY_SLOTS
from meta_connection_manager import VN_TZ

BASE_DIR = Path(__file__).resolve().parent


class ReelsProductionAdapter:
    def __init__(
        self,
        work_root_dir: Path = BASE_DIR,
        strategy: Optional[AIContentStrategy] = None,
    ):
        self.work_root_dir = Path(work_root_dir)
        self.strategy = strategy or AIContentStrategy()
        self.config = brain.AIConfigManager()
        self.ai_client = brain.MultiLayerAIClient(self.config)
        self.diary = brain.ReelsLearningDiary()

    def build_v02_payload_for_page(
        self,
        profile_id: str,
        ideas_for_page: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """
        Tạo payload JSON chuẩn V50/V51/V55 (3 bài) cho một Fanpage cụ thể,
        dùng `generate_full_v02_batch` + `apply_channel_preset` của `ai_reels_brain.py`.
        """
        profiles = self.strategy.load_profiles()
        prof = profiles.get(profile_id, {})
        legacy_id = prof.get("legacy_preset_id", profile_id)
        preset = brain.get_channel_preset(legacy_id) or brain.get_channel_preset(profile_id)

        topic = " | ".join(i.get("topic", "") for i in ideas_for_page if i.get("topic")) or prof.get("spirit", "")
        final_payload, _provider = brain.generate_full_v02_batch(
            ai_client=self.ai_client,
            diary=self.diary,
            topic=topic,
            num_channels=len(ideas_for_page) or 3,
            channel_preset=preset,
        )
        items = (
            final_payload.get("items", [])
            if isinstance(final_payload, dict)
            else (list(final_payload) if isinstance(final_payload, list) else [])
        )
        if not items:
            items = [
                brain._generate_smart_local_item(topic, k + 1, channel_preset=preset)
                for k in range(len(ideas_for_page) or 3)
            ]

        payload = {
            "meta": {
                "profile_id": profile_id,
                "page_id": prof.get("page_id", ""),
                "display_name": prof.get("display_name", profile_id),
                "strategy_version": prof.get("strategy_version", "v60.1"),
                "generated_at": datetime.now(VN_TZ).isoformat(timespec="seconds"),
            },
            "items": items[: len(ideas_for_page) or 3],
        }
        if preset:
            payload = brain.apply_channel_preset(payload, preset)
        return payload

    def produce_daily_batches(
        self,
        target_date: Optional[str] = None,
        profile_ids: Optional[List[str]] = None,
        render_videos: bool = True,
        progress_cb: Optional[Callable[[float, str], None]] = None,
    ) -> Dict[str, Any]:
        """
        Sản xuất lô riêng cho từng Fanpage (3 Reel/Fanpage, tổng 18 Reel/ngày nếu đủ 6 kênh)
        và xuất manifest chuẩn cho `reels_scheduler.py` + `video_quality_checker.py`.
        """
        guard = vault.check_resource_guard()
        if not guard["ok"]:
            return {
                "ok": False,
                "error": "Tài nguyên hệ thống vượt ngưỡng an toàn: " + "; ".join(guard["warnings"]),
                "resource_guard": guard,
                "manifests": [],
            }

        dt_str = target_date or (datetime.now(VN_TZ) + timedelta(days=1)).strftime("%Y-%m-%d")
        plan = self.strategy.generate_daily_plan(target_date=dt_str, record_to_history=True)
        items_by_page: Dict[str, List[Dict[str, Any]]] = {}
        for it in plan["items"]:
            pid = it["profile_id"]
            if profile_ids and pid not in profile_ids:
                continue
            items_by_page.setdefault(pid, []).append(it)

        all_manifests: List[Dict[str, Any]] = []
        batch_results: Dict[str, Any] = {}
        total_pages = max(1, len(items_by_page))

        for idx_p, (pid, page_ideas) in enumerate(items_by_page.items()):
            if progress_cb:
                progress_cb(idx_p / total_pages, f"Đang sản xuất lô cho Fanpage {pid} ({len(page_ideas)} Reel)...")

            payload = self.build_v02_payload_for_page(pid, page_ideas)
            batch_slug = f"{dt_str.replace('-', '')}_{pid}_V60"
            batch_dir = self.work_root_dir / "output" / dt_str / batch_slug
            batch_dir.mkdir(parents=True, exist_ok=True)
            json_path = batch_dir / f"{batch_slug}.json"
            json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

            rendered_mp4s: List[Path] = []
            if render_videos:
                res = brain.run_full_automated_reels_pipeline(
                    input_file_path=json_path,
                    custom_batch_name=batch_slug,
                    work_root_dir=batch_dir,
                    duration=16.0,
                    crossfade=1.5,
                    num_channels_if_text=len(page_ideas),
                    progress_cb=progress_cb,
                )
                out_dir = Path(res.get("output_dir") or (batch_dir / "Video_Hoan_Thien"))
                if out_dir.exists():
                    rendered_mp4s = sorted(out_dir.glob("*.mp4"))
                batch_results[pid] = res
            else:
                batch_results[pid] = {"ok": True, "json_path": str(json_path), "dry_plan_only": True}

            v02_items = payload.get("items", [])
            for i, idea in enumerate(page_ideas):
                v_item = v02_items[i] if i < len(v02_items) else {}
                png_name = v_item.get("out") or f"{i + 1:02d}_{pid}.png"
                mp4_path = rendered_mp4s[i] if i < len(rendered_mp4s) else (batch_dir / "Video_Hoan_Thien" / Path(png_name).with_suffix(".mp4").name)
                caption_text = v_item.get("caption") or idea.get("title_idea", "")
                hashtags = idea.get("hashtags") or []
                if hashtags and not any(h.lower() in caption_text.lower() for h in hashtags):
                    caption_text = f"{caption_text}\n{' '.join(hashtags)}"

                manifest_item = {
                    "job_id": f"{dt_str}_{pid}_{idea['time_slot'].replace(':', '')}_{uuid.uuid4().hex[:6]}",
                    "page": pid,
                    "profile_id": pid,
                    "page_id": idea.get("page_id", ""),
                    "content": v_item.get("body") or idea.get("hook_suggestion", ""),
                    "caption": caption_text,
                    "hashtags": hashtags,
                    "video_prompt": v_item.get("video_prompt", ""),
                    "png_filename": png_name,
                    "mp4_filename": mp4_path.name,
                    "video": str(mp4_path),
                    "publish_at": idea["publish_at"],
                    "time_slot": idea["time_slot"],
                    "strategy_version": idea.get("strategy_version", "v60.1"),
                    "qc_status": "pending",
                    "quality_passed": False,
                }
                all_manifests.append(manifest_item)

        manifest_file = self.work_root_dir / f"reels_manifest_{dt_str}.json"
        manifest_file.write_text(
            json.dumps({"target_date": dt_str, "items": all_manifests}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        if progress_cb:
            progress_cb(1.0, f"Hoàn tất tạo {len(all_manifests)} manifest cho ngày {dt_str}.")

        return {
            "ok": True,
            "target_date": dt_str,
            "manifest_file": str(manifest_file),
            "total_items": len(all_manifests),
            "items": all_manifests,
            "batches": batch_results,
        }
