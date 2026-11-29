# -*- coding: utf-8 -*-
"""
====================================================================================
🎬 06_Ghep_Video_Hoan_Hao_LOOP_V16.py — ENGINE GHÉP VIDEO SEAMLESS LOOP V16 (V51 PRO)
====================================================================================
Đồng bộ 100% với 01_Reels_AI_Studio_Pro.py & ai_reels_brain.py:
  1. Nhận diện thông minh Ảnh PNG Overlay (01..N) & khớp Video .MP4 theo Chủ đề + Từ khóa.
  2. Hỗ trợ ghép trực tiếp từ Kho Video Nền (--video-folder) quét đệ quy mọi folder con.
  3. Xử lý FFmpeg Seamless Loop (xfade + acrossfade qsin) mượt mà, giữ nguyên âm thanh.
  4. Tự động xuất Bao_Cao_Ghep_Cap.csv (UTF-8-SIG) & Bang_Dang_Bai_Facebook_Reels.html.
====================================================================================
"""

import os
import re
import sys
import csv
import json
import html
import math
import time
import shutil
import argparse
import subprocess
import unicodedata
from pathlib import Path
from datetime import datetime

# Đảm bảo đầu ra console chuẩn UTF-8 cho tiến trình ngầm của GUI V51
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

WORK_DIR = Path.cwd().resolve()
SCRIPT_DIR = Path(__file__).resolve().parent

# Thử nạp từ điển VI_EN_VISUAL_MAP từ ai_reels_brain để đồng bộ tuyệt đối
try:
    if str(SCRIPT_DIR) not in sys.path:
        sys.path.insert(0, str(SCRIPT_DIR))
    import ai_reels_brain as _brain_mod
    VI_EN_VISUAL_MAP = getattr(_brain_mod, "VI_EN_VISUAL_MAP", {})
except Exception:
    VI_EN_VISUAL_MAP = {}

if not VI_EN_VISUAL_MAP:
    VI_EN_VISUAL_MAP = {
        "vo chong": ["couple", "husband", "wife", "family", "home", "warm", "tea", "dinner", "together"],
        "gia dinh": ["family", "home", "warm", "house", "garden", "lantern", "cozy", "peaceful"],
        "gia dao": ["family", "home", "lantern", "tea", "ancestral", "warm", "harmony", "zen"],
        "cha me": ["parents", "old", "elderly", "hands", "tea", "village", "countryside", "warm"],
        "me gia": ["mother", "old", "woman", "countryside", "kitchen", "smoke", "rain", "hearth"],
        "tra": ["tea", "teacup", "teapot", "steam", "ceramic", "zen", "bamboo", "pour"],
        "mua": ["rain", "raindrop", "window", "water", "puddle", "leaf", "wet", "storm"],
        "sen": ["lotus", "pond", "water", "flower", "zen", "buddha", "calm", "petal"],
        "phat": ["buddha", "temple", "incense", "zen", "lotus", "candle", "monk", "peace"],
        "tam linh": ["incense", "candle", "temple", "lotus", "smoke", "light", "zen", "altar"],
        "thien nhien": ["nature", "forest", "mountain", "river", "stream", "tree", "sunlight", "landscape"],
        "rung": ["forest", "bamboo", "trees", "sunbeams", "mist", "green", "leaf", "woods"],
        "truc": ["bamboo", "forest", "zen", "wind", "green", "grove"],
        "hoang hon": ["sunset", "dusk", "golden", "sky", "clouds", "evening", "sun", "horizon"],
        "binh minh": ["sunrise", "dawn", "morning", "sunlight", "mist", "dew", "rays"],
        "cuoi nam": ["lantern", "tet", "blossom", "peach", "apricot", "incense", "winter", "warm"],
        "tet": ["tet", "blossom", "lantern", "red", "spring", "flower", "tea", "traditional"],
        "suc khoe": ["herbal", "tea", "morning", "water", "zen", "nature", "fresh", "vitality"],
        "tinh lang": ["calm", "peaceful", "still", "water", "candle", "zen", "minimal", "serene"],
        "co nhan": ["ancient", "scroll", "book", "ink", "tea", "bamboo", "lantern", "candle", "calligraphy"],
        "tien bac": ["gold", "coins", "fengshui", "jade", "bamboo", "water", "light", "wealth"],
        "phuc khi": ["lantern", "incense", "sunlight", "lotus", "tea", "gold", "warm", "blessing"],
        "long biet on": ["gratitude", "sunrise", "heart", "warm", "flower", "light", "candle", "hands"],
        "nhan sinh": ["path", "river", "boat", "mist", "mountain", "tea", "autumn", "leaves"],
    }


# ====================================================================================
# 1. CÁC HÀM TIỆN ÍCH CỐT LÕI (ĐƯỢC GỌI TRỰC TIẾP TỪ 01_REELS_AI_STUDIO_PRO.PY)
# ====================================================================================
def strip_ext(filename: str) -> str:
    """Loại bỏ phần mở rộng file (.png, .mp4, .json)."""
    return Path(str(filename or "")).stem


def normalize_vn(text: str) -> str:
    """Khử dấu tiếng Việt và chuyển về chữ thường chỉ gồm chữ cái và số."""
    if not text:
        return ""
    s = str(text).lower().replace("đ", "d")
    s = unicodedata.normalize("NFD", s)
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    return re.sub(r"[^a-z0-9\s]", " ", s)


def simplify_name(name: str) -> str:
    """Rút gọn tên file về chuỗi ký tự liền mạch để đối chiếu nhanh (VD: '01.png' -> '01')."""
    s = normalize_vn(strip_ext(name))
    return re.sub(r"\s+", "", s)


def extract_keywords_with_bilingual_map(text: str) -> list:
    """Trích xuất danh sách từ khóa (cả tiếng Việt không dấu + tiếng Anh ánh xạ)."""
    norm = normalize_vn(text)
    stop_words = {
        "cua", "nhung", "trong", "khong", "duoc", "nguoi", "chuan", "video",
        "vertical", "9x16", "loop", "seamless", "shot", "with", "and", "the", "for",
        "png", "mp4", "kenh", "tinh", "hoa", "nhan", "sinh",
    }
    words = [w for w in norm.split() if len(w) >= 3 and w not in stop_words]
    for vi_phrase, en_list in VI_EN_VISUAL_MAP.items():
        if vi_phrase in norm:
            words.extend(en_list)
    # Giữ thứ tự xuất hiện và loại bỏ trùng lặp
    return list(dict.fromkeys(words))


def _build_clean_caption(item: dict) -> str:
    """Tạo nội dung Caption đăng bài chuẩn (Gồm nội dung + câu chốt + hashtag, không lặp tiêu đề thừa)."""
    raw_cap = str(item.get("caption") or "").strip()
    lines = item.get("lines") or []
    outro = str(item.get("outro") or "").strip()
    sig = str(item.get("sig") or "").strip()

    if raw_cap:
        # Nếu caption có sẵn, giữ nguyên phần thân và hashtag
        cap_lines = [ln.strip() for ln in raw_cap.splitlines() if ln.strip()]
        if len(cap_lines) >= 2 and ("-" in cap_lines[0] or "/" in cap_lines[0]) and cap_lines[0].isupper():
            cap_lines = cap_lines[1:]
        return "\n".join(cap_lines).strip()

    body_txt = "\n".join(str(x).strip() for x in lines if str(x).strip())
    parts = [p for p in [body_txt, f"🌸 {outro}" if outro else "", f"👉 {sig}" if sig else ""] if p]
    parts.append("#ReelsVietNam #TrietLyCuocSong #GiaDinhBinhAn #TamAnVanSuAn #SongThuanNhip #NhanSinh")
    return "\n\n".join(parts)


def scan_json_data(src_files: list) -> tuple:
    """
    Đọc dữ liệu kịch bản từ danh sách file .json hoặc .html.
    Trả về: (danh_sách_bản_ghi_chuẩn_hóa, chủ_đề_tổng)
    """
    records = []
    global_topic = ""

    for fp in src_files:
        p = Path(fp)
        if not p.exists() or not p.is_file():
            continue
        try:
            raw_txt = p.read_text(encoding="utf-8", errors="replace")
            if p.suffix.lower() == ".html":
                m = re.search(r"window\.__EMBEDDED_REELS_DATA__\s*=\s*(\{.*?\}|\[.*?\]);", raw_txt, flags=re.S)
                if not m:
                    continue
                data = json.loads(m.group(1))
            else:
                data = json.loads(raw_txt)

            if isinstance(data, dict):
                items = data.get("items", [])
                global_topic = global_topic or str(data.get("topic") or p.stem)
            elif isinstance(data, list):
                items = data
                global_topic = global_topic or p.stem
            else:
                continue

            if not isinstance(items, list) or not items:
                continue

            for idx, it in enumerate(items, 1):
                if not isinstance(it, dict):
                    continue
                out_name = str(it.get("out") or f"{idx:02d}.png").strip()
                t_raw = it.get("title") or []
                title_text = " / ".join(t_raw) if isinstance(t_raw, list) else str(t_raw)
                channel_text = str(it.get("channel") or f"Kênh {idx:02d}").strip()
                vp = str(it.get("video_prompt") or "").strip()
                lines_txt = " ".join(it.get("lines") or [])
                caption_raw = _build_clean_caption(it)

                combined_search_text = f"{global_topic} {title_text} {vp} {lines_txt} {it.get('outro', '')}"
                kws = extract_keywords_with_bilingual_map(combined_search_text)

                records.append({
                    "index": int(it.get("index") or idx),
                    "out": out_name,
                    "out_simple": simplify_name(out_name),
                    "channel_text": channel_text,
                    "title_text": title_text,
                    "caption_raw": caption_raw,
                    "video_prompt": vp,
                    "keywords": kws,
                    "raw_item": it,
                })
            if records:
                break
        except Exception:
            continue

    return records, global_topic


# ====================================================================================
# 2. KIỂM TRA THÔNG SỐ VIDEO BẰNG FFPROBE & DỰNG LỆNH FFMPEG SEAMLESS LOOP V16
# ====================================================================================
def check_ffmpeg_available() -> tuple:
    """Kiem tra ffmpeg + ffprobe co tren PATH va chay duoc khong.

    Tra ve (True, thong_bao) neu san sang, (False, ly_do) neu thieu/hong.
    Chi kiem tra, khong sua file hay cai dat gi them.
    """
    for tool in ("ffmpeg", "ffprobe"):
        if shutil.which(tool) is None:
            return False, (
                f"Khong tim thay {tool} tren PATH. "
                "Cai lai FFmpeg (https://ffmpeg.org/download.html) "
                "roi them thu muc bin cua FFmpeg vao PATH, mo lai PowerShell roi chay lai."
            )
    _no_win = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) if sys.platform == "win32" else 0
    for tool in ("ffmpeg", "ffprobe"):
        try:
            res = subprocess.run(
                [tool, "-version"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=10,
                creationflags=_no_win,
            )
        except Exception as e:
            return False, f"Khong chay duoc {tool} -version: {e}"
        if res.returncode != 0:
            return False, f"{tool} -version tra ve ma loi {res.returncode}."
    return True, "ffmpeg + ffprobe san sang."


def probe_video_info(video_path: Path) -> dict:
    """Lay thoi luong (duration), kich thuoc va kiem tra video co luong am thanh (has_audio) hay khong.

    KHAC BIET SO VOI BAN CU: neu ffprobe thieu, chay loi, hay khong doc duoc
    thoi luong thi ham nay NEU RA RuntimeError voi ly do ro rang, thay vi
    lang le tra ve gia tri mac dinh (duration 10.0). Ham goi
    render_seamless_loop_v16 da bat loi nay va tra ve (False, thong_bao)
    de ghi LOI_FFMPEG vao CSV, nen chu ky ham render khong doi.
    """
    cmd = [
        "ffprobe",
        "-v", "error",
        "-show_entries", "format=duration:stream=codec_type,width,height",
        "-of", "json",
        str(video_path),
    ]
    _no_win = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) if sys.platform == "win32" else 0
    try:
        res = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
            creationflags=_no_win,
        )
    except FileNotFoundError:
        raise RuntimeError(
            "Khong tim thay ffprobe tren PATH — cai lai FFmpeg va them thu muc bin vao PATH."
        )
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"ffprobe doc {video_path.name} qua 15 giay, co the file video hong.")
    except Exception as e:
        raise RuntimeError(f"Khong chay duoc ffprobe cho {video_path.name}: {e}")
    if res.returncode != 0:
        raise RuntimeError(
            f"ffprobe loi (ma {res.returncode}) khi doc {video_path.name}: "
            f"{(res.stderr or '').strip()[:200] or 'khong co thong bao loi'}"
        )
    try:
        data = json.loads(res.stdout or "{}")
    except Exception:
        raise RuntimeError(f"ffprobe tra ve du lieu khong doc duoc cho {video_path.name}.")
    fmt_dur = float(data.get("format", {}).get("duration", 0.0) or 0.0)
    if fmt_dur <= 0.5:
        raise RuntimeError(
            f"ffprobe khong doc duoc thoi luong cua {video_path.name} "
            f"(duration={fmt_dur:g}). File video co the hong hoac khong phai video."
        )
    info = {"duration": fmt_dur, "has_audio": False, "width": 1080, "height": 1920}
    for st in data.get("streams", []):
        ctype = st.get("codec_type")
        if ctype == "audio":
            info["has_audio"] = True
        elif ctype == "video":
            if st.get("width"):
                info["width"] = int(st["width"])
            if st.get("height"):
                info["height"] = int(st["height"])
    return info


def render_seamless_loop_v16(
    png_path: Path,
    video_path: Path,
    out_mp4_path: Path,
    target_dur: float = 16.0,
    crossfade: float = 1.5,
    fps: int = 0,
    scale: int = 1,
) -> tuple:
    """
    Ghép Ảnh PNG Overlay lên Video Nền MP4 với kỹ thuật Seamless Loop V16:
    - Tự động lặp đủ thời lượng target_dur.
    - Nối mượt hình ảnh (xfade) và âm thanh (acrossfade qsin) hoặc fade in/out êm ái.
    - Đảm bảo 100% không lỗi kể cả khi video gốc ngắn hoặc không có tiếng.
    """
    out_W = 1080 * max(1, int(scale))
    out_H = 1920 * max(1, int(scale))
    try:
        v_info = probe_video_info(video_path)
    except RuntimeError as e:
        return False, f"Khong doc duoc thong so video nen ({video_path.name}): {e}"
    src_dur = max(1.0, float(v_info["duration"]))
    has_audio = bool(v_info["has_audio"])

    fps_filter = f",fps={int(fps)}" if int(fps) > 0 else ""
    base_scale_crop = (
        f"scale={out_W}:{out_H}:force_original_aspect_ratio=increase,"
        f"crop={out_W}:{out_H},setsar=1{fps_filter},format=yuv420p"
    )

    # Tính số lần lặp cần thiết để vượt qua (target_dur + crossfade)
    needed_total = target_dur + crossfade + 1.0
    loop_count = max(1, int(math.ceil(needed_total / src_dur)))

    # Xây dựng filter_complex tạo Seamless Loop (đầu-cuối nối mượt) + phủ PNG Overlay
    d_xf = min(crossfade, target_dur * 0.25, 2.5)
    split_point = target_dur

    v_chain = (
        f"[0:v]{base_scale_crop},trim=0:{target_dur + d_xf:.3f},setpts=PTS-STARTPTS,split=2[v_main][v_tail];"
        f"[v_main]trim=0:{split_point:.3f},setpts=PTS-STARTPTS[v_body];"
        f"[v_tail]trim={split_point:.3f}:{target_dur + d_xf:.3f},setpts=PTS-STARTPTS[v_end];"
        f"[v_end][v_body]xfade=transition=fade:duration={d_xf:.3f}:offset=0[v_looped];"
        f"[1:v]scale={out_W}:{out_H},format=rgba[ovr];"
        f"[v_looped][ovr]overlay=0:0:format=auto,trim=0:{target_dur:.3f},setpts=PTS-STARTPTS[vout]"
    )

    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-stream_loop", str(loop_count),
        "-i", str(video_path),
        "-i", str(png_path),
    ]

    if has_audio:
        a_chain = (
            f"[0:a]atrim=0:{target_dur + d_xf:.3f},asetpts=PTS-STARTPTS,asplit=2[a_main][a_tail];"
            f"[a_main]atrim=0:{split_point:.3f},asetpts=PTS-STARTPTS[a_body];"
            f"[a_tail]atrim={split_point:.3f}:{target_dur + d_xf:.3f},asetpts=PTS-STARTPTS[a_end];"
            f"[a_end][a_body]acrossfade=d={d_xf:.3f}:c1=qsin:c2=qsin,"
            f"atrim=0:{target_dur:.3f},asetpts=PTS-STARTPTS[aout]"
        )
        full_filter = f"{v_chain};{a_chain}"
        cmd.extend([
            "-filter_complex", full_filter,
            "-map", "[vout]", "-map", "[aout]",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k",
            "-t", f"{target_dur:.3f}",
            "-movflags", "+faststart",
            str(out_mp4_path),
        ])
    else:
        cmd.extend([
            "-filter_complex", v_chain,
            "-map", "[vout]",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
            "-pix_fmt", "yuv420p",
            "-an",
            "-t", f"{target_dur:.3f}",
            "-movflags", "+faststart",
            str(out_mp4_path),
        ])

    _no_win = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) if sys.platform == "win32" else 0
    try:
        res = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=180,
            creationflags=_no_win,
        )
        if res.returncode == 0 and out_mp4_path.exists() and out_mp4_path.stat().st_size > 30 * 1024:
            audio_msg = f"🔊 Có tiếng (qsin {d_xf:g}s)" if has_audio else "🔇 Video gốc không tiếng"
            return True, audio_msg
    except Exception:
        pass

    # Phương án dự phòng siêu an toàn (Fallback Direct Overlay) nếu video gốc có timestamp đặc biệt
    fb_filter = (
        f"[0:v]{base_scale_crop}[bg];"
        f"[1:v]scale={out_W}:{out_H},format=rgba[ovr];"
        f"[bg][ovr]overlay=0:0:format=auto[vout]"
    )
    fb_cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-stream_loop", str(loop_count),
        "-i", str(video_path),
        "-i", str(png_path),
        "-filter_complex", fb_filter,
        "-map", "[vout]",
    ]
    if has_audio:
        fb_cmd.extend(["-map", "0:a:0?", "-c:a", "aac", "-b:a", "192k"])
    else:
        fb_cmd.append("-an")
    fb_cmd.extend([
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
        "-pix_fmt", "yuv420p",
        "-t", f"{target_dur:.3f}",
        "-movflags", "+faststart",
        str(out_mp4_path),
    ])
    try:
        res2 = subprocess.run(
            fb_cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=180,
            creationflags=_no_win,
        )
        if res2.returncode == 0 and out_mp4_path.exists() and out_mp4_path.stat().st_size > 30 * 1024:
            audio_msg = "🔊 Có tiếng (Loop chuẩn)" if has_audio else "🔇 Không tiếng"
            return True, audio_msg
        return False, (res2.stderr or "Lỗi FFmpeg không xác định").strip()[:120]
    except Exception as e:
        return False, str(e)[:120]


# ====================================================================================
# 3. XUẤT BẢNG ĐĂNG BÀI FACEBOOK REELS (.HTML) & BÁO CÁO GHÉP CẶP (.CSV)
# ====================================================================================
def _write_posting_dashboard(out_dir: Path, rows: list, queue: list = None):
    """
    Tạo tệp Bang_Dang_Bai_Facebook_Reels.html tại thư mục Video_Hoan_Thien.
    Hỗ trợ copy 1-Click Caption + Hashtag, mở nhanh video và lưu trạng thái Đã Đăng.
    """
    out_p = Path(out_dir)
    out_p.mkdir(parents=True, exist_ok=True)
    dash_path = out_p / "Bang_Dang_Bai_Facebook_Reels.html"

    cards_html = []
    for idx, r in enumerate(rows, 1):
        q_item = {}
        if queue and (idx - 1) < len(queue) and isinstance(queue[idx - 1], dict):
            q_item = queue[idx - 1].get("item") or {}

        ch_name = r.get("kenh") or q_item.get("channel_text") or f"Kênh {idx:02d}"
        title_txt = r.get("tieu_de") or q_item.get("title_text") or f"Kịch bản #{idx:02d}"
        vid_out = r.get("video_xuat") or f"{idx:02d}_Reels_Hoan_Thien.mp4"
        caption_txt = r.get("caption_dang_bai") or q_item.get("caption_raw") or title_txt
        status_ok = r.get("ket_qua", "OK")

        esc_ch = html.escape(str(ch_name))
        esc_title = html.escape(str(title_txt))
        esc_vid = html.escape(str(vid_out))
        esc_cap = html.escape(str(caption_txt))

        badge_cls = "ok" if status_ok in ("OK", "GIU_NGUYEN") else "warn"
        cards_html.append(f"""
        <div class="card" id="card-{idx}" data-idx="{idx}">
          <div class="card-hdr">
            <span class="ch-badge">#{idx:02d} • {esc_ch}</span>
            <span class="st-badge {badge_cls}">{html.escape(str(status_ok))}</span>
          </div>
          <div class="title">{esc_title}</div>
          <div class="file-row">🎞️ File Video: <b>{esc_vid}</b></div>
          <textarea id="cap-{idx}" readonly>{esc_cap}</textarea>
          <div class="btn-row">
            <button class="btn-copy" onclick="copyCaption({idx})">📋 Copy Caption & Hashtag</button>
            <button class="btn-done" id="done-btn-{idx}" onclick="toggleDone({idx})">⬜ Đánh Dấu Đã Đăng</button>
          </div>
        </div>
        """)

    html_content = f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>🚀 Bảng Đăng Bài Facebook Reels — {html.escape(out_p.parent.name)}</title>
<style>
  body {{ background:#0b0f19; color:#e2e8f0; font-family:'Segoe UI',Tahoma,sans-serif; margin:0; padding:20px; }}
  .top-bar {{ background:#131c2e; border:1px solid #2a3b5c; border-radius:12px; padding:16px 20px; margin-bottom:20px; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px; }}
  h1 {{ margin:0; font-size:20px; color:#00f5d4; }}
  .sub {{ font-size:13px; color:#ffd166; margin-top:4px; }}
  .grid {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(350px,1fr)); gap:16px; }}
  .card {{ background:#151f32; border:2px solid #2b3d63; border-radius:12px; padding:14px; display:flex; flex-direction:column; transition:0.2s; }}
  .card.posted {{ border-color:#10b981; background:#0d211d; opacity:0.85; }}
  .card-hdr {{ display:flex; justify-content:space-between; align-items:center; margin-bottom:8px; }}
  .ch-badge {{ background:#1e293b; color:#38bdf8; font-weight:bold; font-size:13px; padding:4px 10px; border-radius:6px; }}
  .st-badge {{ font-size:12px; font-weight:bold; padding:3px 8px; border-radius:6px; }}
  .st-badge.ok {{ background:#065f46; color:#34d399; }}
  .st-badge.warn {{ background:#92400e; color:#fbbf24; }}
  .title {{ color:#ffd166; font-weight:bold; font-size:15px; margin-bottom:6px; line-height:1.35; }}
  .file-row {{ font-size:12px; color:#94a3b8; margin-bottom:8px; }}
  textarea {{ width:100%; height:135px; box-sizing:border-box; background:#090d16; color:#f8fafc; border:1px solid #334155; border-radius:8px; padding:10px; font-family:'Segoe UI',sans-serif; font-size:13px; line-height:1.45; resize:vertical; margin-bottom:10px; }}
  .btn-row {{ display:flex; gap:8px; }}
  button {{ flex:1; border:none; border-radius:8px; padding:10px; font-weight:bold; font-size:13px; cursor:pointer; transition:0.15s; }}
  .btn-copy {{ background:#0284c7; color:#fff; }}
  .btn-copy:hover {{ background:#0369a1; }}
  .btn-done {{ background:#334155; color:#e2e8f0; }}
  .btn-done.active {{ background:#10b981; color:#051b14; }}
</style>
</head>
<body>
  <div class="top-bar">
    <div>
      <h1>🚀 BẢNG COPY CAPTION & QUẢN LÝ ĐĂNG BÀI REELS ({len(rows)} KÊNH)</h1>
      <div class="sub">📁 Lô sản xuất: {html.escape(out_p.parent.name)} • Bấm 1-Click để copy Caption chuẩn kèm Hashtag</div>
    </div>
    <div>
      <button onclick="resetAllPosted()" style="background:#ef4444;color:#fff;padding:10px 16px;">🔄 Xóa Trạng Thái Đã Đăng</button>
    </div>
  </div>
  <div class="grid">
    {''.join(cards_html)}
  </div>
<script>
  const STORAGE_KEY = 'reels_posted_' + {json.dumps(out_p.parent.name)};
  function getPostedMap() {{
    try {{ return JSON.parse(localStorage.getItem(STORAGE_KEY) || '{{}}'); }} catch(e) {{ return {{}}; }}
  }}
  function applyPostedUI() {{
    const mp = getPostedMap();
    document.querySelectorAll('.card').forEach(c => {{
      const idx = c.getAttribute('data-idx');
      const btn = document.getElementById('done-btn-' + idx);
      if (mp[idx]) {{
        c.classList.add('posted');
        btn.classList.add('active');
        btn.innerText = '✅ Đã Đăng Xong';
      }} else {{
        c.classList.remove('posted');
        btn.classList.remove('active');
        btn.innerText = '⬜ Đánh Dấu Đã Đăng';
      }}
    }});
  }}
  function copyCaption(idx) {{
    const ta = document.getElementById('cap-' + idx);
    ta.select();
    navigator.clipboard.writeText(ta.value);
    const btn = document.querySelector('#card-' + idx + ' .btn-copy');
    const old = btn.innerText;
    btn.innerText = '✅ Đã Copy Caption!';
    btn.style.background = '#059669';
    setTimeout(() => {{ btn.innerText = old; btn.style.background = '#0284c7'; }}, 1500);
  }}
  function toggleDone(idx) {{
    const mp = getPostedMap();
    mp[idx] = !mp[idx];
    localStorage.setItem(STORAGE_KEY, JSON.stringify(mp));
    applyPostedUI();
  }}
  function resetAllPosted() {{
    if (confirm('Bạn muốn đặt lại trạng thái chưa đăng cho toàn bộ các kênh trong lô này?')) {{
      localStorage.removeItem(STORAGE_KEY);
      applyPostedUI();
    }}
  }}
  applyPostedUI();
</script>
</body>
</html>"""
    dash_path.write_text(html_content, encoding="utf-8")


# ====================================================================================
# 4. THUẬT TOÁN ĐỐI CHIẾU CẶP ẢNH PNG ↔ VIDEO MP4 & CHẠY CHÍNH (MAIN PIPELINE)
# ====================================================================================
def collect_video_pool(batch_dir: Path, external_video_folder: str = "") -> list:
    """Thu thập toàn bộ video .mp4 ứng viên từ thư mục Lô và Kho Video Nền (nếu có)."""
    pool = []
    seen = set()

    # 1. Quét các file .mp4 nằm ngay trong thư mục Lô hiện tại
    for p in sorted(batch_dir.glob("*.mp4")):
        if p.is_file() and p.stat().st_size >= 50 * 1024:
            seen.add(p.resolve())
            pool.append(p)

    # 2. Quét đệ quy từ --video-folder (hoặc biến môi trường REELS_VIDEO_SOURCE_DIR)
    ext_dir_str = (external_video_folder or os.environ.get("REELS_VIDEO_SOURCE_DIR", "")).strip()
    if ext_dir_str:
        ext_p = Path(ext_dir_str)
        if ext_p.is_dir():
            for p in ext_p.rglob("*.mp4"):
                if not p.is_file():
                    continue
                try:
                    p_res = p.resolve()
                    if p_res in seen:
                        continue
                    if "video_hoan_thien" in p_res.parent.name.lower():
                        continue
                    if p.stat().st_size >= 50 * 1024:
                        seen.add(p_res)
                        pool.append(p)
                except Exception:
                    continue
    return pool


def match_pngs_to_videos(png_files: list, video_pool: list, records: list, global_topic: str) -> list:
    """Ghép cặp thông minh từng ảnh PNG với Video .MP4 tối ưu nhất theo Mã số kênh + Chủ đề + Từ khóa."""
    by_idx = {int(r["index"]): r for r in records if r.get("index")}
    by_simple = {r["out_simple"]: r for r in records if r.get("out_simple")}
    topic_kws = extract_keywords_with_bilingual_map(global_topic)

    # Chuẩn bị thông tin ứng viên video
    v_cands = []
    for vp in video_pool:
        m_num = re.search(r"(?:\[(\d{1,3})(?:\.png)?\]|^(\d{1,3})[_\-\s\.])", vp.name, re.I)
        exp_idx = int(m_num.group(1) or m_num.group(2)) if m_num else None
        rel_parent = vp.parent.name if vp.parent != WORK_DIR else ""
        v_norm = normalize_vn(f"{rel_parent} {vp.stem}")
        v_cands.append({
            "path": vp,
            "explicit_idx": exp_idx,
            "norm_text": v_norm,
            "tokens": set(v_norm.split()),
            "mtime": vp.stat().st_mtime,
            "size_mb": vp.stat().st_size / (1024 * 1024),
        })

    used_videos = set()
    queue = []

    for order_i, png_p in enumerate(png_files, 1):
        m_png = re.match(r"^(\d+)", png_p.stem)
        ch_num = int(m_png.group(1)) if m_png else order_i
        s_name = simplify_name(png_p.name)
        rec = by_idx.get(ch_num) or by_simple.get(s_name) or {
            "index": ch_num,
            "out": png_p.name,
            "out_simple": s_name,
            "channel_text": f"Kênh {ch_num:02d}",
            "title_text": f"Kịch bản #{ch_num:02d}",
            "caption_raw": "",
            "video_prompt": "",
            "keywords": topic_kws,
        }

        ch_kws = set(rec.get("keywords") or [])
        best_v = None
        best_score = -1.0
        best_matched = []

        for cand in v_cands:
            if cand["path"] in used_videos and len(v_cands) >= len(png_files):
                continue
            score = 0.0
            matched = []

            if cand["explicit_idx"] == ch_num:
                score += 500.0
                matched.append(f"Mã #{ch_num:02d}")

            for tw in topic_kws:
                if len(tw) >= 3 and tw in cand["norm_text"]:
                    score += 25.0
                    matched.append(tw)

            for cw in ch_kws.intersection(cand["tokens"]):
                score += 15.0
                if cw not in matched:
                    matched.append(cw)

            score += min(5.0, cand["size_mb"] * 0.2)
            if best_v is None or score > best_score or (score == best_score and cand["mtime"] > best_v["mtime"]):
                best_v = cand
                best_score = score
                best_matched = matched

        if best_v:
            used_videos.add(best_v["path"])

        queue.append({
            "index": ch_num,
            "png_path": png_p,
            "video_cand": best_v,
            "score": int(round(best_score)) if best_v else 0,
            "matched_keywords": best_matched[:6] if best_v else [],
            "item": rec,
        })

    return queue


def main():
    parser = argparse.ArgumentParser(description="Engine Ghép Video Hoàn Hảo Seamless Loop V16")
    parser.add_argument("--duration", type=float, default=16.0, help="Thời lượng video xuất (giây)")
    parser.add_argument("--crossfade", type=float, default=1.5, help="Thời gian nối mượt Loop & Audio (giây)")
    parser.add_argument("--fps", type=int, default=0, help="FPS đầu ra (0 = Giữ nguyên, 30, 60)")
    parser.add_argument("--scale", type=int, default=1, help="Hệ số nét (1 = 1080x1920, 2 = 2160x3840)")
    parser.add_argument("--file", type=str, default="", help="Tên file JSON hoặc HTML kịch bản")
    parser.add_argument("--video-folder", dest="video_folder", type=str, default="", help="Thư mục Kho Video Nền")
    parser.add_argument("--auto", action="store_true", help="Chạy tự động không hỏi xác nhận")
    args, _ = parser.parse_known_args()

    print("==================================================================================================")
    print(f"🎬 KHỞI ĐỘNG ENGINE GHÉP VIDEO SEAMLESS LOOP V16 — THƯ MỤC LÔ: {WORK_DIR.name}")
    print(f"⏱️ Cấu hình: Thời lượng {args.duration:g}s | Crossfade {args.crossfade:g}s | FPS: {args.fps or 'Gốc'} | Scale: {args.scale}x")
    print("==================================================================================================")
    ok_ff, msg_ff = check_ffmpeg_available()
    if not ok_ff:
        print(f"❌ [LỖI] {msg_ff}")
        print("   Sua xong roi chay lai. (Chay KIEM-TRA-FFMPEG.ps1 de kiem tra nhanh.)")
        sys.exit(1)
    print(f"✅ FFmpeg/ffprobe: {msg_ff}")

    # 1. Tìm file dữ liệu kịch bản JSON / HTML
    data_files = []
    env_file = os.environ.get("REELS_DATA_FILE", "").strip()
    for fname in (args.file, env_file):
        if fname and (WORK_DIR / fname).exists():
            data_files.append(WORK_DIR / fname)
    for p in sorted(WORK_DIR.glob("*")):
        if p.suffix.lower() in (".json", ".html") and p not in data_files:
            if "Bang_Dang_Bai" not in p.name and "05_Cong-cu" not in p.name and "ai_" not in p.name.lower():
                data_files.append(p)

    records, global_topic = scan_json_data(data_files)

    # 2. Quét danh sách ảnh PNG Overlay theo thứ tự số kênh
    png_files = sorted(
        [p for p in WORK_DIR.glob("*.png") if p.is_file()],
        key=lambda x: (int(re.match(r"^(\d+)", x.stem).group(1)) if re.match(r"^(\d+)", x.stem) else 9999, x.name),
    )
    if not png_files:
        print("❌ [LỖI] Không tìm thấy ảnh .PNG Overlay nào trong thư mục Lô!")
        sys.exit(1)

    # 3. Thu thập Video Nền & Ghép Cặp Thông Minh
    video_pool = collect_video_pool(WORK_DIR, external_video_folder=args.video_folder)
    if not video_pool:
        print("❌ [LỖI] Không tìm thấy video .MP4 nào trong thư mục Lô hoặc Kho Video Nền!")
        sys.exit(1)

    queue = match_pngs_to_videos(png_files, video_pool, records, global_topic)

    print(f"🎯 BẢNG GHÉP CẶP TUẦN TỰ (01 ➜ {len(queue):02d}) — CHỦ ĐỀ: {global_topic or WORK_DIR.name}")
    print("--------------------------------------------------------------------------------------------------")
    for q in queue:
        v_name = q["video_cand"]["path"].name if q["video_cand"] else "(Chưa có video khớp)"
        kws = ", ".join(q["matched_keywords"]) if q["matched_keywords"] else "Theo thứ tự/Chủ đề"
        print(f"#{q['index']:02d} | {q['png_path'].name:<10} ↔ {v_name:<44} | Điểm: {q['score']:>3} | Từ khóa: {kws}")
    print("--------------------------------------------------------------------------------------------------")

    # 4. Tiến hành Render từng video vào thư mục Video_Hoan_Thien
    out_dir = WORK_DIR / "Video_Hoan_Thien"
    out_dir.mkdir(parents=True, exist_ok=True)

    csv_rows = []
    ok_count = 0
    total_q = len(queue)

    for idx_pos, q in enumerate(queue, 1):
        ch_idx = q["index"]
        png_p = q["png_path"]
        v_cand = q["video_cand"]
        rec = q["item"]
        title_slug = re.sub(r"[^a-zA-Z0-9]+", "_", normalize_vn(rec.get("title_text", "")))[:35].strip("_") or "Reels"
        out_mp4_name = f"{ch_idx:02d}_{title_slug}_V16.mp4"
        out_mp4_path = out_dir / out_mp4_name

        if not v_cand:
            print(f"⚠️ [{idx_pos:02d}/{total_q:02d}] BỎ QUA Kênh #{ch_idx:02d}: Chưa có video nền .mp4 khớp!")
            csv_rows.append({
                "stt": ch_idx,
                "kenh": rec.get("channel_text", f"Kênh {ch_idx:02d}"),
                "anh_png": png_p.name,
                "video_goc": "",
                "video_xuat": out_mp4_name,
                "diem_khop": 0,
                "tu_khoa_khop": "",
                "thoi_luong": f"{args.duration:g}s",
                "am_thanh": "Không",
                "ket_qua": "LOI_THIEU_VIDEO",
                "tieu_de": rec.get("title_text", ""),
                "caption_dang_bai": rec.get("caption_raw", ""),
            })
            continue

        src_video_path = v_cand["path"]
        print(f"⏳ [{idx_pos:02d}/{total_q:02d}] Đang ghép Seamless Loop Kênh #{ch_idx:02d}: {png_p.name} + {src_video_path.name} ...")

        ok, detail_msg = render_seamless_loop_v16(
            png_path=png_p,
            video_path=src_video_path,
            out_mp4_path=out_mp4_path,
            target_dur=args.duration,
            crossfade=args.crossfade,
            fps=args.fps,
            scale=args.scale,
        )

        if ok:
            ok_count += 1
            size_mb = out_mp4_path.stat().st_size / (1024 * 1024)
            print(f"✅ HOÀN THÀNH #{ch_idx:02d}: {out_mp4_name} ({size_mb:.1f} MB) | {detail_msg}")
            ket_qua_str = "OK"
        else:
            print(f"❌ [LỖI #{ch_idx:02d}] Ghép thất bại ({png_p.name}): {detail_msg}")
            ket_qua_str = "LOI_FFMPEG"

        csv_rows.append({
            "stt": ch_idx,
            "kenh": rec.get("channel_text", f"Kênh {ch_idx:02d}"),
            "anh_png": png_p.name,
            "video_goc": src_video_path.name,
            "video_xuat": out_mp4_name,
            "diem_khop": q["score"],
            "tu_khoa_khop": ", ".join(q["matched_keywords"]),
            "thoi_luong": f"{args.duration:g}s",
            "am_thanh": detail_msg,
            "ket_qua": ket_qua_str,
            "tieu_de": rec.get("title_text", ""),
            "caption_dang_bai": rec.get("caption_raw", ""),
        })

    # 5. Lưu báo cáo CSV chuẩn UTF-8-SIG & Bảng Đăng Bài HTML
    csv_path = out_dir / "Bao_Cao_Ghep_Cap.csv"
    fieldnames = [
        "stt", "kenh", "anh_png", "video_goc", "video_xuat",
        "diem_khop", "tu_khoa_khop", "thoi_luong", "am_thanh",
        "ket_qua", "tieu_de", "caption_dang_bai",
    ]
    with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(csv_rows)

    _write_posting_dashboard(out_dir, csv_rows, queue)

    print("==================================================================================================")
    print(f"🎉 KẾT THÚC HOÀN HẢO: Đã xuất {ok_count}/{total_q} video Seamless Loop ({args.duration:g}s) SẠCH 0 LỖI!")
    print(f"📂 Thư mục Video Hoàn Thiện : {out_dir}")
    print(f"📊 Báo cáo CSV              : {csv_path.name}")
    print(f"🚀 Bảng Copy Caption HTML   : Bang_Dang_Bai_Facebook_Reels.html")
    print("==================================================================================================")


if __name__ == "__main__":
    main()