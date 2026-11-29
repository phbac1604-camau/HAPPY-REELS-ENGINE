# -*- coding: utf-8 -*-
"""
meta_connection_manager.py — Quản lý kết nối Facebook Login & Meta Graph API chính thức.

Tuân thủ nguyên tắc:
- Chỉ sử dụng OAuth 2.0 chính thức của Meta và Graph API.
- Không lưu mật khẩu Facebook, không lấy cookie, không vượt CAPTCHA/2FA.
- Không nhúng App Secret hoặc Access Token vào mã nguồn.
- Lưu token trong Windows Credential Manager (qua security_vault).
"""

from __future__ import annotations

import hashlib
import http.server
import json
import os
import secrets
import threading
import time
import unicodedata
import urllib.parse
import webbrowser
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import requests

import security_vault as vault

BASE_DIR = Path(__file__).resolve().parent
PROFILES_FILE = BASE_DIR / "fanpage_profiles.json"
CONNECTION_STATE_FILE = BASE_DIR / "meta_connection_state.json"
SCHEDULER_CONFIG_FILE = BASE_DIR / "scheduler_config.json"

DEFAULT_GRAPH_VERSION = os.environ.get("META_GRAPH_VERSION", "v21.0")
DEFAULT_REDIRECT_URI = os.environ.get("META_REDIRECT_URI", "http://localhost:8765/callback")

REQUIRED_SCOPES = [
    "pages_show_list",
    "pages_read_engagement",
    "pages_read_user_content",
    "pages_manage_posts",
    "pages_manage_engagement",
    "read_insights",
]

VN_TZ = timezone(timedelta(hours=7))


def _now_iso() -> str:
    return datetime.now(VN_TZ).isoformat(timespec="seconds")


def _norm_text(s: str) -> str:
    s = (s or "").replace("Đ", "D").replace("đ", "d")
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    return "".join(ch for ch in s.lower() if ch.isalnum())


class _OAuthCallbackHandler(http.server.BaseHTTPRequestHandler):
    code: Optional[str] = None
    state: Optional[str] = None
    error: Optional[str] = None
    error_description: Optional[str] = None
    done_event: Optional[threading.Event] = None

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path != "/callback":
            self.send_response(404)
            self.end_headers()
            return
        qs = urllib.parse.parse_qs(parsed.query)
        type(self).code = (qs.get("code") or [None])[0]
        type(self).state = (qs.get("state") or [None])[0]
        type(self).error = (qs.get("error") or [None])[0]
        type(self).error_description = (qs.get("error_description") or [None])[0]

        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        if type(self).code and not type(self).error:
            html = (
                "<!DOCTYPE html><html><head><meta charset='utf-8'>"
                "<title>Kết nối Facebook thành công</title></head>"
                "<body style='font-family:sans-serif;text-align:center;padding:40px;'>"
                "<h2>✅ Đã nhận ủy quyền từ Facebook!</h2>"
                "<p>Bạn có thể đóng tab trình duyệt này và quay lại Happy Reels AI Studio.</p>"
                "</body></html>"
            )
        else:
            err = type(self).error_description or type(self).error or "Không rõ lỗi"
            html = (
                "<!DOCTYPE html><html><head><meta charset='utf-8'>"
                "<title>Kết nối Facebook thất bại</title></head>"
                "<body style='font-family:sans-serif;text-align:center;padding:40px;'>"
                f"<h2>❌ Xác thực chưa hoàn tất</h2><p>{err}</p>"
                "</body></html>"
            )
        self.wfile.write(html.encode("utf-8"))
        if type(self).done_event is not None:
            type(self).done_event.set()

    def log_message(self, format, *args):
        return


class MetaConnectionManager:
    """Quản lý kết nối OAuth 2.0 Meta Graph API và đối chiếu 6 Fanpage."""

    def __init__(
        self,
        profiles_path: Path = PROFILES_FILE,
        state_path: Path = CONNECTION_STATE_FILE,
        graph_version: str = DEFAULT_GRAPH_VERSION,
        session: Optional[requests.Session] = None,
    ):
        self.profiles_path = Path(profiles_path)
        self.state_path = Path(state_path)
        self.graph_version = graph_version
        self.session = session or requests.Session()
        self.state: Dict[str, Any] = self._load_state()

    @property
    def graph_base(self) -> str:
        return f"https://graph.facebook.com/{self.graph_version}"

    def _load_state(self) -> Dict[str, Any]:
        if self.state_path.exists():
            try:
                data = json.loads(self.state_path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    return data
            except Exception:
                pass
        return {
            "connected": False,
            "connected_at": None,
            "user_id": None,
            "user_name": None,
            "token_expires_at": None,
            "granted_scopes": [],
            "missing_scopes": [],
            "pages": {},
            "unmatched_pages": [],
            "last_verified_at": None,
            "last_error": None,
        }

    def _save_state(self) -> None:
        self.state_path.write_text(
            json.dumps(self.state, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def load_profiles(self) -> Dict[str, Any]:
        if not self.profiles_path.exists():
            return {"fanpages": {}}
        return json.loads(self.profiles_path.read_text(encoding="utf-8"))

    def save_profiles(self, profiles: Dict[str, Any]) -> None:
        self.profiles_path.write_text(
            json.dumps(profiles, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def get_app_credentials(self) -> Tuple[str, str]:
        app_id = vault.get_secret("META_APP_ID", "")
        app_secret = vault.get_secret("META_APP_SECRET", "")
        return app_id, app_secret

    def save_app_credentials(self, app_id: str, app_secret: str) -> bool:
        ok1 = vault.set_secret("META_APP_ID", app_id)
        ok2 = vault.set_secret("META_APP_SECRET", app_secret)
        return ok1 and ok2

    def build_oauth_url(
        self,
        app_id: str,
        redirect_uri: str = DEFAULT_REDIRECT_URI,
        scopes: Optional[List[str]] = None,
        state_token: Optional[str] = None,
    ) -> Tuple[str, str]:
        """Tạo URL đăng nhập Facebook OAuth 2.0 chính thức."""
        st = state_token or secrets.token_urlsafe(24)
        sc = ",".join(scopes or REQUIRED_SCOPES)
        params = urllib.parse.urlencode(
            {
                "client_id": app_id,
                "redirect_uri": redirect_uri,
                "state": st,
                "scope": sc,
                "response_type": "code",
                "auth_type": "rerequest",
            }
        )
        url = f"https://www.facebook.com/{self.graph_version}/dialog/oauth?{params}"
        return url, st

    def start_oauth_login(
        self,
        redirect_uri: str = DEFAULT_REDIRECT_URI,
        timeout_sec: int = 180,
        open_browser: bool = True,
        on_url_ready: Optional[Callable[[str], None]] = None,
    ) -> Dict[str, Any]:
        """
        Mở trang xác thực Facebook chính thức, lắng nghe callback localhost,
        đổi code lấy User Token -> đổi Long-Lived Token -> đồng bộ 6 Fanpage.
        """
        app_id, app_secret = self.get_app_credentials()
        if not app_id or not app_secret:
            return {
                "ok": False,
                "error": "Thiếu META_APP_ID hoặc META_APP_SECRET. Vui lòng cấu hình trong Cài đặt hoặc Windows Credential Manager.",
            }

        parsed = urllib.parse.urlparse(redirect_uri)
        host = parsed.hostname or "localhost"
        port = parsed.port or 8765

        auth_url, expected_state = self.build_oauth_url(app_id, redirect_uri=redirect_uri)
        done_event = threading.Event()
        _OAuthCallbackHandler.code = None
        _OAuthCallbackHandler.state = None
        _OAuthCallbackHandler.error = None
        _OAuthCallbackHandler.error_description = None
        _OAuthCallbackHandler.done_event = done_event

        server = http.server.HTTPServer((host, port), _OAuthCallbackHandler)
        srv_thread = threading.Thread(target=server.serve_forever, daemon=True)
        srv_thread.start()

        try:
            if on_url_ready:
                on_url_ready(auth_url)
            if open_browser:
                webbrowser.open(auth_url)
            if not done_event.wait(timeout=timeout_sec):
                return {"ok": False, "error": "Hết thời gian chờ đăng nhập Facebook."}
        finally:
            server.shutdown()
            server.server_close()

        if _OAuthCallbackHandler.error:
            return {
                "ok": False,
                "error": f"Facebook từ chối cấp quyền: {_OAuthCallbackHandler.error_description or _OAuthCallbackHandler.error}",
            }
        if _OAuthCallbackHandler.state != expected_state:
            return {"ok": False, "error": "Sai mã CSRF state trong phản hồi OAuth."}
        if not _OAuthCallbackHandler.code:
            return {"ok": False, "error": "Không nhận được authorization code từ Facebook."}

        return self.complete_oauth_with_code(
            code=_OAuthCallbackHandler.code,
            redirect_uri=redirect_uri,
        )

    def complete_oauth_with_code(
        self,
        code: str,
        redirect_uri: str = DEFAULT_REDIRECT_URI,
    ) -> Dict[str, Any]:
        """Đổi OAuth code lấy access token, nâng cấp long-lived token và xác minh 6 Fanpage."""
        app_id, app_secret = self.get_app_credentials()
        if not app_id or not app_secret:
            return {"ok": False, "error": "Thiếu META_APP_ID hoặc META_APP_SECRET."}

        resp = self.session.get(
            f"{self.graph_base}/oauth/access_token",
            params={
                "client_id": app_id,
                "redirect_uri": redirect_uri,
                "client_secret": app_secret,
                "code": code,
            },
            timeout=25,
        )
        data = resp.json()
        if resp.status_code != 200 or "access_token" not in data:
            err = data.get("error", {}).get("message", resp.text)
            self.state["last_error"] = err
            self._save_state()
            return {"ok": False, "error": f"Lỗi đổi OAuth code: {err}"}

        short_token = data["access_token"]
        expires_in = data.get("expires_in")

        # Đổi sang Long-Lived User Token (~60 ngày)
        ll_resp = self.session.get(
            f"{self.graph_base}/oauth/access_token",
            params={
                "grant_type": "fb_exchange_token",
                "client_id": app_id,
                "client_secret": app_secret,
                "fb_exchange_token": short_token,
            },
            timeout=25,
        )
        user_token = short_token
        if ll_resp.status_code == 200 and "access_token" in ll_resp.json():
            ll_data = ll_resp.json()
            user_token = ll_data["access_token"]
            expires_in = ll_data.get("expires_in", expires_in)

        vault.set_secret("META_USER_ACCESS_TOKEN", user_token)
        expires_at = None
        if expires_in:
            expires_at = (datetime.now(VN_TZ) + timedelta(seconds=int(expires_in))).isoformat(timespec="seconds")

        self.state["connected"] = True
        self.state["connected_at"] = _now_iso()
        self.state["token_expires_at"] = expires_at
        self.state["last_error"] = None
        self._save_state()

        return self.sync_and_verify_pages(user_token=user_token)

    def sync_and_verify_pages(self, user_token: Optional[str] = None) -> Dict[str, Any]:
        """
        Lấy danh sách Fanpage từ /me/accounts, kiểm tra quyền (/me/permissions),
        đối chiếu với 6 Fanpage cấu hình và lưu Page Token an toàn.
        """
        token = user_token or vault.get_secret("META_USER_ACCESS_TOKEN", "")
        if not token:
            return {"ok": False, "error": "Chưa có User Access Token. Hãy kết nối Facebook trước."}

        # 1. Lấy thông tin user & quyền đã cấp
        me_resp = self.session.get(
            f"{self.graph_base}/me",
            params={"fields": "id,name", "access_token": token},
            timeout=20,
        )
        me_data = me_resp.json()
        if me_resp.status_code != 200 or "id" not in me_data:
            err = me_data.get("error", {}).get("message", me_resp.text)
            self.state["last_error"] = err
            self._save_state()
            return {"ok": False, "error": f"Token không hợp lệ hoặc đã hết hạn: {err}"}

        perm_resp = self.session.get(
            f"{self.graph_base}/me/permissions",
            params={"access_token": token},
            timeout=20,
        )
        granted_scopes: List[str] = []
        if perm_resp.status_code == 200:
            for row in perm_resp.json().get("data", []):
                if row.get("status") == "granted" and row.get("permission"):
                    granted_scopes.append(row["permission"])

        missing_scopes = [s for s in REQUIRED_SCOPES if s not in granted_scopes]

        # 2. Lấy toàn bộ Fanpage được quản lý (có phân trang)
        accounts: List[Dict[str, Any]] = []
        next_url: Optional[str] = f"{self.graph_base}/me/accounts"
        params: Optional[Dict[str, Any]] = {
            "fields": "id,name,username,link,access_token,tasks",
            "limit": 100,
            "access_token": token,
        }
        while next_url:
            acc_resp = self.session.get(next_url, params=params, timeout=25)
            acc_data = acc_resp.json()
            if acc_resp.status_code != 200:
                err = acc_data.get("error", {}).get("message", acc_resp.text)
                self.state["last_error"] = err
                self._save_state()
                return {"ok": False, "error": f"Không lấy được danh sách Fanpage: {err}"}
            accounts.extend(acc_data.get("data", []))
            next_url = acc_data.get("paging", {}).get("next")
            params = None  # next URL already includes query params

        # 3. Đối chiếu với 6 Fanpage trong fanpage_profiles.json
        profiles = self.load_profiles()
        fanpages = profiles.get("fanpages", {})
        matched_pages: Dict[str, Any] = {}
        used_account_ids = set()

        for profile_id, prof in fanpages.items():
            target_username = (prof.get("username") or profile_id).lower()
            target_norm_name = _norm_text(prof.get("display_name", ""))
            existing_page_id = str(prof.get("page_id") or "").strip()

            found = None
            for acc in accounts:
                acc_id = str(acc.get("id", ""))
                acc_user = str(acc.get("username") or "").lower()
                acc_link = str(acc.get("link") or "").lower()
                acc_name_norm = _norm_text(acc.get("name", ""))

                if existing_page_id and acc_id == existing_page_id:
                    found = acc
                    break
                if acc_user and acc_user == target_username:
                    found = acc
                    break
                if target_username and f"/{target_username}" in acc_link:
                    found = acc
                    break
                if target_norm_name and acc_name_norm == target_norm_name:
                    found = acc
                    break

            if found:
                page_id = str(found["id"])
                used_account_ids.add(page_id)
                page_token = found.get("access_token", "")
                if page_token:
                    vault.set_secret(f"META_PAGE_TOKEN_{profile_id}", page_token)
                tasks = found.get("tasks", [])
                prof["page_id"] = page_id
                prof["verified_name"] = found.get("name", prof.get("display_name", ""))
                prof["verified"] = True
                matched_pages[profile_id] = {
                    "profile_id": profile_id,
                    "display_name": prof.get("display_name"),
                    "verified_name": prof["verified_name"],
                    "page_id": page_id,
                    "username": found.get("username") or prof.get("username"),
                    "tasks": tasks,
                    "can_publish": any(t in tasks for t in ("CREATE_CONTENT", "MANAGE")),
                    "token_saved": bool(page_token),
                    "verified": True,
                }
            else:
                prof["verified"] = False
                matched_pages[profile_id] = {
                    "profile_id": profile_id,
                    "display_name": prof.get("display_name"),
                    "verified_name": "",
                    "page_id": prof.get("page_id", ""),
                    "username": prof.get("username"),
                    "tasks": [],
                    "can_publish": False,
                    "token_saved": False,
                    "verified": False,
                }

        unmatched = [
            {"id": a.get("id"), "name": a.get("name"), "username": a.get("username")}
            for a in accounts
            if str(a.get("id")) not in used_account_ids
        ]

        self.save_profiles(profiles)
        self._sync_scheduler_config(matched_pages)

        self.state.update(
            {
                "connected": True,
                "user_id": me_data.get("id"),
                "user_name": me_data.get("name"),
                "granted_scopes": granted_scopes,
                "missing_scopes": missing_scopes,
                "pages": matched_pages,
                "unmatched_pages": unmatched,
                "last_verified_at": _now_iso(),
                "last_error": None,
            }
        )
        self._save_state()

        verified_count = sum(1 for p in matched_pages.values() if p["verified"])
        return {
            "ok": True,
            "user_name": me_data.get("name"),
            "verified_count": verified_count,
            "total_configured": len(fanpages),
            "missing_scopes": missing_scopes,
            "pages": matched_pages,
            "unmatched_pages": unmatched,
        }

    def _sync_scheduler_config(self, matched_pages: Dict[str, Any]) -> None:
        if not SCHEDULER_CONFIG_FILE.exists():
            return
        try:
            cfg = json.loads(SCHEDULER_CONFIG_FILE.read_text(encoding="utf-8"))
            pages_cfg = cfg.get("pages", {})
            for pid, info in matched_pages.items():
                if pid in pages_cfg and info.get("page_id"):
                    pages_cfg[pid]["page_id"] = info["page_id"]
            SCHEDULER_CONFIG_FILE.write_text(
                json.dumps(cfg, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception:
            pass

    def get_page_token(self, profile_id: str) -> str:
        """Lấy Page Access Token từ Windows Credential Manager (chỉ cho đúng profile_id)."""
        return vault.get_secret(f"META_PAGE_TOKEN_{profile_id}", "")

    def check_token_health(self) -> Dict[str, Any]:
        """Kiểm tra thời hạn token, quyền bị thu hồi và cảnh báo sớm."""
        warnings: List[str] = []
        if not self.state.get("connected"):
            return {
                "healthy": False,
                "connected": False,
                "warnings": ["Chưa kết nối Facebook."],
                "days_remaining": None,
            }

        exp_str = self.state.get("token_expires_at")
        days_remaining: Optional[float] = None
        if exp_str:
            try:
                exp_dt = datetime.fromisoformat(exp_str)
                if exp_dt.tzinfo is None:
                    exp_dt = exp_dt.replace(tzinfo=VN_TZ)
                delta = exp_dt - datetime.now(VN_TZ)
                days_remaining = round(delta.total_seconds() / 86400.0, 1)
                if days_remaining <= 0:
                    warnings.append("Token Facebook đã hết hạn. Cần kết nối lại.")
                elif days_remaining <= 7:
                    warnings.append(f"Token Facebook sắp hết hạn (còn {days_remaining} ngày).")
            except Exception:
                pass

        missing = self.state.get("missing_scopes") or []
        if missing:
            warnings.append(f"Thiếu quyền Meta API: {', '.join(missing)}")

        unverified = [
            p.get("display_name") or pid
            for pid, p in (self.state.get("pages") or {}).items()
            if not p.get("verified")
        ]
        if unverified:
            warnings.append(f"Chưa xác minh được Fanpage: {', '.join(unverified)}")

        return {
            "healthy": len(warnings) == 0,
            "connected": True,
            "days_remaining": days_remaining,
            "warnings": warnings,
            "last_verified_at": self.state.get("last_verified_at"),
        }

    def disconnect(self) -> Dict[str, Any]:
        """Ngắt kết nối Facebook và xóa toàn bộ token khỏi Credential Manager."""
        vault.delete_secret("META_USER_ACCESS_TOKEN")
        profiles = self.load_profiles()
        for pid, prof in profiles.get("fanpages", {}).items():
            vault.delete_secret(f"META_PAGE_TOKEN_{pid}")
            prof["verified"] = False
        self.save_profiles(profiles)

        self.state = {
            "connected": False,
            "connected_at": None,
            "user_id": None,
            "user_name": None,
            "token_expires_at": None,
            "granted_scopes": [],
            "missing_scopes": [],
            "pages": {},
            "unmatched_pages": [],
            "last_verified_at": None,
            "last_error": None,
        }
        self._save_state()
        return {"ok": True, "message": "Đã ngắt kết nối Facebook và xóa token cục bộ."}
