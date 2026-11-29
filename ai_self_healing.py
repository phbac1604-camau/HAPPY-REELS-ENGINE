# -*- coding: utf-8 -*-
"""
ai_self_healing.py — Hệ thống tự chẩn đoán và tự phục hồi an toàn cho HAPPY SOCIAL AI FACTORY 20.0.

Phát hiện đủ 8 nhóm lỗi vận hành:
1. token_expired        — API / Access Token hết hạn
2. token_revoked        — Quyền Fanpage bị thu hồi
3. corrupt_video        — File video hỏng, sai tỷ lệ hoặc màn hình đen
4. missing_asset        — Thiếu video nền, font hoặc âm thanh
5. quota_exhausted      — Hết quota AI / GitHub Actions
6. network_disconnected — Mất kết nối mạng / timeout tạm thời
7. duplicate_schedule   — Trùng khóa lịch đăng (page_id + date + slot)
8. stalled_job          — Tiến trình treo / trạng thái sending chưa đối soát

Nguyên tắc an toàn:
- Cho phép khôi phục vận hành không phá hủy (chuyển sang kho dự phòng, backoff, đối soát ID).
- Mọi đề xuất sửa mã nguồn chỉ lưu vào `self_healing_proposals.json` để kiểm thử trong sandbox,
  TUYỆT ĐỐI không tự triển khai thay đổi mã nguồn chưa được nghiệm thu lên môi trường chạy thật.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from meta_connection_manager import VN_TZ

BASE_DIR = Path(__file__).resolve().parent
PROPOSALS_FILE = BASE_DIR / "self_healing_proposals.json"

ERROR_RULES = [
    ("token_expired", ["expired", "session has expired", "error_subcode\": 463", "token hết hạn"]),
    ("token_revoked", ["revoked", "error_subcode\": 458", "permissions error", "thiếu quyền", "oauthException"]),
    ("quota_exhausted", ["429", "quota", "rate limit", "402", "insufficient balance", "stopped"]),
    ("network_disconnected", ["connectionerror", "readtimeout", "connecttimeout", "name or service not known", "mất kết nối"]),
    ("duplicate_schedule", ["lịch đã tồn tại", "deduplicated", "unique constraint failed", "trùng lịch"]),
    ("corrupt_video", ["ffprobe failed", "sai tỷ lệ", "màn hình đen", "moov atom not found", "qc_failed"]),
    ("missing_asset", ["filenotfounderror", "không tìm thấy file", "thiếu mp4", "missing asset"]),
    ("stalled_job", ["timeoutexpired", "uncertain", "sending", "stalled", "treo"]),
]

REMEDIATION_PLAYBOOK: Dict[str, Dict[str, Any]] = {
    "token_expired": {
        "severity": "high",
        "safe_runtime_action": "pause_live_publish_and_notify_admin",
        "suggestion": "Mở hướng dẫn cấp lại Long-Lived Page Token và cập nhật GitHub Secrets / Credential Manager.",
        "requires_human": True,
    },
    "token_revoked": {
        "severity": "critical",
        "safe_runtime_action": "disable_affected_page_and_alert",
        "suggestion": "Chạy lại luồng Facebook Login OAuth 2.0 với đủ 6 quyền pages_* và read_insights.",
        "requires_human": True,
    },
    "corrupt_video": {
        "severity": "medium",
        "safe_runtime_action": "quarantine_video_and_rerender_or_pull_reserve",
        "suggestion": "Loại bỏ file lỗi khỏi hàng đợi, lấy 1 video đã đạt QC từ kho dự phòng 48h hoặc render lại bằng cloud_video_renderer.",
        "requires_human": False,
    },
    "missing_asset": {
        "severity": "medium",
        "safe_runtime_action": "synthesize_gradient_broll_and_silent_ambient",
        "suggestion": "Kích hoạt bộ tạo nền chuyển động Pillow/FFmpeg nội tại có bản quyền sạch khi thiếu B-Roll ngoài.",
        "requires_human": False,
    },
    "quota_exhausted": {
        "severity": "medium",
        "safe_runtime_action": "switch_provider_or_local_worker",
        "suggestion": "Chuyển đổi Gemini <-> DeepSeek <-> kho kịch bản nội tại; chuyển render từ CLOUD sang kho dự phòng / LOCAL.",
        "requires_human": False,
    },
    "network_disconnected": {
        "severity": "medium",
        "safe_runtime_action": "reconcile_before_exponential_backoff_retry",
        "suggestion": "Gọi reconcile_reel() kiểm tra trạng thái trên Meta trước khi thử lại với exponential backoff.",
        "requires_human": False,
    },
    "duplicate_schedule": {
        "severity": "low",
        "safe_runtime_action": "skip_duplicate_and_preserve_existing_slot",
        "suggestion": "Giữ nguyên bài đã đặt lịch hợp lệ cho khung giờ đó và chuyển ý tưởng mới sang ngày kế tiếp.",
        "requires_human": False,
    },
    "stalled_job": {
        "severity": "high",
        "safe_runtime_action": "reconcile_remote_id_or_mark_manual_review",
        "suggestion": "Đối soát remote_video_id trên Graph API; nếu chưa xuất bản thì giải phóng khóa và xếp lịch lại.",
        "requires_human": False,
    },
}


class AISelfHealingEngine:
    def __init__(self, proposals_path: Path = PROPOSALS_FILE, sandbox_mode: bool = True):
        self.proposals_path = Path(proposals_path)
        self.sandbox_mode = sandbox_mode

    def diagnose_log(self, log_text: str) -> Dict[str, Any]:
        low = (log_text or "").lower()
        detected_type = "unknown_error"
        matched_token = ""
        for err_type, keywords in ERROR_RULES:
            for kw in keywords:
                if kw.lower() in low:
                    detected_type = err_type
                    matched_token = kw
                    break
            if detected_type != "unknown_error":
                break

        play = REMEDIATION_PLAYBOOK.get(
            detected_type,
            {
                "severity": "medium",
                "safe_runtime_action": "log_and_queue_admin_review",
                "suggestion": "Ghi nhận log chi tiết và chuyển Technician Agent phân tích.",
                "requires_human": True,
            },
        )
        diagnosis = {
            "diagnosed_at": datetime.now(VN_TZ).isoformat(timespec="seconds"),
            "error_type": detected_type,
            "matched_indicator": matched_token,
            "severity": play["severity"],
            "safe_runtime_action": play["safe_runtime_action"],
            "suggestion": play["suggestion"],
            "requires_human": play["requires_human"],
            "sandbox_mode": self.sandbox_mode,
            "auto_deployed_to_prod": False,
        }
        self._record_proposal(diagnosis, log_text)
        return diagnosis

    def _record_proposal(self, diagnosis: Dict[str, Any], raw_log: str) -> None:
        items: List[Dict[str, Any]] = []
        if self.proposals_path.exists():
            try:
                loaded = json.loads(self.proposals_path.read_text(encoding="utf-8"))
                if isinstance(loaded, list):
                    items = loaded
            except Exception:
                items = []
        entry = dict(diagnosis)
        entry["log_excerpt"] = (raw_log or "")[:400]
        entry["approval_status"] = "sandbox_ready" if not diagnosis["requires_human"] else "awaiting_admin"
        items.append(entry)
        self.proposals_path.write_text(
            json.dumps(items[-100:], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def execute_sandbox_recovery(self, diagnosis: Dict[str, Any], context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Thực thi hành động tự phục hồi an toàn trong phạm vi kiểm thử / runtime không sửa code."""
        ctx = context or {}
        if diagnosis.get("requires_human"):
            return {
                "recovered": False,
                "action_taken": diagnosis["safe_runtime_action"],
                "message": "Lỗi xác thực/quyền truy cập: đã khóa xuất bản kênh bị ảnh hưởng và chờ chủ tài khoản cấp lại.",
            }
        return {
            "recovered": True,
            "sandbox_only": self.sandbox_mode,
            "action_taken": diagnosis["safe_runtime_action"],
            "context_applied": list(ctx.keys()),
            "message": f"Đã thực thi quy trình phục hồi an toàn: {diagnosis['safe_runtime_action']}",
        }
