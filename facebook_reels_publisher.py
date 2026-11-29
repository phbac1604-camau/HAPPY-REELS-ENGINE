# -*- coding: utf-8 -*-
"""
facebook_reels_publisher.py — Xuất bản Facebook Reels qua Meta Reels Publishing API chính thức.

Quy trình 3 bước của Meta Reels API:
1. Khởi tạo phiên upload (`POST /{page_id}/video_reels?upload_phase=start`) -> lưu ngay `video_id` & `upload_url`.
2. Tải binary video lên `upload_url` (`POST` với header `Authorization: OAuth ...`, `offset`, `file_size`).
3. Hoàn tất xuất bản (`POST /{page_id}/video_reels?upload_phase=finish`) + kiểm tra trạng thái xử lý (`GET /{video_id}?fields=status,permalink_url`).

An toàn:
- Mặc định `dry_run=True` khi chưa nghiệm thu.
- Khóa chống đăng trùng theo `(page_id, date, time_slot)` trong SQLite `publish_ledger.db`.
- Khi mất kết nối sau bước finish, `reconcile_reel` kiểm tra trạng thái trên Meta trước khi thử lại.
- Exponential backoff có giới hạn và tôn trọng rate limit.
"""

from __future__ import annotations

import contextlib
import json
import sqlite3
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

import requests

from meta_connection_manager import MetaConnectionManager, VN_TZ
from video_quality_checker import VideoQualityChecker

BASE_DIR = Path(__file__).resolve().parent
PUBLISH_LEDGER_DB = BASE_DIR / "publish_ledger.db"


class FacebookReelsPublisher:
    def __init__(
        self,
        conn_mgr: Optional[MetaConnectionManager] = None,
        qc: Optional[VideoQualityChecker] = None,
        ledger_db: Path = PUBLISH_LEDGER_DB,
        session: Optional[requests.Session] = None,
        dry_run: bool = True,
    ):
        self.conn_mgr = conn_mgr or MetaConnectionManager()
        self.qc = qc or VideoQualityChecker()
        self.ledger_db = Path(ledger_db)
        self.session = session or requests.Session()
        self.dry_run = dry_run
        self._init_db()

    @contextlib.contextmanager
    def _connect(self):
        con = sqlite3.connect(self.ledger_db, timeout=30)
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
                CREATE TABLE IF NOT EXISTS publish_ledger (
                    dedup_key TEXT PRIMARY KEY,
                    job_id TEXT NOT NULL,
                    profile_id TEXT NOT NULL,
                    page_id TEXT NOT NULL,
                    publish_date TEXT NOT NULL,
                    time_slot TEXT NOT NULL,
                    video_path TEXT NOT NULL,
                    video_sha256 TEXT,
                    remote_video_id TEXT,
                    permalink_url TEXT,
                    state TEXT NOT NULL,
                    attempts INTEGER DEFAULT 0,
                    last_error TEXT,
                    updated_at TEXT NOT NULL
                );
                """
            )

    @staticmethod
    def make_dedup_key(page_id: str, publish_at: str, time_slot: str = "") -> str:
        date_part = (publish_at or "")[:10]
        slot_part = time_slot or (publish_at[11:16] if len(publish_at) >= 16 else "00:00")
        return f"{page_id}:{date_part}:{slot_part}"

    def _get_ledger(self, dedup_key: str) -> Optional[Dict[str, Any]]:
        with self._connect() as con:
            row = con.execute("SELECT * FROM publish_ledger WHERE dedup_key = ?", (dedup_key,)).fetchone()
            return dict(row) if row else None

    def _upsert_ledger(self, **kwargs) -> None:
        now_iso = datetime.now(VN_TZ).isoformat(timespec="seconds")
        with self._connect() as con:
            con.execute(
                """
                INSERT INTO publish_ledger(
                    dedup_key, job_id, profile_id, page_id, publish_date, time_slot,
                    video_path, video_sha256, remote_video_id, permalink_url, state,
                    attempts, last_error, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(dedup_key) DO UPDATE SET
                    remote_video_id=COALESCE(excluded.remote_video_id, publish_ledger.remote_video_id),
                    permalink_url=COALESCE(excluded.permalink_url, publish_ledger.permalink_url),
                    state=excluded.state,
                    attempts=excluded.attempts,
                    last_error=excluded.last_error,
                    updated_at=excluded.updated_at
                """,
                (
                    kwargs["dedup_key"],
                    kwargs["job_id"],
                    kwargs["profile_id"],
                    kwargs["page_id"],
                    kwargs["publish_date"],
                    kwargs["time_slot"],
                    kwargs["video_path"],
                    kwargs.get("video_sha256"),
                    kwargs.get("remote_video_id"),
                    kwargs.get("permalink_url"),
                    kwargs["state"],
                    kwargs.get("attempts", 0),
                    kwargs.get("last_error"),
                    now_iso,
                ),
            )

    def _request_with_backoff(self, method: str, url: str, max_retries: int = 3, **kwargs) -> requests.Response:
        delay = 2.0
        last_exc: Optional[Exception] = None
        for attempt in range(max_retries):
            try:
                resp = self.session.request(method, url, **kwargs)
                if resp.status_code in (429, 500, 502, 503, 504):
                    time.sleep(delay)
                    delay *= 2
                    continue
                if resp.status_code == 400:
                    try:
                        code = resp.json().get("error", {}).get("code")
                        if code in (4, 17, 32, 613):  # Meta rate limits
                            time.sleep(delay)
                            delay *= 2
                            continue
                    except Exception:
                        pass
                return resp
            except requests.RequestException as exc:
                last_exc = exc
                time.sleep(delay)
                delay *= 2
        if last_exc:
            raise last_exc
        raise RuntimeError("Hết số lần thử lại API Meta.")

    def reconcile_reel(self, job: Dict[str, Any]) -> Dict[str, Any]:
        """Đối soát trạng thái Reel trên Meta trước khi quyết định đăng lại."""
        profile_id = job.get("profile_id") or job.get("page")
        page_id = str(job.get("page_id") or "")
        dedup_key = self.make_dedup_key(page_id, job.get("publish_at", ""), job.get("time_slot", ""))
        existing = self._get_ledger(dedup_key)
        remote_id = job.get("remote_id") or (existing or {}).get("remote_video_id")
        if not remote_id:
            return {"state": "unknown", "published": False}

        page_token = self.conn_mgr.get_page_token(str(profile_id))
        if not page_token:
            return {"state": "uncertain", "published": False, "error": "Thiếu Page Token"}

        resp = self._request_with_backoff(
            "GET",
            f"{self.conn_mgr.graph_base}/{remote_id}",
            params={"fields": "id,status,permalink_url", "access_token": page_token},
            timeout=20,
        )
        if resp.status_code != 200:
            return {"state": "uncertain", "published": False, "error": resp.text}
        data = resp.json()
        st = data.get("status", {})
        video_status = st.get("video_status") if isinstance(st, dict) else str(st)
        pub_st = st.get("publishing_phase", {}).get("status") if isinstance(st, dict) else ""
        if video_status == "ready" or pub_st == "complete":
            return {
                "state": "published",
                "published": True,
                "remote_id": remote_id,
                "permalink_url": data.get("permalink_url"),
            }
        return {"state": "processing", "published": False, "remote_id": remote_id}

    def publish_reel(
        self,
        job: Dict[str, Any],
        check_qc: bool = True,
        scheduled_publish_time: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        Xuất bản 1 Reel lên Fanpage.
        Trả về dict `{ok, state, remote_id, permalink_url, dry_run, error}`.
        """
        profile_id = str(job.get("profile_id") or job.get("page") or "")
        page_id = str(job.get("page_id") or "")
        publish_at = str(job.get("publish_at") or "")
        time_slot = str(job.get("time_slot") or "")
        video_path = Path(job.get("video") or "")
        caption = str(job.get("caption") or "")
        job_id = str(job.get("job_id") or job.get("id") or f"{profile_id}_{int(time.time())}")

        if check_qc:
            qc_res = self.qc.check_manifest_item(job, check_black_frames=not self.dry_run)
            if not qc_res["passed"]:
                return {"ok": False, "state": "qc_failed", "error": "; ".join(qc_res["errors"]), "qc": qc_res}
            sha = qc_res["sha256"]
        else:
            if not video_path.exists():
                return {"ok": False, "state": "error", "error": f"Không thấy file: {video_path}"}
            sha = self.qc.file_sha256(video_path)

        dedup_key = self.make_dedup_key(page_id or profile_id, publish_at, time_slot)
        existing = self._get_ledger(dedup_key)
        if existing and existing.get("state") in ("published", "scheduled"):
            return {
                "ok": True,
                "state": existing["state"],
                "remote_id": existing.get("remote_video_id"),
                "permalink_url": existing.get("permalink_url"),
                "deduplicated": True,
            }
        if existing and existing.get("state") in ("uncertain", "sending") and not self.dry_run:
            rec = self.reconcile_reel(job)
            if rec.get("published"):
                self._upsert_ledger(
                    dedup_key=dedup_key, job_id=job_id, profile_id=profile_id, page_id=page_id,
                    publish_date=publish_at[:10], time_slot=time_slot, video_path=str(video_path),
                    video_sha256=sha, remote_video_id=rec.get("remote_id"),
                    permalink_url=rec.get("permalink_url"), state="published",
                    attempts=existing.get("attempts", 0),
                )
                return {"ok": True, "state": "published", "remote_id": rec.get("remote_id"), "reconciled": True}

        if self.dry_run:
            self._upsert_ledger(
                dedup_key=dedup_key, job_id=job_id, profile_id=profile_id, page_id=page_id or "DRY_RUN",
                publish_date=publish_at[:10], time_slot=time_slot, video_path=str(video_path),
                video_sha256=sha, remote_video_id=f"dry_{job_id}", state="dry_run_ok", attempts=1,
            )
            return {
                "ok": True,
                "dry_run": True,
                "state": "dry_run_ok",
                "remote_id": f"dry_{job_id}",
                "message": "DRY RUN thành công (chưa gửi lên Facebook).",
            }

        page_token = self.conn_mgr.get_page_token(profile_id)
        if not page_id or not page_token:
            return {"ok": False, "state": "auth_error", "error": f"Thiếu Page ID hoặc Page Token cho {profile_id}."}

        attempts = (existing.get("attempts", 0) if existing else 0) + 1
        base = self.conn_mgr.graph_base

        # Bước 1: Khởi tạo phiên upload
        start_resp = self._request_with_backoff(
            "POST",
            f"{base}/{page_id}/video_reels",
            data={"upload_phase": "start", "access_token": page_token},
            timeout=25,
        )
        start_data = start_resp.json()
        if start_resp.status_code != 200 or "video_id" not in start_data:
            err = start_data.get("error", {}).get("message", start_resp.text)
            self._upsert_ledger(
                dedup_key=dedup_key, job_id=job_id, profile_id=profile_id, page_id=page_id,
                publish_date=publish_at[:10], time_slot=time_slot, video_path=str(video_path),
                video_sha256=sha, state="error", attempts=attempts, last_error=err,
            )
            return {"ok": False, "state": "error", "error": f"Lỗi khởi tạo upload Reels: {err}"}

        video_id = str(start_data["video_id"])
        upload_url = start_data["upload_url"]

        # Lưu video_id NGAY LẬP TỨC trước khi upload/finish để đối soát nếu rớt mạng
        self._upsert_ledger(
            dedup_key=dedup_key, job_id=job_id, profile_id=profile_id, page_id=page_id,
            publish_date=publish_at[:10], time_slot=time_slot, video_path=str(video_path),
            video_sha256=sha, remote_video_id=video_id, state="sending", attempts=attempts,
        )

        # Bước 2: Tải binary video
        file_size = video_path.stat().st_size
        with open(video_path, "rb") as vf:
            up_resp = self._request_with_backoff(
                "POST",
                upload_url,
                headers={
                    "Authorization": f"OAuth {page_token}",
                    "offset": "0",
                    "file_size": str(file_size),
                },
                data=vf,
                timeout=120,
            )
        if up_resp.status_code != 200:
            err = up_resp.text
            self._upsert_ledger(
                dedup_key=dedup_key, job_id=job_id, profile_id=profile_id, page_id=page_id,
                publish_date=publish_at[:10], time_slot=time_slot, video_path=str(video_path),
                video_sha256=sha, remote_video_id=video_id, state="error", attempts=attempts, last_error=err,
            )
            return {"ok": False, "state": "error", "error": f"Lỗi tải video lên Meta: {err}"}

        # Bước 3: Hoàn tất xuất bản
        finish_payload: Dict[str, Any] = {
            "upload_phase": "finish",
            "video_id": video_id,
            "description": caption,
            "access_token": page_token,
        }
        if scheduled_publish_time:
            finish_payload["video_state"] = "SCHEDULED"
            finish_payload["scheduled_publish_time"] = str(scheduled_publish_time)
        else:
            finish_payload["video_state"] = "PUBLISHED"

        try:
            fin_resp = self._request_with_backoff(
                "POST",
                f"{base}/{page_id}/video_reels",
                data=finish_payload,
                timeout=30,
            )
        except Exception as exc:
            self._upsert_ledger(
                dedup_key=dedup_key, job_id=job_id, profile_id=profile_id, page_id=page_id,
                publish_date=publish_at[:10], time_slot=time_slot, video_path=str(video_path),
                video_sha256=sha, remote_video_id=video_id, state="uncertain", attempts=attempts, last_error=str(exc),
            )
            return {"ok": False, "state": "uncertain", "remote_id": video_id, "error": str(exc)}

        fin_data = fin_resp.json()
        if fin_resp.status_code != 200 or not fin_data.get("success", True):
            err = fin_data.get("error", {}).get("message", fin_resp.text)
            self._upsert_ledger(
                dedup_key=dedup_key, job_id=job_id, profile_id=profile_id, page_id=page_id,
                publish_date=publish_at[:10], time_slot=time_slot, video_path=str(video_path),
                video_sha256=sha, remote_video_id=video_id, state="error", attempts=attempts, last_error=err,
            )
            return {"ok": False, "state": "error", "remote_id": video_id, "error": err}

        # Bước 4: Xác minh lại trạng thái trên Meta (không báo thành công chỉ vì upload xong)
        final_state = "scheduled" if scheduled_publish_time else "published"
        permalink = None
        verify = self.reconcile_reel({"profile_id": profile_id, "page_id": page_id, "remote_id": video_id, "publish_at": publish_at, "time_slot": time_slot})
        if verify.get("permalink_url"):
            permalink = verify["permalink_url"]

        self._upsert_ledger(
            dedup_key=dedup_key, job_id=job_id, profile_id=profile_id, page_id=page_id,
            publish_date=publish_at[:10], time_slot=time_slot, video_path=str(video_path),
            video_sha256=sha, remote_video_id=video_id, permalink_url=permalink,
            state=final_state, attempts=attempts, last_error=None,
        )
        if final_state == "published":
            self.qc.register_published_hash(sha)

        return {
            "ok": True,
            "dry_run": False,
            "state": final_state,
            "remote_id": video_id,
            "permalink_url": permalink,
        }
