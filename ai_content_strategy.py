# -*- coding: utf-8 -*-
"""
ai_content_strategy.py — Chiến lược nội dung độc lập cho 6 Fanpage & chống trùng lặp.

Mỗi ngày tạo 18 ý tưởng Reel khác biệt (3 Reel / Fanpage cho 06:30, 11:30, 19:30):
- 70% nội dung thuộc nhóm đã chứng minh hiệu quả (proven)
- 20% xu hướng mới phù hợp (trending)
- 10% thử nghiệm sáng tạo (experimental)
Kiểm tra trùng lặp xuyên suốt 6 Fanpage bằng hash + độ tương đồng ngữ nghĩa trong `content_history.db`.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import random
import re
import sqlite3
import unicodedata
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from meta_connection_manager import VN_TZ

BASE_DIR = Path(__file__).resolve().parent
PROFILES_FILE = BASE_DIR / "fanpage_profiles.json"
TREND_FILE = BASE_DIR / "trend_memory.json"
RULES_FILE = BASE_DIR / "ai_learning_rules.json"
CONTENT_HISTORY_DB = BASE_DIR / "content_history.db"

DAILY_SLOTS = ("06:30", "11:30", "19:30")


def _norm_tokens(text: str) -> set:
    s = (text or "").replace("Đ", "D").replace("đ", "d")
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    words = re.findall(r"[a-z0-9]{2,}", s.lower())
    stop = {"cua", "cho", "nhung", "cac", "mot", "ngay", "ban", "moi", "trong", "khong", "the", "voi", "khi"}
    return {w for w in words if w not in stop}


def content_hash(text: str) -> str:
    norm = " ".join(sorted(_norm_tokens(text))) or (text or "").strip().lower()
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()


def jaccard_similarity(a: str, b: str) -> float:
    ta, tb = _norm_tokens(a), _norm_tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / float(len(ta | tb))


class ContentHistoryStore:
    def __init__(self, db_path: Path = CONTENT_HISTORY_DB):
        self.db_path = Path(db_path)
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
                CREATE TABLE IF NOT EXISTS content_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    profile_id TEXT NOT NULL,
                    target_date TEXT NOT NULL,
                    time_slot TEXT NOT NULL,
                    content_hash TEXT NOT NULL,
                    title TEXT NOT NULL,
                    topic TEXT,
                    bucket TEXT,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_ch_hash ON content_history(content_hash);
                CREATE INDEX IF NOT EXISTS idx_ch_date ON content_history(target_date);
                """
            )

    def is_duplicate(self, title: str, similarity_threshold: float = 0.65, lookback_limit: int = 300) -> Tuple[bool, str]:
        h = content_hash(title)
        with self._connect() as con:
            row = con.execute(
                "SELECT profile_id, target_date FROM content_history WHERE content_hash = ? LIMIT 1",
                (h,),
            ).fetchone()
            if row:
                return True, f"Trùng hash với {row['profile_id']} ({row['target_date']})"

            recent = con.execute(
                "SELECT profile_id, title FROM content_history ORDER BY id DESC LIMIT ?",
                (lookback_limit,),
            ).fetchall()
            for r in recent:
                sim = jaccard_similarity(title, r["title"])
                if sim >= similarity_threshold:
                    return True, f"Tương đồng ngữ nghĩa {sim:.0%} với {r['profile_id']}: {r['title'][:40]}"
        return False, ""

    def record(self, profile_id: str, target_date: str, time_slot: str, title: str, topic: str, bucket: str) -> None:
        now_iso = datetime.now(VN_TZ).isoformat(timespec="seconds")
        with self._connect() as con:
            con.execute(
                """
                INSERT INTO content_history(profile_id, target_date, time_slot, content_hash, title, topic, bucket, created_at)
                VALUES(?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (profile_id, target_date, time_slot, content_hash(title), title, topic, bucket, now_iso),
            )


class AIContentStrategy:
    def __init__(
        self,
        profiles_file: Path = PROFILES_FILE,
        trend_file: Path = TREND_FILE,
        rules_file: Path = RULES_FILE,
        history_db: Path = CONTENT_HISTORY_DB,
    ):
        self.profiles_file = Path(profiles_file)
        self.trend_file = Path(trend_file)
        self.rules_file = Path(rules_file)
        self.history = ContentHistoryStore(history_db)

    def load_profiles(self) -> Dict[str, Any]:
        if not self.profiles_file.exists():
            return {}
        return json.loads(self.profiles_file.read_text(encoding="utf-8")).get("fanpages", {})

    def load_rules(self) -> Dict[str, Any]:
        if self.rules_file.exists():
            return json.loads(self.rules_file.read_text(encoding="utf-8"))
        return {"semantic_similarity_threshold": 0.65, "forbidden_bait_phrases": []}

    def load_trends(self) -> List[Dict[str, Any]]:
        if self.trend_file.exists():
            return json.loads(self.trend_file.read_text(encoding="utf-8")).get("trends", [])
        return []

    def contains_forbidden_bait(self, text: str) -> Optional[str]:
        low = (text or "").lower()
        for phrase in self.load_rules().get("forbidden_bait_phrases", []):
            if phrase.lower() in low:
                return phrase
        return None

    def _pick_weighted(self, weights: Dict[str, float], fallback: List[str]) -> str:
        if weights:
            keys = list(weights.keys())
            vals = [max(0.1, float(weights[k])) for k in keys]
            return random.choices(keys, weights=vals, k=1)[0]
        return random.choice(fallback)

    def _slot_buckets(self) -> List[str]:
        """Phân bổ 3 slot/ngày theo tỷ lệ 70% proven / 20% trending / 10% experimental."""
        r = random.random()
        if r < 0.60:
            return ["proven", "proven", "trending"]
        if r < 0.90:
            return ["proven", "trending", "experimental"]
        return ["proven", "proven", "experimental"]

    def generate_daily_plan(
        self,
        target_date: Optional[str] = None,
        record_to_history: bool = True,
    ) -> Dict[str, Any]:
        """
        Tạo kế hoạch 18 ý tưởng Reel khác biệt cho ngày `target_date` (3 Reel / Fanpage).
        """
        dt_str = target_date or (datetime.now(VN_TZ) + timedelta(days=1)).strftime("%Y-%m-%d")
        profiles = self.load_profiles()
        trends = self.load_trends()
        sim_thresh = float(self.load_rules().get("semantic_similarity_threshold", 0.65))

        plan_items: List[Dict[str, Any]] = []
        used_titles_today: List[str] = []

        for pid, prof in profiles.items():
            buckets = self._slot_buckets()
            pillars = prof.get("content_pillars") or [prof.get("display_name", pid)]
            questions = prof.get("engagement_questions") or ["Bạn nghĩ sao về điều này?"]
            palettes = prof.get("palettes") or ["vang_le_hoi"]
            hashtags = prof.get("hashtags") or [f"#{pid}"]

            page_trends = [t for t in trends if pid in (t.get("target_fanpages") or [])]

            for idx, slot in enumerate(DAILY_SLOTS):
                bucket = buckets[idx]
                topic_key = self._pick_weighted(prof.get("topic_weights") or {}, pillars)
                palette = palettes[idx % len(palettes)]
                question = questions[idx % len(questions)]

                if bucket == "trending" and page_trends:
                    tr = page_trends[idx % len(page_trends)]
                    topic_label = tr.get("topic_name", topic_key)
                    idea_title = f"[{prof['display_name']}] {topic_label} ({dt_str} {slot})"
                    hook = tr.get("original_idea") or f"Góc nhìn {prof['display_name']} về {topic_label}"
                elif bucket == "experimental":
                    pillar = pillars[(idx + 1) % len(pillars)]
                    topic_label = f"Thử nghiệm: {pillar}"
                    idea_title = f"[{prof['display_name']}] {pillar} — góc nhìn mới ({dt_str} {slot})"
                    hook = f"Câu hỏi mở cho độc giả {prof['display_name']}: {question}"
                else:
                    pillar = pillars[idx % len(pillars)]
                    topic_label = pillar
                    idea_title = f"[{prof['display_name']}] {pillar} ({dt_str} {slot})"
                    hook = f"{prof.get('spirit', '')} — {question}"

                # Kiểm tra chống trùng lặp chéo 6 Fanpage
                is_dup, reason = self.history.is_duplicate(idea_title, similarity_threshold=sim_thresh)
                if is_dup or any(jaccard_similarity(idea_title, u) >= sim_thresh for u in used_titles_today):
                    idea_title = f"{idea_title} #{idx + 1}"

                used_titles_today.append(idea_title)
                if record_to_history:
                    self.history.record(pid, dt_str, slot, idea_title, topic_label, bucket)

                plan_items.append(
                    {
                        "profile_id": pid,
                        "page_id": prof.get("page_id", ""),
                        "display_name": prof.get("display_name", pid),
                        "legacy_preset_id": prof.get("legacy_preset_id", pid),
                        "target_date": dt_str,
                        "time_slot": slot,
                        "publish_at": f"{dt_str}T{slot}:00+07:00",
                        "bucket": bucket,
                        "topic": topic_label,
                        "title_idea": idea_title,
                        "hook_suggestion": hook,
                        "engagement_question": question,
                        "palette": palette,
                        "hashtags": hashtags,
                        "strategy_version": prof.get("strategy_version", "v60.1"),
                    }
                )

        return {
            "target_date": dt_str,
            "generated_at": datetime.now(VN_TZ).isoformat(timespec="seconds"),
            "total_ideas": len(plan_items),
            "items": plan_items,
        }
