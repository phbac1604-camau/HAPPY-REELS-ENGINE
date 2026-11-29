# -*- coding: utf-8 -*-
"""
facebook_analytics.py — AI Analytics Engine cho 6 Fanpage Facebook Reels.

Tính năng:
- Thu thập dữ liệu lịch sử 7, 30, 90 ngày qua Meta Graph API chính thức.
- Tự động phát hiện metric không còn được Meta hỗ trợ (ghi nhận vào bảng unsupported_metrics).
- Dữ liệu không có lưu NULL (None), tuyệt đối KHÔNG gán bằng 0.
- So sánh hiệu suất theo cùng độ tuổi kể từ lúc đăng (age cohort).
- Chuẩn hóa tương tác theo reach (hoặc views nếu reach unavailable).
- Lưu trữ bền vững bằng SQLite (`reel_performance.db`).
"""

from __future__ import annotations

import contextlib
import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests

from meta_connection_manager import MetaConnectionManager, VN_TZ

BASE_DIR = Path(__file__).resolve().parent
ANALYTICS_DB = BASE_DIR / "reel_performance.db"

CANDIDATE_VIDEO_INSIGHTS = [
    "post_impressions_unique",
    "plays",
    "blue_reels_play_count",
    "post_video_views",
    "post_video_avg_time_watched",
    "post_video_view_time",
    "post_video_complete_views_30s",
    "post_video_likes_by_reaction_type",
    "post_video_social_actions",
    "post_video_followers_gained",
]


def _age_bucket(published_at: Optional[str], now_dt: Optional[datetime] = None) -> str:
    if not published_at:
        return "unknown"
    try:
        pub = datetime.fromisoformat(published_at.replace("Z", "+00:00"))
        if pub.tzinfo is None:
            pub = pub.replace(tzinfo=VN_TZ)
        ref = now_dt or datetime.now(VN_TZ)
        hours = max(0.0, (ref - pub).total_seconds() / 3600.0)
        if hours < 6:
            return "0-6h"
        if hours < 24:
            return "6-24h"
        if hours < 72:
            return "1-3d"
        if hours < 168:
            return "3-7d"
        if hours < 720:
            return "7-30d"
        return "30d+"
    except Exception:
        return "unknown"


class FacebookAnalyticsEngine:
    def __init__(
        self,
        db_path: Path = ANALYTICS_DB,
        conn_mgr: Optional[MetaConnectionManager] = None,
        session: Optional[requests.Session] = None,
    ):
        self.db_path = Path(db_path)
        self.conn_mgr = conn_mgr or MetaConnectionManager()
        self.session = session or requests.Session()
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
                CREATE TABLE IF NOT EXISTS reels_metrics (
                    reel_id TEXT PRIMARY KEY,
                    profile_id TEXT NOT NULL,
                    page_id TEXT NOT NULL,
                    post_id TEXT,
                    caption TEXT,
                    published_at TEXT,
                    duration_sec REAL,
                    views INTEGER,
                    reach INTEGER,
                    reactions INTEGER,
                    comments INTEGER,
                    shares INTEGER,
                    watch_time_sec REAL,
                    completion_rate REAL,
                    followers_gained INTEGER,
                    publish_status TEXT,
                    topic TEXT,
                    time_slot TEXT,
                    title_style TEXT,
                    opening_hook TEXT,
                    hashtags TEXT,
                    palette TEXT,
                    background_video TEXT,
                    content_style TEXT,
                    question_type TEXT,
                    age_bucket TEXT,
                    engagement_rate REAL,
                    synced_at TEXT NOT NULL,
                    raw_json TEXT
                );
                CREATE INDEX IF NOT EXISTS idx_reels_profile_pub
                    ON reels_metrics(profile_id, published_at);

                CREATE TABLE IF NOT EXISTS unsupported_metrics (
                    metric_name TEXT PRIMARY KEY,
                    error_code TEXT,
                    error_message TEXT,
                    detected_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS sync_runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    started_at TEXT NOT NULL,
                    finished_at TEXT,
                    days_window INTEGER NOT NULL,
                    pages_synced INTEGER DEFAULT 0,
                    reels_upserted INTEGER DEFAULT 0,
                    status TEXT NOT NULL,
                    notes TEXT
                );
                """
            )

    def get_unsupported_metrics(self) -> set:
        with self._connect() as con:
            rows = con.execute("SELECT metric_name FROM unsupported_metrics").fetchall()
            return {r["metric_name"] for r in rows}

    def mark_unsupported_metric(self, metric_name: str, error_code: str, error_message: str) -> None:
        now_iso = datetime.now(VN_TZ).isoformat(timespec="seconds")
        with self._connect() as con:
            con.execute(
                """
                INSERT INTO unsupported_metrics(metric_name, error_code, error_message, detected_at)
                VALUES(?, ?, ?, ?)
                ON CONFLICT(metric_name) DO UPDATE SET
                    error_code=excluded.error_code,
                    error_message=excluded.error_message,
                    detected_at=excluded.detected_at
                """,
                (metric_name, str(error_code), error_message[:500], now_iso),
            )

    def sync_historical(self, days: int = 30, profile_ids: Optional[List[str]] = None) -> Dict[str, Any]:
        """Thu thập dữ liệu lịch sử 7, 30 hoặc 90 ngày cho các Fanpage đã xác minh."""
        if days not in (7, 30, 90):
            days = max(1, min(90, int(days)))
        started_at = datetime.now(VN_TZ).isoformat(timespec="seconds")
        since_dt = datetime.now(timezone.utc) - timedelta(days=days)
        since_ts = int(since_dt.timestamp())

        profiles = self.conn_mgr.load_profiles().get("fanpages", {})
        targets = profile_ids or list(profiles.keys())

        pages_synced = 0
        reels_upserted = 0
        errors: List[str] = []

        for pid in targets:
            prof = profiles.get(pid)
            if not prof:
                continue
            page_id = str(prof.get("page_id") or "").strip()
            page_token = self.conn_mgr.get_page_token(pid)
            if not page_id or not page_token:
                errors.append(f"{pid}: Chưa có Page ID hoặc Page Token.")
                continue

            try:
                count = self._sync_single_page(pid, page_id, page_token, since_ts)
                pages_synced += 1
                reels_upserted += count
            except Exception as e:
                errors.append(f"{pid}: {e}")

        finished_at = datetime.now(VN_TZ).isoformat(timespec="seconds")
        status = "ok" if not errors else ("partial" if pages_synced > 0 else "error")
        with self._connect() as con:
            con.execute(
                """
                INSERT INTO sync_runs(started_at, finished_at, days_window, pages_synced, reels_upserted, status, notes)
                VALUES(?, ?, ?, ?, ?, ?, ?)
                """,
                (started_at, finished_at, days, pages_synced, reels_upserted, status, "; ".join(errors) if errors else None),
            )

        return {
            "ok": pages_synced > 0 or not errors,
            "status": status,
            "days": days,
            "pages_synced": pages_synced,
            "reels_upserted": reels_upserted,
            "errors": errors,
            "synced_at": finished_at,
        }

    def _sync_single_page(self, profile_id: str, page_id: str, page_token: str, since_ts: int) -> int:
        base = self.conn_mgr.graph_base
        url = f"{base}/{page_id}/video_reels"
        params: Optional[Dict[str, Any]] = {
            "fields": "id,description,created_time,length,status,permalink_url,views",
            "since": since_ts,
            "limit": 50,
            "access_token": page_token,
        }
        items: List[Dict[str, Any]] = []
        while url:
            resp = self.session.get(url, params=params, timeout=25)
            data = resp.json()
            if resp.status_code != 200:
                err_msg = data.get("error", {}).get("message", resp.text)
                raise RuntimeError(f"Graph API {resp.status_code}: {err_msg}")
            items.extend(data.get("data", []))
            url = data.get("paging", {}).get("next")
            params = None

        upserted = 0
        for v in items:
            vid = str(v.get("id") or "")
            if not vid:
                continue
            insights = self._fetch_video_insights(vid, page_token)
            self._upsert_reel(profile_id, page_id, v, insights)
            upserted += 1
        return upserted

    def _fetch_video_insights(self, video_id: str, page_token: str) -> Dict[str, Any]:
        """Lấy insights cho từng video, tự động lọc bỏ metric không còn được hỗ trợ."""
        unsupported = self.get_unsupported_metrics()
        metrics_to_try = [m for m in CANDIDATE_VIDEO_INSIGHTS if m not in unsupported]
        result: Dict[str, Any] = {}
        if not metrics_to_try:
            return result

        base = self.conn_mgr.graph_base
        resp = self.session.get(
            f"{base}/{video_id}/video_insights",
            params={"metric": ",".join(metrics_to_try), "access_token": page_token},
            timeout=20,
        )
        data = resp.json()
        if resp.status_code == 200:
            for row in data.get("data", []):
                name = row.get("name")
                vals = row.get("values") or []
                val = vals[0].get("value") if vals else None
                if name:
                    result[name] = val
            return result

        # Nếu gọi gộp thất bại (vd có 1 metric deprecated), dò từng metric để tự động đánh dấu
        err_obj = data.get("error", {})
        if err_obj.get("code") in (100, 12, 3001):
            for m in metrics_to_try:
                r1 = self.session.get(
                    f"{base}/{video_id}/video_insights",
                    params={"metric": m, "access_token": page_token},
                    timeout=15,
                )
                d1 = r1.json()
                if r1.status_code == 200:
                    for row in d1.get("data", []):
                        vals = row.get("values") or []
                        result[m] = vals[0].get("value") if vals else None
                else:
                    e1 = d1.get("error", {})
                    if e1.get("code") in (100, 12, 3001):
                        self.mark_unsupported_metric(m, str(e1.get("code")), e1.get("message", ""))
        return result

    def _upsert_reel(
        self,
        profile_id: str,
        page_id: str,
        video_obj: Dict[str, Any],
        insights: Dict[str, Any],
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        meta = metadata or {}
        vid = str(video_obj.get("id"))
        caption = video_obj.get("description")
        pub = video_obj.get("created_time")
        dur = video_obj.get("length")

        views = video_obj.get("views")
        if views is None:
            views = insights.get("blue_reels_play_count") or insights.get("plays") or insights.get("post_video_views")

        reach = insights.get("post_impressions_unique")
        followers_gained = insights.get("post_video_followers_gained")
        watch_ms = insights.get("post_video_avg_time_watched")
        watch_sec = round(float(watch_ms) / 1000.0, 2) if isinstance(watch_ms, (int, float)) else None

        completion_rate = None
        if watch_sec is not None and isinstance(dur, (int, float)) and dur > 0:
            completion_rate = round(min(1.0, watch_sec / float(dur)), 4)

        social = insights.get("post_video_social_actions")
        reactions = social.get("like") if isinstance(social, dict) else meta.get("reactions")
        comments = social.get("comment") if isinstance(social, dict) else meta.get("comments")
        shares = social.get("share") if isinstance(social, dict) else meta.get("shares")

        # Chuẩn hóa tỷ lệ tương tác theo reach (hoặc views nếu reach chưa có)
        eng_rate = None
        denom = reach if isinstance(reach, (int, float)) and reach > 0 else (
            views if isinstance(views, (int, float)) and views > 0 else None
        )
        if denom is not None and any(x is not None for x in (reactions, comments, shares)):
            total_eng = (reactions or 0) + (comments or 0) + (shares or 0)
            eng_rate = round(total_eng / float(denom), 6)

        time_slot = meta.get("time_slot")
        if not time_slot and pub:
            try:
                dt = datetime.fromisoformat(pub.replace("Z", "+00:00")).astimezone(VN_TZ)
                time_slot = dt.strftime("%H:%M")
            except Exception:
                time_slot = None

        status_obj = video_obj.get("status")
        pub_status = status_obj.get("video_status") if isinstance(status_obj, dict) else (
            str(status_obj) if status_obj is not None else None
        )

        now_iso = datetime.now(VN_TZ).isoformat(timespec="seconds")
        age_bucket = _age_bucket(pub)

        with self._connect() as con:
            con.execute(
                """
                INSERT INTO reels_metrics(
                    reel_id, profile_id, page_id, post_id, caption, published_at, duration_sec,
                    views, reach, reactions, comments, shares, watch_time_sec, completion_rate,
                    followers_gained, publish_status, topic, time_slot, title_style, opening_hook,
                    hashtags, palette, background_video, content_style, question_type,
                    age_bucket, engagement_rate, synced_at, raw_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(reel_id) DO UPDATE SET
                    caption=COALESCE(excluded.caption, reels_metrics.caption),
                    views=excluded.views,
                    reach=excluded.reach,
                    reactions=excluded.reactions,
                    comments=excluded.comments,
                    shares=excluded.shares,
                    watch_time_sec=excluded.watch_time_sec,
                    completion_rate=excluded.completion_rate,
                    followers_gained=excluded.followers_gained,
                    publish_status=excluded.publish_status,
                    age_bucket=excluded.age_bucket,
                    engagement_rate=excluded.engagement_rate,
                    synced_at=excluded.synced_at,
                    raw_json=excluded.raw_json
                """,
                (
                    vid, profile_id, page_id, meta.get("post_id"), caption, pub, dur,
                    views, reach, reactions, comments, shares, watch_sec, completion_rate,
                    followers_gained, pub_status, meta.get("topic"), time_slot,
                    meta.get("title_style"), meta.get("opening_hook"),
                    json.dumps(meta.get("hashtags"), ensure_ascii=False) if meta.get("hashtags") else None,
                    meta.get("palette"), meta.get("background_video"),
                    meta.get("content_style"), meta.get("question_type"),
                    age_bucket, eng_rate, now_iso,
                    json.dumps({"video": video_obj, "insights": insights}, ensure_ascii=False),
                ),
            )

    def ingest_local_record(self, record: Dict[str, Any]) -> None:
        """Nạp bản ghi từ dữ liệu thật đã xuất bản (dùng cho đồng bộ metadata sản xuất hoặc kiểm thử)."""
        video_obj = {
            "id": record["reel_id"],
            "description": record.get("caption"),
            "created_time": record.get("published_at"),
            "length": record.get("duration_sec"),
            "views": record.get("views"),
            "status": {"video_status": record.get("publish_status", "ready")},
        }
        insights = {
            "post_impressions_unique": record.get("reach"),
            "post_video_followers_gained": record.get("followers_gained"),
            "post_video_avg_time_watched": (
                record["watch_time_sec"] * 1000.0 if record.get("watch_time_sec") is not None else None
            ),
            "post_video_social_actions": (
                {
                    "like": record.get("reactions"),
                    "comment": record.get("comments"),
                    "share": record.get("shares"),
                }
                if any(record.get(k) is not None for k in ("reactions", "comments", "shares"))
                else None
            ),
        }
        self._upsert_reel(
            record["profile_id"],
            record.get("page_id", ""),
            video_obj,
            insights,
            metadata=record,
        )

    def analyze_by_dimension(
        self,
        dimension: str,
        profile_id: Optional[str] = None,
        age_bucket: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Phân tích hiệu suất theo chiều dữ liệu cho phép, chỉ so sánh trong cùng age_bucket nếu được chỉ định.
        """
        allowed = {
            "profile_id", "topic", "time_slot", "title_style", "palette",
            "background_video", "content_style", "question_type", "age_bucket",
        }
        if dimension not in allowed:
            raise ValueError(f"Dimension không hợp lệ: {dimension}")

        where = [f"{dimension} IS NOT NULL"]
        params: List[Any] = []
        if profile_id:
            where.append("profile_id = ?")
            params.append(profile_id)
        if age_bucket:
            where.append("age_bucket = ?")
            params.append(age_bucket)

        sql = f"""
            SELECT
                {dimension} AS key_value,
                COUNT(*) AS reel_count,
                AVG(views) AS avg_views,
                AVG(reach) AS avg_reach,
                AVG(engagement_rate) AS avg_engagement_rate,
                AVG(completion_rate) AS avg_completion_rate,
                SUM(COALESCE(shares, 0)) AS total_shares,
                SUM(COALESCE(comments, 0)) AS total_comments
            FROM reels_metrics
            WHERE {' AND '.join(where)}
            GROUP BY {dimension}
            ORDER BY avg_engagement_rate DESC NULLS LAST, avg_views DESC NULLS LAST
        """
        with self._connect() as con:
            rows = con.execute(sql, params).fetchall()
            return [dict(r) for r in rows]

    def get_summary_by_page(self, days: int = 30) -> Dict[str, Any]:
        since_iso = (datetime.now(VN_TZ) - timedelta(days=days)).isoformat(timespec="seconds")
        with self._connect() as con:
            rows = con.execute(
                """
                SELECT
                    profile_id,
                    COUNT(*) AS total_reels,
                    SUM(views) AS total_views,
                    SUM(reach) AS total_reach,
                    SUM(reactions) AS total_reactions,
                    SUM(comments) AS total_comments,
                    SUM(shares) AS total_shares,
                    AVG(completion_rate) AS avg_completion_rate,
                    AVG(engagement_rate) AS avg_engagement_rate
                FROM reels_metrics
                WHERE published_at >= ? OR published_at IS NULL
                GROUP BY profile_id
                """,
                (since_iso,),
            ).fetchall()
            last_sync = con.execute(
                "SELECT finished_at, status FROM sync_runs ORDER BY id DESC LIMIT 1"
            ).fetchone()
            unsupported = [
                r["metric_name"]
                for r in con.execute("SELECT metric_name FROM unsupported_metrics").fetchall()
            ]
        return {
            "days": days,
            "last_sync_at": last_sync["finished_at"] if last_sync else None,
            "last_sync_status": last_sync["status"] if last_sync else "never",
            "unsupported_metrics": unsupported,
            "pages": {r["profile_id"]: dict(r) for r in rows},
        }
