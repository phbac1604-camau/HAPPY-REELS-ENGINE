# -*- coding: utf-8 -*-
"""
cloud_video_renderer.py — Engine dựng Reels Headless (Pillow + FFmpeg + FFprobe)
cho HAPPY SOCIAL AI FACTORY 20.0.

Tách hoàn toàn khỏi giao diện CustomTkinter để chạy trực tiếp trên GitHub Actions (Ubuntu/Windows)
hoặc máy cục bộ. Hỗ trợ 3 chế độ: LOCAL | CLOUD | HYBRID.
"""

from __future__ import annotations

import json
import math
import shutil
import subprocess
import sys
import textwrap
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image, ImageDraw, ImageFont

from meta_connection_manager import VN_TZ
from video_quality_checker import VideoQualityChecker, _find_binary

BASE_DIR = Path(__file__).resolve().parent

# Bảng màu RGB tương thích với tên bảng màu V50/V70
PALETTE_THEMES: Dict[str, Dict[str, Tuple[int, int, int, int]]] = {
    "vang_le_hoi": {
        "card_bg": (18, 24, 38, 215),
        "border": (255, 209, 102, 255),
        "title": (255, 215, 100, 255),
        "body": (248, 250, 252, 255),
        "accent": (251, 146, 60, 255),
        "broll_hex": "0x1e293b",
    },
    "cam_hoang_hon": {
        "card_bg": (28, 19, 23, 215),
        "border": (251, 146, 60, 255),
        "title": (253, 186, 116, 255),
        "body": (255, 247, 237, 255),
        "accent": (249, 115, 22, 255),
        "broll_hex": "0x27171a",
    },
    "hong_dao": {
        "card_bg": (31, 18, 30, 215),
        "border": (244, 114, 182, 255),
        "title": (251, 207, 232, 255),
        "body": (253, 242, 248, 255),
        "accent": (236, 72, 153, 255),
        "broll_hex": "0x2a1429",
    },
    "xanh_la_cay": {
        "card_bg": (12, 30, 24, 215),
        "border": (52, 211, 153, 255),
        "title": (167, 243, 208, 255),
        "body": (236, 253, 245, 255),
        "accent": (16, 185, 129, 255),
        "broll_hex": "0x0f2922",
    },
    "xanh_ngoc_bich": {
        "card_bg": (11, 29, 36, 215),
        "border": (45, 212, 191, 255),
        "title": (153, 246, 228, 255),
        "body": (240, 253, 250, 255),
        "accent": (20, 184, 166, 255),
        "broll_hex": "0x0d2630",
    },
    "xanh_duong": {
        "card_bg": (15, 23, 42, 215),
        "border": (56, 189, 248, 255),
        "title": (186, 230, 253, 255),
        "body": (241, 245, 249, 255),
        "accent": (14, 165, 233, 255),
        "broll_hex": "0x0f172a",
    },
}

OFL_SAFE_FONT_KEYWORDS = ("noto", "bevietnam", "dejavu", "liberation", "inter", "roboto", "ubuntu", "freesans")


def verify_font_license(font_path: Optional[Path]) -> Dict[str, Any]:
    """
    Kiểm tra quyền sử dụng & phân phối font:
    - Các font mã nguồn mở (SIL OFL / Apache-2.0 / DejaVu) được phép dùng trên Cloud & đóng gói.
    - Các font hệ thống Windows (Segoe UI, Arial, Tahoma) chỉ được gọi tại máy đang cài hệ điều hành đó,
      TUYỆT ĐỐI không sao chép file .ttf lên repository công khai.
    """
    if font_path is None:
        return {
            "font_path": "PIL_default_bitmap",
            "license_type": "PIL-BuiltIn",
            "can_render": True,
            "can_redistribute_font_file": True,
        }
    name_low = font_path.name.lower()
    if any(k in name_low for k in OFL_SAFE_FONT_KEYWORDS):
        return {
            "font_path": str(font_path),
            "license_type": "Open-Source (SIL OFL / Apache / Libre)",
            "can_render": True,
            "can_redistribute_font_file": True,
        }
    return {
        "font_path": str(font_path),
        "license_type": "OS-Preinstalled-Font (không phân phối lại file .ttf)",
        "can_render": True,
        "can_redistribute_font_file": False,
    }


def resolve_vietnamese_font() -> Optional[Path]:
    """Ưu tiên tìm font mã nguồn mở hỗ trợ tiếng Việt đầy đủ trước, sau đó fallback OS font."""
    candidates = [
        BASE_DIR / "assets" / "fonts" / "BeVietnamPro-Bold.ttf",
        BASE_DIR / "assets" / "fonts" / "NotoSans-Bold.ttf",
        Path("/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        Path("/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf"),
        Path(r"C:\Windows\Fonts\segoeui.ttf"),
        Path(r"C:\Windows\Fonts\arial.ttf"),
    ]
    for c in candidates:
        if c.exists():
            return c
    return None


class CloudVideoRenderer:
    def __init__(self, mode: str = "CLOUD", out_root: Path = BASE_DIR / "cloud_output"):
        if mode not in ("LOCAL", "CLOUD", "HYBRID"):
            raise ValueError(f"Chế độ không hợp lệ: {mode}")
        self.mode = mode
        self.out_root = Path(out_root)
        self.out_root.mkdir(parents=True, exist_ok=True)
        self.ffmpeg_bin = _find_binary("ffmpeg")
        self.ffprobe_bin = _find_binary("ffprobe")
        self.qc = VideoQualityChecker()
        self.font_path = resolve_vietnamese_font()
        self.font_license = verify_font_license(self.font_path)

    def _load_font(self, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
        if self.font_path and self.font_path.exists():
            try:
                return ImageFont.truetype(str(self.font_path), size=size)
            except Exception:
                pass
        return ImageFont.load_default()

    def render_overlay_png(
        self,
        item: Dict[str, Any],
        out_png_path: Path,
        width: int = 1080,
        height: int = 1920,
        watermark_text: str = "",
    ) -> Path:
        """Dựng lớp phủ PNG 1080x1920 trong suốt chứa tiêu đề, nội dung tiếng Việt, phụ đề/chân trang & watermark."""
        palette_name = str(item.get("palette") or "vang_le_hoi")
        theme = PALETTE_THEMES.get(palette_name, PALETTE_THEMES["vang_le_hoi"])

        img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        # Khung thẻ nội dung ở vùng an toàn Reels (tránh UI Facebook ở trên/dưới/cạnh phải)
        margin_x = 76
        card_top = 260
        card_bottom = height - 360
        draw.rounded_rectangle(
            [margin_x, card_top, width - margin_x, card_bottom],
            radius=36,
            fill=theme["card_bg"],
            outline=theme["border"],
            width=4,
        )

        font_badge = self._load_font(30)
        font_title = self._load_font(52)
        font_body = self._load_font(38)
        font_sub = self._load_font(30)

        y = card_top + 46
        channel_badge = str(item.get("channel_name") or item.get("fanpage_name") or "HAPPY REELS")
        draw.text((margin_x + 44, y), f"✦ {channel_badge.upper()}", font=font_badge, fill=theme["accent"])
        y += 66

        raw_title = item.get("title") or item.get("hook") or "Giá trị sống mỗi ngày"
        title_str = " ".join(raw_title) if isinstance(raw_title, list) else str(raw_title)
        for line in textwrap.wrap(title_str.upper(), width=22)[:3]:
            draw.text((margin_x + 44, y), line, font=font_title, fill=theme["title"])
            y += 68

        y += 20
        draw.line([(margin_x + 44, y), (width - margin_x - 44, y)], fill=theme["border"], width=2)
        y += 34

        body_src = item.get("on_screen_text") or item.get("body") or item.get("lines") or ""
        if isinstance(body_src, list):
            body_lines = [str(x).strip() for x in body_src if str(x).strip()]
        else:
            body_lines = [ln.strip() for ln in str(body_src).splitlines() if ln.strip()]

        for bl in body_lines[:6]:
            for wrapped in textwrap.wrap(bl, width=32)[:2]:
                if y > card_bottom - 130:
                    break
                draw.text((margin_x + 44, y), wrapped, font=font_body, fill=theme["body"])
                y += 52
            y += 14

        # Subtitle / Câu hỏi thảo luận ở chân thẻ
        subtitle = str(item.get("subtitle") or item.get("discussion_question") or "").strip()
        if subtitle:
            sub_y = card_bottom - 95
            for sl in textwrap.wrap(f"💬 {subtitle}", width=38)[:2]:
                draw.text((margin_x + 44, sub_y), sl, font=font_sub, fill=theme["title"])
                sub_y += 38

        if watermark_text:
            draw.text((margin_x + 20, height - 310), watermark_text, font=font_sub, fill=(255, 255, 255, 165))

        out_png_path.parent.mkdir(parents=True, exist_ok=True)
        img.save(out_png_path, format="PNG")
        return out_png_path

    def ensure_licensed_broll(self, target_dir: Path, palette_name: str, duration_sec: float = 6.0) -> Tuple[Path, str]:
        """
        Tạo video nền B-Roll tổng hợp có bản quyền gốc 100% (FFmpeg lavfi) khi chạy trên Cloud
        hoặc khi không chỉ định file B-Roll riêng.
        """
        theme = PALETTE_THEMES.get(palette_name, PALETTE_THEMES["vang_le_hoi"])
        bg_hex = theme["broll_hex"]
        broll_path = target_dir / f"_cloud_broll_{palette_name}.mp4"
        if broll_path.exists() and broll_path.stat().st_size > 10_000:
            return broll_path, "generated_royalty_free_lavfi"

        _no_win = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
        cmd = [
            self.ffmpeg_bin, "-y", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi",
            "-i", f"color=c={bg_hex}:s=1080x1920:r=30:d={duration_sec:.2f}",
            "-f", "lavfi",
            "-i", f"sine=frequency=220:sample_rate=44100:duration={duration_sec:.2f}",
            "-af", "volume=0.04,afade=t=in:st=0:d=0.8,afade=t=out:st=4.5:d=1.2",
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "23", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k",
            str(broll_path),
        ]
        subprocess.run(cmd, check=True, capture_output=True, timeout=60, creationflags=_no_win)
        return broll_path, "generated_royalty_free_lavfi"

    def render_reel(
        self,
        item: Dict[str, Any],
        out_mp4_path: Path,
        duration_sec: float = 16.0,
        crossfade_sec: float = 1.0,
        broll_path: Optional[Path] = None,
        audio_path: Optional[Path] = None,
        watermark_text: str = "",
    ) -> Dict[str, Any]:
        """
        Dựng 1 video Reel 1080x1920 hoàn chỉnh (PNG overlay + Seamless Loop MP4 + Audio + Manifest).
        """
        t0 = time.perf_counter()
        out_mp4_path = Path(out_mp4_path)
        out_mp4_path.parent.mkdir(parents=True, exist_ok=True)
        png_path = out_mp4_path.with_suffix(".png")

        self.render_overlay_png(item, png_path, watermark_text=watermark_text)

        palette_name = str(item.get("palette") or "vang_le_hoi")
        asset_source = str(item.get("asset_license_source") or "owned_or_synthesized")
        if broll_path and Path(broll_path).exists():
            bg_video = Path(broll_path)
        else:
            bg_video, asset_source = self.ensure_licensed_broll(
                out_mp4_path.parent, palette_name, duration_sec=min(8.0, max(4.0, duration_sec / 2.0))
            )

        loop_count = max(1, int(math.ceil((duration_sec + crossfade_sec) / 4.0)) + 1)
        vf_filter = (
            "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,"
            "crop=1080:1920,setsar=1,fade=t=in:st=0:d=0.5[bg];"
            "[1:v]scale=1080:1920,format=rgba[ovr];"
            "[bg][ovr]overlay=0:0:format=auto[vout]"
        )

        cmd = [
            self.ffmpeg_bin, "-y", "-hide_banner", "-loglevel", "error",
            "-stream_loop", str(loop_count),
            "-i", str(bg_video),
            "-i", str(png_path),
        ]
        if audio_path and Path(audio_path).exists():
            cmd.extend(["-stream_loop", "-1", "-i", str(audio_path)])
            audio_map = "2:a:0"
        else:
            audio_map = "0:a:0?"

        cmd.extend([
            "-filter_complex", vf_filter,
            "-map", "[vout]",
            "-map", audio_map,
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "160k",
            "-t", f"{duration_sec:.2f}",
            "-movflags", "+faststart",
            str(out_mp4_path),
        ])

        _no_win = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180, creationflags=_no_win)
        if proc.returncode != 0 or not out_mp4_path.exists():
            return {
                "ok": False,
                "error": (proc.stderr or "FFmpeg render failed").strip()[:300],
                "mode": self.mode,
            }

        elapsed = round(time.perf_counter() - t0, 3)
        manifest = {
            "content_id": item.get("content_id") or out_mp4_path.stem,
            "profile_id": item.get("fanpage_id") or item.get("profile_id") or "",
            "page": item.get("fanpage_id") or item.get("profile_id") or "",
            "mp4_path": str(out_mp4_path),
            "video": str(out_mp4_path),
            "png_path": str(png_path),
            "duration_sec": duration_sec,
            "resolution": "1080x1920",
            "mode": self.mode,
            "render_seconds": elapsed,
            "font_license": self.font_license,
            "asset_license_source": asset_source,
            "caption": item.get("caption", ""),
            "rendered_at": datetime.now(VN_TZ).isoformat(timespec="seconds"),
        }
        manifest_path = out_mp4_path.with_suffix(".manifest.json")
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        return {"ok": True, "manifest": manifest, "manifest_path": str(manifest_path), "render_seconds": elapsed}
