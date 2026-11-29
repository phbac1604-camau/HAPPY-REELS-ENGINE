# -*- coding: utf-8 -*-
"""
ai_comment_manager.py — AI Community Manager cho 6 Fanpage.

Chức năng:
- Đọc bình luận qua Meta Graph API (`/{object_id}/comments`).
- Phân loại 8 nhóm: cam_on, loi_chuc, chia_se, cau_hoi, gop_y, khieu_nai, nhay_cam, spam.
- Tạo câu trả lời tiếng Việt chân thành, đúng giọng từng Fanpage.
- Tự động trả lời bình luận đơn giản ít rủi ro (nếu không tạm dừng),
  chuyển khiếu nại / nhạy cảm / góp ý chuyên môn sang hàng đợi quản trị viên duyệt.
- Mỗi bình luận chỉ trả lời tối đa 1 lần, có giới hạn tần suất và bộ lọc từ khóa nhạy cảm.
"""

from __future__ import annotations

import contextlib
import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests

import ai_reels_brain as brain
from meta_connection_manager import MetaConnectionManager, VN_TZ

BASE_DIR = Path(__file__).resolve().parent
COMMENTS_DB = BASE_DIR / "comments_manager.db"
PROFILES_FILE = BASE_DIR / "fanpage_profiles.json"

SENSITIVE_KEYWORDS = [
    "lừa đảo", "bịp", "phản động", "chính trị", "tự tử", "tự hại",
    "bạo lực", "khiếu nại", "kiện", "báo công an", "hủy hoại", "chết",
]

SPAM_KEYWORDS = [
    "inbox zalo", "vay tiền", "cá độ", "tài xỉu", "bán sim",
    "tuyển cộng tác viên", "nhấp vào link", "bit.ly/", "http://", "https://",
]

AUTO_REPLY_ALLOWED_CATEGORIES = {"cam_on", "loi_chuc", "chia_se", "cau_hoi"}


class AICommentManager:
    def __init__(
        self,
        db_path: Path = COMMENTS_DB,
        conn_mgr: Optional[MetaConnectionManager] = None,
        profiles_file: Path = PROFILES_FILE,
        session: Optional[requests.Session] = None,
    ):
        self.db_path = Path(db_path)
        self.conn_mgr = conn_mgr or MetaConnectionManager()
        self.profiles_file = Path(profiles_file)
        self.session = session or requests.Session()
        self.paused = False
        self.max_replies_per_run = 20
        self._init_db()

    @contextlib.contextmanager
    def _connect(self):
        con = sqlite3.connect(self.db_path, timeout=30)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA journal_mode=WAL")
        try:
            with con:
                yield con
        finally:
            con.close()

    def _init_db(self) -> None:
        with self._connect() as con:
            con.executescript(
                """
                CREATE TABLE IF NOT EXISTS comments_log (
                    comment_id TEXT PRIMARY KEY,
                    profile_id TEXT NOT NULL,
                    object_id TEXT NOT NULL,
                    author_name TEXT,
                    message TEXT NOT NULL,
                    category TEXT NOT NULL,
                    status TEXT NOT NULL,
                    suggested_reply TEXT,
                    replied_text TEXT,
                    created_time TEXT,
                    updated_at TEXT NOT NULL
                );
                """
            )

    def classify_comment(self, text: str) -> str:
        low = (text or "").strip().lower()
        if not low:
            return "spam"
        if any(k in low for k in SPAM_KEYWORDS):
            return "spam"
        if any(k in low for k in SENSITIVE_KEYWORDS):
            return "nhay_cam"
        if any(k in low for k in ("tệ quá", "sai rồi", "thất vọng", "không đúng", "bực mình")):
            return "khieu_nai"
        if any(k in low for k in ("góp ý", "nên sửa", "nên thêm", "lần sau")):
            return "gop_y"
        if "?" in low or any(k in low for k in ("làm sao", "ở đâu", "bao nhiêu", "khi nào", "là gì")):
            return "cau_hoi"
        if any(k in low for k in ("cảm ơn", "cam on", "biết ơn", "tuyệt vời", "hay quá", "ý nghĩa")):
            return "cam_on"
        if any(k in low for k in ("chúc", "bình an", "mạnh khỏe", "may mắn", "an lành")):
            return "loi_chuc"
        return "chia_se"

    def generate_reply(self, profile_id: str, comment_text: str, category: str) -> str:
        profiles = {}
        if self.profiles_file.exists():
            profiles = json.loads(self.profiles_file.read_text(encoding="utf-8")).get("fanpages", {})
        prof = profiles.get(profile_id, {})
        page_name = prof.get("display_name", profile_id)

        templates = {
            "cam_on": f"Cảm ơn bạn thật nhiều vì đã đồng hành cùng {page_name}! Chúc bạn một ngày thật nhiều niềm vui và bình an.",
            "loi_chuc": f"{page_name} xin gửi lại bạn lời chúc bình an, sức khỏe và thật nhiều điều tốt đẹp!",
            "chia_se": f"Cảm ơn bạn đã chia sẻ câu chuyện rất chân thành với {page_name}. Chúc bạn luôn vững tâm và an yên!",
            "cau_hoi": f"Cảm ơn bạn đã quan tâm đến {page_name}! Nội dung này được chia sẻ để lan tỏa góc nhìn tích cực hằng ngày ạ.",
        }
        if category in templates:
            # Thử dùng AI nếu có API key cấu hình, ngược lại dùng mẫu tự nhiên
            try:
                cfg = brain.AIConfigManager()
                if cfg.data.get("gemini_api_key") or cfg.data.get("deepseek_api_key"):
                    client = brain.MultiLayerAIClient(cfg)
                    sys_p = (
                        f"Bạn là quản trị viên Fanpage '{page_name}' ({prof.get('tone_of_voice', '')}). "
                        "Hãy viết 1 câu trả lời bình luận tiếng Việt ngắn gọn (1-2 câu), chân thành, ấm áp, không sáo rỗng."
                    )
                    ok, txt, _ = client.generate(sys_p, f"Bình luận của độc giả: {comment_text}")
                    if ok and txt and len(txt.strip()) >= 10:
                        return txt.strip()[:300]
            except Exception:
                pass
            return templates[category]
        return ""

    def process_incoming_comments(
        self,
        profile_id: str,
        object_id: str,
        comments: List[Dict[str, Any]],
        auto_reply_live: bool = False,
    ) -> Dict[str, Any]:
        """Xử lý danh sách bình luận mới, phân loại, chống trả lời lặp và lưu hàng đợi."""
        now_iso = datetime.now(VN_TZ).isoformat(timespec="seconds")
        page_token = self.conn_mgr.get_page_token(profile_id) if auto_reply_live else ""

        auto_replied = 0
        queued_review = 0
        skipped = 0

        with self._connect() as con:
            for c in comments:
                cid = str(c.get("id") or "")
                msg = str(c.get("message") or "").strip()
                if not cid or not msg:
                    continue
                exists = con.execute("SELECT status FROM comments_log WHERE comment_id = ?", (cid,)).fetchone()
                if exists:
                    skipped += 1
                    continue

                cat = self.classify_comment(msg)
                suggested = self.generate_reply(profile_id, msg, cat) if cat in AUTO_REPLY_ALLOWED_CATEGORIES else ""
                status = "needs_review" if cat in ("khieu_nai", "nhay_cam", "gop_y") else (
                    "ignored_spam" if cat == "spam" else "ready_to_reply"
                )
                replied_text = None

                if (
                    status == "ready_to_reply"
                    and not self.paused
                    and auto_replied < self.max_replies_per_run
                    and auto_reply_live
                    and page_token
                ):
                    resp = self.session.post(
                        f"{self.conn_mgr.graph_base}/{cid}/comments",
                        data={"message": suggested, "access_token": page_token},
                        timeout=15,
                    )
                    if resp.status_code == 200:
                        status = "auto_replied"
                        replied_text = suggested
                        auto_replied += 1
                elif status == "needs_review":
                    queued_review += 1

                con.execute(
                    """
                    INSERT INTO comments_log(
                        comment_id, profile_id, object_id, author_name, message,
                        category, status, suggested_reply, replied_text, created_time, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        cid, profile_id, object_id,
                        (c.get("from") or {}).get("name") if isinstance(c.get("from"), dict) else None,
                        msg, cat, status, suggested, replied_text,
                        c.get("created_time"), now_iso,
                    ),
                )

        return {
            "ok": True,
            "auto_replied": auto_replied,
            "queued_review": queued_review,
            "skipped": skipped,
            "paused": self.paused,
        }

    def fetch_and_process_object(self, profile_id: str, object_id: str, auto_reply_live: bool = False) -> Dict[str, Any]:
        token = self.conn_mgr.get_page_token(profile_id)
        if not token:
            return {"ok": False, "error": f"Thiếu Page Token cho {profile_id}"}
        resp = self.session.get(
            f"{self.conn_mgr.graph_base}/{object_id}/comments",
            params={"fields": "id,message,created_time,from", "limit": 50, "access_token": token},
            timeout=20,
        )
        if resp.status_code != 200:
            return {"ok": False, "error": resp.text}
        return self.process_incoming_comments(profile_id, object_id, resp.json().get("data", []), auto_reply_live=auto_reply_live)

    def get_summary(self) -> Dict[str, Any]:
        with self._connect() as con:
            replied = con.execute("SELECT COUNT(*) FROM comments_log WHERE status='auto_replied'").fetchone()[0]
            review = con.execute("SELECT COUNT(*) FROM comments_log WHERE status='needs_review'").fetchone()[0]
            ready = con.execute("SELECT COUNT(*) FROM comments_log WHERE status='ready_to_reply'").fetchone()[0]
            return {"auto_replied": replied, "needs_review": review, "ready_to_reply": ready}
