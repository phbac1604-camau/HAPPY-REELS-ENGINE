# -*- coding: utf-8 -*-
"""
zero_cost_manager.py — Quản lý hạn mức Zero-Cost & Ngân sách an toàn cho HAPPY SOCIAL AI FACTORY 20.0.

Theo dõi 5 nhóm tài nguyên:
- github_actions_minutes (mặc định gói GitHub Free: 2.000 phút/tháng trên Linux runner)
- gemini_api_requests (hạn mức ngày theo gói được cấp, mặc định 1.000 req/ngày)
- google_drive_storage_mb (mặc định 15.360 MB = 15 GB)
- meta_api_calls (hạn mức giờ an toàn: 180 call/giờ)
- video_render_minutes (ngân sách dựng video trên Cloud Runner mỗi tháng: 1.200 phút)

Nguyên tắc:
- Có ngưỡng cảnh báo (warn_ratio) và ngưỡng dừng cứng (stop_ratio).
- Khi hết hạn mức dựng video trên Cloud, tự động chuyển sang kho dự phòng (RESERVE_INVENTORY) hoặc LOCAL Worker.
- Không tuyên bố hệ thống miễn phí vô hạn.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

from meta_connection_manager import VN_TZ

BASE_DIR = Path(__file__).resolve().parent
LEDGER_FILE = BASE_DIR / "zero_cost_ledger.json"

DEFAULT_QUOTAS: Dict[str, Dict[str, Any]] = {
    "github_actions_minutes": {
        "period": "monthly",
        "limit": 2000.0,
        "used": 0.0,
        "warn_ratio": 0.80,
        "stop_ratio": 0.95,
        "unit": "minutes",
    },
    "gemini_api_requests": {
        "period": "daily",
        "limit": 1000.0,
        "used": 0.0,
        "warn_ratio": 0.80,
        "stop_ratio": 0.95,
        "unit": "requests",
    },
    "google_drive_storage_mb": {
        "period": "total",
        "limit": 15360.0,
        "used": 0.0,
        "warn_ratio": 0.85,
        "stop_ratio": 0.95,
        "unit": "MB",
    },
    "meta_api_calls": {
        "period": "hourly",
        "limit": 180.0,
        "used": 0.0,
        "warn_ratio": 0.75,
        "stop_ratio": 0.90,
        "unit": "calls",
    },
    "video_render_minutes": {
        "period": "monthly",
        "limit": 1200.0,
        "used": 0.0,
        "warn_ratio": 0.80,
        "stop_ratio": 0.92,
        "unit": "minutes",
    },
}


class ZeroCostManager:
    def __init__(self, ledger_path: Path = LEDGER_FILE):
        self.ledger_path = Path(ledger_path)
        self.state = self._load()

    def _load(self) -> Dict[str, Any]:
        now_dt = datetime.now(VN_TZ)
        default_state = {
            "schema_version": "20.0",
            "policy_notice": "Hệ thống kiểm soát trong hạn mức gói miễn phí chuẩn; KHÔNG miễn phí vô hạn.",
            "month_key": now_dt.strftime("%Y-%m"),
            "day_key": now_dt.strftime("%Y-%m-%d"),
            "hour_key": now_dt.strftime("%Y-%m-%dT%H"),
            "resources": json.loads(json.dumps(DEFAULT_QUOTAS)),
            "events": [],
        }
        if self.ledger_path.exists():
            try:
                loaded = json.loads(self.ledger_path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict) and "resources" in loaded:
                    self._roll_windows(loaded, now_dt)
                    return loaded
            except Exception:
                pass
        return default_state

    def _roll_windows(self, data: Dict[str, Any], now_dt: datetime) -> None:
        m_key = now_dt.strftime("%Y-%m")
        d_key = now_dt.strftime("%Y-%m-%d")
        h_key = now_dt.strftime("%Y-%m-%dT%H")
        res = data.get("resources", {})

        if data.get("month_key") != m_key:
            for k, v in res.items():
                if v.get("period") == "monthly":
                    v["used"] = 0.0
            data["month_key"] = m_key
        if data.get("day_key") != d_key:
            for k, v in res.items():
                if v.get("period") == "daily":
                    v["used"] = 0.0
            data["day_key"] = d_key
        if data.get("hour_key") != h_key:
            for k, v in res.items():
                if v.get("period") == "hourly":
                    v["used"] = 0.0
            data["hour_key"] = h_key

    def save(self) -> None:
        self.ledger_path.write_text(
            json.dumps(self.state, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def check_allowance(self, resource: str, amount: float = 1.0) -> Dict[str, Any]:
        self._roll_windows(self.state, datetime.now(VN_TZ))
        info = self.state["resources"].get(resource)
        if not info:
            return {"allowed": False, "status": "unknown_resource", "ratio": 1.0}

        limit = max(0.0001, float(info["limit"]))
        projected = float(info["used"]) + float(amount)
        ratio = projected / limit
        stop_ratio = float(info.get("stop_ratio", 0.95))
        warn_ratio = float(info.get("warn_ratio", 0.80))

        if ratio >= stop_ratio:
            status = "stopped"
            allowed = False
        elif ratio >= warn_ratio:
            status = "warning"
            allowed = True
        else:
            status = "healthy"
            allowed = True

        return {
            "resource": resource,
            "allowed": allowed,
            "status": status,
            "used": round(float(info["used"]), 3),
            "projected": round(projected, 3),
            "limit": limit,
            "ratio": round(ratio, 4),
            "unit": info.get("unit", ""),
        }

    def record_usage(self, resource: str, amount: float, note: str = "") -> Dict[str, Any]:
        info = self.state["resources"].get(resource)
        if info is not None:
            info["used"] = round(float(info["used"]) + max(0.0, float(amount)), 4)
        chk = self.check_allowance(resource, 0.0)
        self.state.setdefault("events", []).append(
            {
                "at": datetime.now(VN_TZ).isoformat(timespec="seconds"),
                "resource": resource,
                "amount": amount,
                "status": chk["status"],
                "allowed": chk["allowed"],
                "note": note[:160],
            }
        )
        self.state["events"] = self.state["events"][-100:]
        self.save()
        return self.check_allowance(resource, 0.0)

    def recommend_render_mode(self, estimated_minutes: float = 5.0) -> Dict[str, Any]:
        """
        Tự động chọn chế độ dựng video phù hợp với hạn mức Cloud còn lại:
        - CLOUD: khi cả github_actions_minutes và video_render_minutes đều ở ngưỡng an toàn.
        - HYBRID: khi vào vùng cảnh báo (warn_ratio).
        - FALLBACK_RESERVE_OR_LOCAL: khi vượt ngưỡng dừng (stop_ratio).
        """
        gh = self.check_allowance("github_actions_minutes", estimated_minutes)
        vr = self.check_allowance("video_render_minutes", estimated_minutes)

        if not gh["allowed"] or not vr["allowed"]:
            return {
                "mode": "LOCAL",
                "fallback": "RESERVE_INVENTORY_OR_LOCAL_WORKER",
                "reason": "Đã chạm ngưỡng dừng an toàn của Cloud Runner; chuyển sang kho dự phòng 48h hoặc LOCAL Worker.",
                "github_actions": gh,
                "video_render": vr,
            }
        if gh["status"] == "warning" or vr["status"] == "warning":
            return {
                "mode": "HYBRID",
                "fallback": "PREFER_CACHED_ASSETS",
                "reason": "Hạn mức Cloud đã vượt ngưỡng cảnh báo 80%; kích hoạt chế độ HYBRID tiết kiệm phút chạy.",
                "github_actions": gh,
                "video_render": vr,
            }
        return {
            "mode": "CLOUD",
            "fallback": None,
            "reason": "Hạn mức Cloud đang trong vùng xanh an toàn.",
            "github_actions": gh,
            "video_render": vr,
        }

    def estimate_monthly_capacity(self, measured_sec_per_reel: float, target_reels_per_month: int = 540) -> Dict[str, Any]:
        """Tính toán khả năng dựng 540 Reels/tháng dựa trên tốc độ render thực tế đo được."""
        overhead_min_per_run = 0.8  # thời gian checkout + cài đặt cache mỗi lần chạy batch 18 Reels
        runs_per_month = 30
        render_minutes = (measured_sec_per_reel * target_reels_per_month) / 60.0
        total_gh_minutes = render_minutes + (overhead_min_per_run * runs_per_month)
        gh_limit = float(self.state["resources"]["github_actions_minutes"]["limit"])
        stop_budget = gh_limit * float(self.state["resources"]["github_actions_minutes"]["stop_ratio"])
        feasible = total_gh_minutes <= stop_budget
        return {
            "measured_sec_per_reel": round(measured_sec_per_reel, 3),
            "target_reels_per_month": target_reels_per_month,
            "estimated_render_minutes": round(render_minutes, 2),
            "estimated_total_github_minutes": round(total_gh_minutes, 2),
            "github_free_limit_minutes": gh_limit,
            "safe_stop_budget_minutes": round(stop_budget, 2),
            "feasible_within_free_tier": feasible,
        }

    def summary(self) -> Dict[str, Any]:
        self._roll_windows(self.state, datetime.now(VN_TZ))
        out = {}
        for k in self.state["resources"]:
            out[k] = self.check_allowance(k, 0.0)
        return {
            "policy_notice": self.state.get("policy_notice"),
            "month_key": self.state.get("month_key"),
            "day_key": self.state.get("day_key"),
            "resources": out,
            "recommended_render": self.recommend_render_mode(0.0),
        }
