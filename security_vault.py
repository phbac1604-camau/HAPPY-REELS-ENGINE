# -*- coding: utf-8 -*-
"""
security_vault.py — Quản lý khóa bí mật an toàn cho HAPPY REELS AI AUTOPILOT 10.0.

Thứ tự ưu tiên đọc khóa:
1. Biến môi trường hệ thống (os.environ)
2. File .env cục bộ (nếu có, không commit lên Git)
3. Windows Credential Manager (qua `keyring` nếu có, hoặc Win32 CredReadW/CredWriteW)

Không bao giờ nhúng API key, mật khẩu hoặc access token vào mã nguồn.
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wintypes
import os
import sys
from pathlib import Path
from typing import Optional

try:
    from dotenv import load_dotenv
    _DOTENV_OK = True
except ImportError:
    _DOTENV_OK = False

try:
    import keyring
    _KEYRING_OK = True
except ImportError:
    _KEYRING_OK = False

SERVICE_NAMESPACE = "HappyReelsAIAutopilot10"
BASE_DIR = Path(__file__).resolve().parent

if _DOTENV_OK:
    env_path = BASE_DIR / ".env"
    if env_path.exists():
        load_dotenv(dotenv_path=env_path, override=False)


# --- Win32 Credential Manager fallback (ctypes) ---
_CRED_TYPE_GENERIC = 1
_CRED_PERSIST_LOCAL_MACHINE = 2


class _CREDENTIALW(ctypes.Structure):
    _fields_ = [
        ("Flags", wintypes.DWORD),
        ("Type", wintypes.DWORD),
        ("TargetName", wintypes.LPWSTR),
        ("Comment", wintypes.LPWSTR),
        ("LastWritten", wintypes.FILETIME),
        ("CredentialBlobSize", wintypes.DWORD),
        ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)),
        ("Persist", wintypes.DWORD),
        ("AttributeCount", wintypes.DWORD),
        ("Attributes", ctypes.c_void_p),
        ("TargetAlias", wintypes.LPWSTR),
        ("UserName", wintypes.LPWSTR),
    ]


def _win32_cred_read(target: str) -> Optional[str]:
    if sys.platform != "win32":
        return None
    try:
        advapi32 = ctypes.windll.advapi32
        cred_ptr = ctypes.POINTER(_CREDENTIALW)()
        ok = advapi32.CredReadW(target, _CRED_TYPE_GENERIC, 0, ctypes.byref(cred_ptr))
        if not ok:
            return None
        try:
            size = cred_ptr.contents.CredentialBlobSize
            if size <= 0 or not cred_ptr.contents.CredentialBlob:
                return ""
            raw = bytes(cred_ptr.contents.CredentialBlob[:size])
            try:
                return raw.decode("utf-16-le")
            except UnicodeDecodeError:
                return raw.decode("utf-8", errors="replace")
        finally:
            advapi32.CredFree(cred_ptr)
    except Exception:
        return None


def _win32_cred_write(target: str, secret: str, username: str = "HappyReelsAI") -> bool:
    if sys.platform != "win32":
        return False
    try:
        advapi32 = ctypes.windll.advapi32
        blob = secret.encode("utf-16-le")
        buf = (ctypes.c_ubyte * len(blob)).from_buffer_copy(blob)
        cred = _CREDENTIALW()
        cred.Flags = 0
        cred.Type = _CRED_TYPE_GENERIC
        cred.TargetName = target
        cred.Comment = "Happy Facebook Reels AI Autopilot 10.0"
        cred.CredentialBlobSize = len(blob)
        cred.CredentialBlob = buf
        cred.Persist = _CRED_PERSIST_LOCAL_MACHINE
        cred.AttributeCount = 0
        cred.Attributes = None
        cred.TargetAlias = None
        cred.UserName = username
        return bool(advapi32.CredWriteW(ctypes.byref(cred), 0))
    except Exception:
        return False


def _win32_cred_delete(target: str) -> bool:
    if sys.platform != "win32":
        return False
    try:
        advapi32 = ctypes.windll.advapi32
        return bool(advapi32.CredDeleteW(target, _CRED_TYPE_GENERIC, 0))
    except Exception:
        return False


def _read_dotenv_fallback(key: str) -> str:
    env_path = BASE_DIR / ".env"
    if not env_path.exists():
        return ""
    try:
        for line in env_path.read_text(encoding="utf-8", errors="replace").splitlines():
            s = line.strip()
            if not s or s.startswith("#") or "=" not in s:
                continue
            k, v = s.split("=", 1)
            if k.strip() == key:
                return v.strip().strip('"').strip("'")
    except Exception:
        pass
    return ""


def get_secret(name: str, default: str = "") -> str:
    """Đọc khóa bí mật từ env -> .env -> Windows Credential Manager."""
    val = os.environ.get(name, "").strip()
    if val:
        return val

    val = _read_dotenv_fallback(name)
    if val:
        return val

    target = f"{SERVICE_NAMESPACE}:{name}"
    if _KEYRING_OK:
        try:
            kr = keyring.get_password(SERVICE_NAMESPACE, name)
            if kr:
                return str(kr).strip()
        except Exception:
            pass

    w32 = _win32_cred_read(target)
    if w32:
        return w32.strip()

    return default


def set_secret(name: str, value: str) -> bool:
    """Lưu khóa bí mật vào Windows Credential Manager (không ghi ra mã nguồn)."""
    clean = (value or "").strip()
    if not clean:
        return delete_secret(name)

    target = f"{SERVICE_NAMESPACE}:{name}"
    saved = False
    if _KEYRING_OK:
        try:
            keyring.set_password(SERVICE_NAMESPACE, name, clean)
            saved = True
        except Exception:
            saved = False
    if not saved:
        saved = _win32_cred_write(target, clean)
    return saved


def delete_secret(name: str) -> bool:
    """Xóa khóa bí mật khỏi Windows Credential Manager."""
    target = f"{SERVICE_NAMESPACE}:{name}"
    ok = False
    if _KEYRING_OK:
        try:
            keyring.delete_password(SERVICE_NAMESPACE, name)
            ok = True
        except Exception:
            pass
    if _win32_cred_delete(target):
        ok = True
    return ok


def mask_secret(value: str) -> str:
    """Che khóa khi ghi log để tránh lộ thông tin nhạy cảm."""
    s = (value or "").strip()
    if not s:
        return "(chưa cấu hình)"
    if len(s) <= 8:
        return "***"
    return f"{s[:4]}...{s[-4:]}"


def check_resource_guard(
    min_free_disk_gb: float = 2.0,
    max_ram_percent: float = 90.0,
    max_cpu_percent: float = 95.0,
) -> dict:
    """
    Kiểm tra tài nguyên hệ thống (RAM, CPU, ổ đĩa) trước khi chạy FFmpeg/sản xuất hàng loạt.
    Trả về dict {ok: bool, warnings: [...], disk_free_gb, ram_percent, cpu_percent}.
    """
    import shutil

    warnings = []
    disk_free_gb = 0.0
    ram_percent = None
    cpu_percent = None

    try:
        usage = shutil.disk_usage(BASE_DIR)
        disk_free_gb = round(usage.free / (1024 ** 3), 2)
        if disk_free_gb < min_free_disk_gb:
            warnings.append(f"Dung lượng ổ đĩa trống thấp: {disk_free_gb} GB (< {min_free_disk_gb} GB)")
    except Exception as e:
        warnings.append(f"Không kiểm tra được ổ đĩa: {e}")

    try:
        import psutil  # optional
        ram_percent = round(psutil.virtual_memory().percent, 1)
        cpu_percent = round(psutil.cpu_percent(interval=0.1), 1)
        if ram_percent >= max_ram_percent:
            warnings.append(f"RAM sử dụng cao: {ram_percent}% (>= {max_ram_percent}%)")
        if cpu_percent >= max_cpu_percent:
            warnings.append(f"CPU quá tải: {cpu_percent}% (>= {max_cpu_percent}%)")
    except ImportError:
        # Fallback Windows GlobalMemoryStatusEx via ctypes
        if sys.platform == "win32":
            try:
                class _MEMORYSTATUSEX(ctypes.Structure):
                    _fields_ = [
                        ("dwLength", wintypes.DWORD),
                        ("dwMemoryLoad", wintypes.DWORD),
                        ("ullTotalPhys", ctypes.c_uint64),
                        ("ullAvailPhys", ctypes.c_uint64),
                        ("ullTotalPageFile", ctypes.c_uint64),
                        ("ullAvailPageFile", ctypes.c_uint64),
                        ("ullTotalVirtual", ctypes.c_uint64),
                        ("ullAvailVirtual", ctypes.c_uint64),
                        ("ullAvailExtendedVirtual", ctypes.c_uint64),
                    ]
                mem = _MEMORYSTATUSEX()
                mem.dwLength = ctypes.sizeof(_MEMORYSTATUSEX)
                if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem)):
                    ram_percent = float(mem.dwMemoryLoad)
                    if ram_percent >= max_ram_percent:
                        warnings.append(f"RAM sử dụng cao: {ram_percent}% (>= {max_ram_percent}%)")
            except Exception:
                pass

    return {
        "ok": len(warnings) == 0,
        "warnings": warnings,
        "disk_free_gb": disk_free_gb,
        "ram_percent": ram_percent,
        "cpu_percent": cpu_percent,
    }
