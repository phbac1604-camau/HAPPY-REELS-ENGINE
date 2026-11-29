# -*- coding: utf-8 -*-
"""
video_quality_checker.py — Kiểm tra chất lượng video Reels bằng FFprobe & FFmpeg.

Kiểm tra:
- File tồn tại, đọc được, không hỏng container.
- Tỷ lệ khung hình 9:16 (ưu tiên 1080x1920).
- Thời lượng phù hợp (mặc định 5s - 90s, hỗ trợ loop 16s).
- Chất lượng âm thanh (có stream audio hợp lệ).
- Phát hiện màn hình đen bất thường (ffmpeg blackdetect).
- Kiểm tra tiếng Việt (không lỗi font/replacement char U+FFFD), không đăng nhầm Fanpage.
- Chống trùng file video đã đăng bằng SHA-256.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

BASE_DIR = Path(__file__).resolve().parent
PROFILES_FILE = BASE_DIR / "fanpage_profiles.json"


def _find_binary(name: str) -> str:
    found = shutil.which(name)
    if found:
        return found
    winget_root = Path.home() / "AppData/Local/Microsoft/WinGet/Packages"
    if winget_root.exists():
        for exe in winget_root.rglob(f"{name}.exe"):
            return str(exe)
    return name


class VideoQualityChecker:
    def __init__(
        self,
        profiles_file: Path = PROFILES_FILE,
        published_hashes_file: Optional[Path] = None,
    ):
        self.profiles_file = Path(profiles_file)
        self.published_hashes_file = published_hashes_file or (BASE_DIR / "published_video_hashes.json")
        self.ffprobe_bin = _find_binary("ffprobe")
        self.ffmpeg_bin = _find_binary("ffmpeg")

    def _load_profiles(self) -> Dict[str, Any]:
        if self.profiles_file.exists():
            return json.loads(self.profiles_file.read_text(encoding="utf-8")).get("fanpages", {})
        return {}

    def _load_published_hashes(self) -> Set[str]:
        if self.published_hashes_file.exists():
            try:
                data = json.loads(self.published_hashes_file.read_text(encoding="utf-8"))
                if isinstance(data, list):
                    return set(data)
            except Exception:
                pass
        return set()

    def register_published_hash(self, sha256_hex: str) -> None:
        hashes = self._load_published_hashes()
        hashes.add(sha256_hex)
        self.published_hashes_file.write_text(
            json.dumps(sorted(hashes), indent=2),
            encoding="utf-8",
        )

    @staticmethod
    def file_sha256(path: Path) -> str:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                h.update(chunk)
        return h.hexdigest()

    def probe_video(self, video_path: Path) -> Dict[str, Any]:
        cmd = [
            self.ffprobe_bin,
            "-v", "error",
            "-show_entries", "format=duration,size,format_name:stream=index,codec_type,codec_name,width,height,sample_rate",
            "-of", "json",
            str(video_path),
        ]
        creationflags = subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30, creationflags=creationflags)
        if proc.returncode != 0:
            raise RuntimeError(proc.stderr.strip() or "ffprobe failed")
        return json.loads(proc.stdout)

    def detect_black_screen(self, video_path: Path, max_black_ratio: float = 0.25) -> Dict[str, Any]:
        cmd = [
            self.ffmpeg_bin,
            "-i", str(video_path),
            "-vf", "blackdetect=d=0.5:pix_th=0.10",
            "-an", "-f", "null", "-",
        ]
        creationflags = subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60, creationflags=creationflags)
        durations = [float(m.group(1)) for m in re.finditer(r"black_duration:([0-9.]+)", proc.stderr or "")]
        total_black = round(sum(durations), 2)
        return {"total_black_sec": total_black, "segments": len(durations), "max_black_ratio": max_black_ratio}

    def check_manifest_item(
        self,
        item: Dict[str, Any],
        check_black_frames: bool = True,
        require_audio: bool = True,
        min_duration: float = 5.0,
        max_duration: float = 90.0,
    ) -> Dict[str, Any]:
        errors: List[str] = []
        warnings: List[str] = []
        video_str = item.get("video") or item.get("mp4_filename") or ""
        video_path = Path(video_str)

        if not video_path.exists() or not video_path.is_file():
            return {"passed": False, "errors": [f"Không tìm thấy file video: {video_path}"], "warnings": [], "sha256": None}

        if video_path.stat().st_size < 1024:
            errors.append("File video quá nhỏ hoặc rỗng (< 1KB).")

        sha = self.file_sha256(video_path)
        if sha in self._load_published_hashes():
            errors.append(f"Video trùng SHA-256 với video đã đăng trước đó ({sha[:12]}).")

        # Kiểm tra kỹ thuật bằng FFprobe
        duration = 0.0
        width = 0
        height = 0
        has_audio = False
        try:
            info = self.probe_video(video_path)
            duration = float(info.get("format", {}).get("duration") or 0.0)
            streams = info.get("streams", [])
            v_streams = [s for s in streams if s.get("codec_type") == "video"]
            a_streams = [s for s in streams if s.get("codec_type") == "audio"]
            if not v_streams:
                errors.append("Không tìm thấy video stream hợp lệ.")
            else:
                width = int(v_streams[0].get("width") or 0)
                height = int(v_streams[0].get("height") or 0)
                if width <= 0 or height <= 0:
                    errors.append("Kích thước khung hình không hợp lệ.")
                else:
                    ratio = width / float(height)
                    if abs(ratio - (9.0 / 16.0)) > 0.03:
                        errors.append(f"Sai tỷ lệ khung hình 9:16 ({width}x{height}).")
                    elif width != 1080 or height != 1920:
                        warnings.append(f"Độ phân giải {width}x{height} (khuyến nghị 1080x1920).")
            has_audio = len(a_streams) > 0
            if require_audio and not has_audio:
                errors.append("Thiếu audio stream trong video.")
            if duration < min_duration or duration > max_duration:
                errors.append(f"Thời lượng {duration:.1f}s nằm ngoài khoảng cho phép ({min_duration}-{max_duration}s).")
        except Exception as e:
            errors.append(f"Lỗi đọc video bằng FFprobe: {e}")

        if check_black_frames and not errors and duration > 0:
            try:
                blk = self.detect_black_screen(video_path)
                if blk["total_black_sec"] / duration > 0.25:
                    errors.append(f"Phát hiện màn hình đen bất thường ({blk['total_black_sec']}s / {duration:.1f}s).")
            except Exception as e:
                warnings.append(f"Không kiểm tra được blackdetect: {e}")

        # Kiểm tra văn bản & chống đăng nhầm Fanpage
        caption = str(item.get("caption") or "")
        content = str(item.get("content") or "")
        if "\ufffd" in caption or "\ufffd" in content:
            errors.append("Phát hiện ký tự lỗi mã hóa (U+FFFD) trong nội dung tiếng Việt.")

        profile_id = str(item.get("profile_id") or item.get("page") or "")
        profiles = self._load_profiles()
        if profile_id and profiles:
            other_tags = set()
            for pid, prof in profiles.items():
                if pid != profile_id:
                    for tag in prof.get("hashtags", []):
                        other_tags.add(tag.lower())
            own_tags = {t.lower() for t in profiles.get(profile_id, {}).get("hashtags", [])}
            exclusive_other = other_tags - own_tags
            cap_low = caption.lower()
            for tag in exclusive_other:
                if tag in cap_low:
                    errors.append(f"Nguy cơ đăng nhầm Fanpage: caption của {profile_id} chứa hashtag {tag}.")

        return {
            "passed": len(errors) == 0,
            "errors": errors,
            "warnings": warnings,
            "sha256": sha,
            "width": width,
            "height": height,
            "duration_sec": round(duration, 2),
            "has_audio": has_audio,
        }
