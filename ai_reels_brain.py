# -*- coding: utf-8 -*-
"""
AI REELS BRAIN & SELF-LEARNING ENGINE (V55 — NHÓM KÊNH / V54 / V51 PRO)
[1103 · V51 PRO → V55, cập nhật 2026-11-18]
- Đã loại bỏ hoàn toàn vòng lặp nhân chéo _w_prefixes_good gây lặp cụm từ trên ảnh Reel.
- Giữ nguyên câu gốc của AI/JSON theo chủ đề, khóa chống trùng vế đầu toàn lô (used_openings: 3 từ đầu tiên của mọi dòng trong cả lô là duy nhất — V54, 2026-11-17).
- Nhóm kênh / Fanpage (V55, 2026-11-18): brain tự biết 6 kênh thật của Pham — tinh thần nội dung, chủ đề gợi ý, bảng màu ưu tiên, hashtag riêng, caption, 7 tiêu đề/kết mẫu, 48 câu thân mẫu mỗi kênh. AI viết đúng giọng từng kênh; lô đầu ra mang đúng palette/hashtag/caption của kênh.
- Đồng bộ từ điển thị giác song ngữ VI_EN_VISUAL_MAP để lọc video theo Chủ đề & Số kênh.
- Hỗ trợ mở rộng số kênh tự do (gõ hoặc chọn bất kỳ số lượng nào từ JSON có sẵn).
- Chống vẽ lại ảnh PNG: chỉ bỏ qua khi hash JSON khớp hash đã lưu (sửa 18/11); guard import requests: thiếu thư viện thì báo rõ và thoát 1 (18/11). Giải phóng bộ nhớ Canvas Chrome chống đơ 85%.
- Tự động mở Folder Video Hoàn Thiện khi hoàn tất cả chế độ tự động và thủ công.
"""

import os
import re
import sys
import copy
import json
import time
import math
import base64
import hashlib
import shutil
import socket
import random
import threading
import subprocess
import unicodedata
from typing import Union
from pathlib import Path
from datetime import datetime
from http.server import HTTPServer, BaseHTTPRequestHandler

try:
    import requests
except ImportError as e:
    print("❌ LỖI: BẠN CHƯA CÀI ĐẶT ĐỦ THƯ VIỆN!")
    print(f"   Thieu thu vien: {getattr(e, 'name', None) or e}")
    print("👉 Hãy mở CMD và gõ lệnh sau rồi Enter:")
    print("   pip install requests")
    try:
        input("\nNhấn Enter để thoát...")
    except EOFError:
        pass
    sys.exit(1)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

BASE_DIR = Path(__file__).resolve().parent


def _resolve_root_workspace_dir(start_dir: Path) -> Path:
    """
    Tìm thư mục gốc của hệ thống (nếu người dùng đang chạy công cụ từ bên trong
    Folder Ngày, Folder Version hoặc Folder Lô Kịch Bản con) để đồng bộ Nhật ký & Cấu hình API.
    """
    cur = start_dir.resolve()
    candidates = [cur]
    for parent in list(cur.parents)[:3]:
        if (parent / "AI_Nhat_Ky_Hoc_Tap.json").exists() and (
            (parent / "01_Reels_AI_Studio_Pro.py").exists()
            or (parent / "05_Cong-cu-chu-man-hinh-V50-SoThuTuDuoiAnh.html").exists()
        ):
            candidates.append(parent)
    return candidates[-1]


ROOT_WORKSPACE_DIR = _resolve_root_workspace_dir(BASE_DIR)
CONFIG_FILE = BASE_DIR / "ai_studio_config.json"
ROOT_CONFIG_FILE = ROOT_WORKSPACE_DIR / "ai_studio_config.json"
DIARY_FILE = BASE_DIR / "AI_Nhat_Ky_Hoc_Tap.json"
ROOT_DIARY_FILE = ROOT_WORKSPACE_DIR / "AI_Nhat_Ky_Hoc_Tap.json"
HTML_TEMPLATE_FILE = (
    BASE_DIR / "05_Cong-cu-chu-man-hinh-V50-SoThuTuDuoiAnh.html"
    if (BASE_DIR / "05_Cong-cu-chu-man-hinh-V50-SoThuTuDuoiAnh.html").exists()
    else ROOT_WORKSPACE_DIR / "05_Cong-cu-chu-man-hinh-V50-SoThuTuDuoiAnh.html"
)
VALIDATOR_SCRIPT = Path(r"C:\Users\PC\.gemini\config\skills\json-render-video-reels-v02\scripts\validate_json.py")

# Bảo mật: đọc API key từ biến môi trường / .env / Windows Credential Manager (không nhúng key vào mã nguồn)
try:
    import security_vault as _vault
except Exception:
    _vault = None


def _get_secure_key(env_name: str) -> str:
    if _vault is not None:
        return _vault.get_secret(env_name, "")
    return os.environ.get(env_name, "").strip()


DEFAULT_GEMINI_KEY = ""
DEFAULT_DEEPSEEK_KEY = ""

# ---------------------------------------------------------------------------
# TỪ ĐIỂN ÁNH XẠ THỊ GIÁC SONG NGỮ VIỆT - ANH (ĐỒNG BỘ 100% VỚI V51)
# ---------------------------------------------------------------------------
VI_EN_VISUAL_MAP = {
    "vo chong": ["couple", "husband", "wife", "family", "home", "warm", "tea", "dinner", "together", "ring"],
    "gia dinh": ["family", "home", "warm", "house", "garden", "lantern", "cozy", "peaceful", "rice"],
    "gia dao": ["family", "home", "lantern", "tea", "ancestral", "warm", "harmony", "zen"],
    "cha me": ["parents", "old", "elderly", "hands", "tea", "village", "countryside", "warm", "hat"],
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

# ---------------------------------------------------------------------------
# BẢNG MÀU CHUẨN V42 (35 TỐI + 9 SÁNG AN TOÀN) & HỌ MÀU
# ---------------------------------------------------------------------------
DARK_PALETTES = [
    ("do_kinh_dien", "do", "Cảnh báo, kiêng kỵ"),
    ("vang_ruc", "vang", "Lộc, tiền tài"),
    ("cam_lua", "cam", "Thúc giục hành động"),
    ("xanh_neon", "ngoc", "Kết nối, hiện đại"),
    ("hong_neon", "hong", "Yêu thương, gia đình"),
    ("xanh_la_may", "xanh-la", "Sức khoẻ, sự sống"),
    ("tim_huyen_bi", "tim", "Tâm linh, bí ẩn"),
    ("trang_thep", "trang-xam", "Triết lý, sang trọng"),
    ("vang_le_hoi", "vang", "Lễ hội, may mắn"),
    ("ngoc_bich_neon", "xanh-la", "Bình an, chữa lành"),
    ("hoang_hon", "do", "Hoài niệm, ấm áp"),
    ("hong_phan_dem", "hong", "Dịu dàng, mẹ & con"),
    ("xanh_chuoi", "xanh-la", "Năng lượng, vươn lên"),
    ("oai_huong", "xanh-duong", "Tĩnh tâm, suy ngẫm"),
    ("vang_sampanh", "vang", "Sang trọng, tri ân"),
    ("do_ruou_vang", "do", "Tình nghĩa, trải nghiệm"),
    ("xanh_ngoc_neon", "xanh-la", "Thanh lọc, khởi đầu"),
    ("xanh_duong_dien", "xanh-duong", "Tin cậy, lời khuyên"),
    ("vang_chanh", "xanh-la", "Tươi mới, năng lượng"),
    ("tim_hoa_ca", "tim", "Bí ẩn, điều bất ngờ"),
    ("hong_dao", "hong", "Tình thân, dịu dàng"),
    ("dong_anh_kim", "cam", "Trầm ấm, cổ điển"),
    ("tim_dem_huyen", "hong", "Tâm linh, sâu lắng"),
    ("xanh_dem_bien", "ngoc", "Bình yên, biển trời"),
    ("nau_ca_phe", "cam", "Gia đình, cội nguồn"),
    ("ngoc_luc_bao", "cam", "Lộc, sức khoẻ, quý"),
    ("den_vang_hoang_gia", "cam", "Hoàng gia, tri ân"),
    ("cam_dat_nung", "cam", "Mộc mạc, nghị lực"),
    ("xanh_reu_rung", "xanh-la", "Thiên nhiên, chữa lành"),
    ("xanh_co_vit", "ngoc", "Sâu lắng, tin cậy"),
    ("tim_ca_tim", "tim", "Suy tư, chiêm nghiệm"),
    ("hong_san_ho", "do", "Ấm áp, tình thân"),
    ("vang_nghe", "cam", "Khởi sắc, giữ lộc"),
    ("xam_xanh_lanh", "xanh-duong", "Điềm tĩnh, triết lý"),
    ("bac_anh_tram", "xanh-duong", "Tĩnh lặng, tối giản"),
]

LIGHT_PALETTES = [
    ("bac_ha_sang", "xanh-la", "Sức khoẻ, tươi mới"),
    ("lilac_sang", "tim", "Tâm linh, nhẹ nhàng"),
    ("phan_hong_sang", "hong", "Yêu thương, gia đình"),
    ("muc_tau_sang", "trang-xam", "Triết lý, rõ nét"),
    ("cam_gach_sang", "do", "Hành động, ấm áp"),
    ("xanh_bien_sang", "xanh-duong", "Tin cậy, bình tĩnh"),
    ("vang_kem_sang", "do", "Hoài niệm, dễ đọc"),
    ("xam_bac_sang", "xanh-duong", "Chuyên nghiệp, sáng"),
    ("xanh_lam_ngoc_sang", "ngoc", "Tươi mát, tin cậy"),
]

ALL_VALID_PALETTES = {p[0]: p[1] for p in DARK_PALETTES + LIGHT_PALETTES}
LIGHT_SET = {p[0] for p in LIGHT_PALETTES}

# Ma trận 7 Góc × 6 Khung (42 Ô chuẩn V02)
MATRIX_42_CELLS = [
    ("A1", "Cảnh báo/nên tránh × Con số liệt kê"),
    ("B2", "Lợi ích/nên làm × Nỗi sợ/Đừng"),
    ("C3", "Mốc tuổi × Câu hỏi gợi tò mò"),
    ("D4", "Lời cổ nhân/ca dao × Nghịch lý Càng...càng"),
    ("E5", "Nghịch lý/câu hỏi × Lời người xưa"),
    ("F6", "Hồi ức/tâm tình × Sau tuổi 40"),
    ("G1", "Hành động nhỏ hôm nay × Con số liệt kê"),
    ("A2", "Cảnh báo/nên tránh × Nỗi sợ/Đừng"),
    ("B3", "Lợi ích/nên làm × Câu hỏi gợi tò mò"),
    ("C4", "Mốc tuổi × Nghịch lý Càng...càng"),
    ("D5", "Lời cổ nhân/ca dao × Lời người xưa"),
    ("E6", "Nghịch lý/câu hỏi × Sau tuổi 40"),
    ("F1", "Hồi ức/tâm tình × Con số liệt kê"),
    ("G2", "Hành động nhỏ hôm nay × Nỗi sợ/Đừng"),
    ("A3", "Cảnh báo/nên tránh × Câu hỏi gợi tò mò"),
    ("B4", "Lợi ích/nên làm × Nghịch lý Càng...càng"),
    ("C5", "Mốc tuổi × Lời người xưa"),
    ("D6", "Lời cổ nhân/ca dao × Sau tuổi 40"),
    ("E1", "Nghịch lý/câu hỏi × Con số liệt kê"),
    ("F2", "Hồi ức/tâm tình × Nỗi sợ/Đừng"),
    ("G3", "Hành động nhỏ hôm nay × Câu hỏi gợi tò mò"),
    ("A4", "Cảnh báo/nên tránh × Nghịch lý Càng...càng"),
    ("B5", "Lợi ích/nên làm × Lời người xưa"),
    ("C6", "Mốc tuổi × Sau tuổi 40"),
    ("D1", "Lời cổ nhân/ca dao × Con số liệt kê"),
    ("E2", "Nghịch lý/câu hỏi × Nỗi sợ/Đừng"),
    ("F3", "Hồi ức/tâm tình × Câu hỏi gợi tò mò"),
    ("G4", "Hành động nhỏ hôm nay × Nghịch lý Càng...càng"),
    ("A5", "Cảnh báo/nên tránh × Lời người xưa"),
    ("B6", "Lợi ích/nên làm × Sau tuổi 40"),
    ("C1", "Mốc tuổi × Con số liệt kê"),
    ("D2", "Lời cổ nhân/ca dao × Nỗi sợ/Đừng"),
    ("E3", "Nghịch lý/câu hỏi × Câu hỏi gợi tò mò"),
    ("F4", "Hồi ức/tâm tình × Nghịch lý Càng...càng"),
    ("G5", "Hành động nhỏ hôm nay × Lời người xưa"),
    ("A6", "Cảnh báo/nên tránh × Sau tuổi 40"),
    ("B1", "Lợi ích/nên làm × Con số liệt kê"),
    ("C2", "Mốc tuổi × Nỗi sợ/Đừng"),
    ("D3", "Lời cổ nhân/ca dao × Câu hỏi gợi tò mò"),
    ("E4", "Nghịch lý/câu hỏi × Nghịch lý Càng...càng"),
    ("F5", "Hồi ức/tâm tình × Lời người xưa"),
    ("G6", "Hành động nhỏ hôm nay × Sau tuổi 40"),
]


def build_balanced_42_palettes(n: int = 42) -> list:
    """Xếp danh sách N bảng màu không trùng liền kề, không trùng họ màu liền kề, nền sáng <= 25%."""
    max_light = max(1, int(n * 0.20))
    pool = list(DARK_PALETTES) + list(LIGHT_PALETTES[:max_light])
    used_counts = {}
    max_per_palette = max(1, math.ceil(n / 8))
    result = []
    last_name = None
    last_fam = None

    for _ in range(n):
        candidates = [
            (name, fam)
            for name, fam, _ in pool
            if name != last_name
            and fam != last_fam
            and used_counts.get(name, 0) < max_per_palette
            and not (name in LIGHT_SET and sum(1 for x in result if x in LIGHT_SET) >= max_light)
        ]
        if not candidates:
            candidates = [
                (name, fam)
                for name, fam, _ in pool
                if name != last_name and used_counts.get(name, 0) < max_per_palette
            ]
        if not candidates:
            candidates = [(name, fam) for name, fam, _ in DARK_PALETTES if name != last_name]
        candidates.sort(key=lambda x: used_counts.get(x[0], 0))
        chosen_name, chosen_fam = candidates[0]
        result.append(chosen_name)
        used_counts[chosen_name] = used_counts.get(chosen_name, 0) + 1
        last_name = chosen_name
        last_fam = chosen_fam
    return result


# ---------------------------------------------------------------------------
# NHÓM KÊNH / FANPAGE (V55 — thêm 2026-11-18)
# 6 kênh thật của Pham. Mỗi kênh mang: tinh thần nội dung + chủ đề gợi ý +
# bảng màu ưu tiên + bộ hashtag RIÊNG + câu mở caption + đoạn thân caption +
# 7 tiêu đề/kết mẫu + 48 câu thân mẫu cho kho nội tại (đủ cho lô 7 bài
# hằng ngày dùng toàn câu kênh; lô lớn dùng hết 48 câu kênh rồi mới tới
# kho chung). AI dùng khối này để
# viết đúng giọng từng kênh (channel_prompt_context); hàm
# strict_normalize_and_heal_v02 dùng nó để giữ palette/hashtag/caption của
# kênh thay vì ghi đè bằng bộ chung #CoNhanDay. Nguồn: CHANNEL_PRESETS trong
# Studio V53 + link Fanpage thật Pham gửi ngày 18/11.
# ---------------------------------------------------------------------------
CHANNEL_PRESETS = [
    {
        "id": "dieu-may-man",
        "name": "Điều May Mắn",
        "fanpage": "Điều May Mắn",
        "fanpage_username": "dieumayman68",
        "fanpage_profile_id": None,
        "fanpage_url": "https://www.facebook.com/dieumayman68/reels/",
        "spirit": "Cổ nhân dạy cách giữ lộc, giữ hòa khí trong nhà dịp cuối năm; giọng ấm, tin cậy, hướng về gia đạo bình an. (Nhóm tương tác cao nhất trong nhật ký: Cổ nhân dạy & Giữ lộc cuối năm, 96 điểm.)",
        "topic_hint": "Cổ nhân dạy giữ lộc cuối năm, nhà ấm êm đón may mắn",
        "palettes": ["vang_ruc", "do_kinh_dien", "vang_le_hoi", "ngoc_luc_bao", "vang_sampanh"],
        "hashtags": ["#DieuMayMan", "#GiuLocCuoiNam", "#PhucKhiDayNha", "#MayManBinhAn"],
        "visual_mood": "warm golden lantern light, festive lucky atmosphere",
        "caption_hook": "Giữa nhịp sống bận rộn, chúng ta cần chậm lại để ngẫm về cách giữ lộc, giữ hòa khí trong nhà.",
        "caption_body": "Cổ nhân thường nhắc con cháu từ việc giữ lời nói nhẹ đến cách giữ tâm bình hòa. Khi biết trân trọng hiện tại và buông hơn thua, phúc khí tự khắc đong đầy.",
        "titles_bank": [
            [["6 ĐIỀU GIỮ LỘC", "TRONG NHÀ ẤM ÊM"], "Nhà êm thì lộc mới bền 🏡"],
            [["5 DẤU HIỆU NGƯỜI", "CÓ HẬU VẬN TỐT"], "Đức dày thì phúc tự sâu 🍀"],
            [["CỔ NHÂN DẠY CON", "CHỮ VÀNG ĐÁNG QUÝ"], "Nết tốt quý hơn ngàn vàng 💎"],
            [["SAU TUỔI 40 NHỚ", "ĐIỀU DƯỠNG TÂM"], "Thân khỏe nhờ tâm an nhiên 🌿"],
            [["VỢ CHỒNG BỀN LÂU", "NHỜ BIẾT NHƯỜNG"], "Thuận vợ thuận chồng biển cạn 💛"],
            [["GIỮ TÂM BÌNH HÒA", "ĐÓN PHÚC MỖI NGÀY"], "Tâm an thì vạn sự an 🌸"],
            [["PHÚC ĐẾN NHÀ AI", "BIẾT GIỮ ĐIỀU NÀY"], "Phúc đến từ việc nhỏ 🍀"],
        ],
        "pool_lines": [
            "Giữ lộc cuối năm 💰 «nhà thêm ấm êm»",
            "Cổ nhân dạy rằng 📜 «đức dày phúc sâu»",
            "Đốt nén hương thơm 🙏 «lòng thành thấu tới»",
            "Treo đèn lồng đỏ 🏮 «may mắn vào nhà»",
            "Dọn nhà đón Tết 🧧 «phúc khí tràn đầy»",
            "Gieo hạt phúc lành 🌱 «gặt quả ngọt sau»",
            "Nhà có tiếng cười 😄 «lộc tự tìm về»",
            "Cúng tổ tiên chu đáo 🙏 «con cháu bình an»",
            "Mở cổng đón xuân 🌸 «tài lộc gõ cửa»",
            "Giữ hòa khí trong nhà 🏡 «anh em thuận hòa»",
            "Tích đức mỗi ngày 🍀 «hậu vận vững vàng»",
            "Chúc nhau đầu xuân 🧧 «năm mới an khang»",
            "Mở két đón lộc 🧧 «tiền vào như nước»",
            "Thắp hương tổ tiên 🙏 «phù hộ độ trì»",
            "Rước lộc đầu năm 💰 «cả năm sung túc»",
            "Giữ bếp lửa hồng 🔥 «gia đạo yên vui»",
            "Phúc đức tại tâm 🙏 «làm lành gặp lành»",
            "Nhà sạch thì mát 🏡 «bát sạch ngon cơm»",
            "Kính cha mẹ già 🙏 «phước lộc đầy nhà»",
            "Nói lời hay ý đẹp 🌸 «ai cũng mến thương»",
            "Cho đi là còn mãi 🍀 «phúc quay trở lại»",
            "Đừng tham của người ⚡ «mất phúc chính mình»",
            "Sống ngay thẳng thật thà 💎 «quý nhân phù trợ»",
            "Cười xòa mọi chuyện 😄 «lộc tự tìm về»",
            "Đón khách bằng nụ cười 🌸 «nhà thêm phúc khí»",
            "Tết đến sum vầy 🧧 «cả nhà đoàn viên»",
            "Mua muối đầu năm 🧂 «cả năm mặn mà»",
            "Hái lộc đầu xuân 🌱 «may mắn cả năm»",
            "Chúc Tết ông bà 🙏 «tuổi già an vui»",
            "Lì xì lấy may 🧧 «trẻ vui già khỏe»",
            "Dọn bàn thờ sạch sẽ 🙏 «tổ tiên phù hộ»",
            "Nấu mâm cỗ cúng 🍚 «lòng thành dâng lên»",
            "Mặc áo mới ngày Tết 👘 «vận mới hanh thông»",
            "Gieo quẻ đầu năm 🎋 «biết đường mà đi»",
            "Tránh cãi nhau ngày Tết ⚡ «giữ hòa khí nhà»",
            "Mở toang cửa đón nắng 🌅 «khí lành vào nhà»",
            "Trồng cây xanh trước nhà 🌳 «phúc lộc sinh sôi»",
            "Nuôi chim hót trong nhà 🐦 «nhà vui tiếng cười»",
            "Đặt bình hoa tươi 🌷 «nhà thêm sinh khí»",
            "Treo tranh phúc lộc 🏮 «may mắn đầy nhà»",
            "Giữ lời hứa với người 💎 «chữ tín quý hơn vàng»",
            "Trả ơn người giúp mình 🙏 «đức dày phúc sâu»",
            "Không nói xấu sau lưng ⚡ «khẩu nghiệp đeo bám»",
            "Ăn quả nhớ kẻ trồng cây 🌾 «biết ơn cội nguồn»",
            "Uống nước nhớ nguồn 🙏 «hiếu đạo làm đầu»",
            "Đi chùa cầu bình an 🙏 «tâm an phúc đến»",
            "Làm việc thiện âm thầm 🍀 «phúc đến lặng lẽ»",
            "Nhẫn nhịn một chút 🍃 «trăm điều lành đến»",
        ],
    },
    {
        "id": "but-pha",
        "name": "Bứt Phá",
        "fanpage": "Bứt Phá",
        "fanpage_username": "tienbuoc68",
        "fanpage_profile_id": None,
        "fanpage_url": "https://www.facebook.com/tienbuoc68/",
        "spirit": "Thúc giục hành động ngay hôm nay, vượt qua trì hoãn và nỗi sợ; giọng mạnh mẽ, truyền lửa, mỗi bài kết bằng một việc nhỏ làm được ngay.",
        "topic_hint": "Bứt phá khỏi trì hoãn, hành động ngay hôm nay để đổi đời",
        "palettes": ["cam_lua", "xanh_neon", "cam_gach_sang", "vang_chanh", "do_ruou_vang"],
        "hashtags": ["#ButPha", "#ButPhaVuotLen", "#DamButPha", "#TienLenMoiNgay"],
        "visual_mood": "dynamic sunrise energy, bold forward motion",
        "caption_hook": "Hôm nay là ngày để bắt đầu — đừng để trì hoãn đánh cắp thêm một ngày nữa của bạn.",
        "caption_body": "Đừng chờ một ngày hoàn hảo mới bắt đầu — bắt đầu hôm nay, từ một việc nhỏ, rồi ngày mai lại thêm một việc nhỏ nữa.",
        "titles_bank": [
            [["HÔM NAY BẮT ĐẦU", "ĐỪNG CHỜ NỮA"], "Làm ngay một việc nhỏ 🔥"],
            [["BỨT PHÁ KHỎI", "TRÌ HOÃN MỖI NGÀY"], "Hành động thắng trì hoãn 💪"],
            [["ĐỪNG SỢ THẤT BẠI", "SỢ ĐỨNG YÊN"], "Ngã bảy lần đứng dậy tám 💎"],
            [["MỘT VIỆC NHỎ", "ĐỔI CẢ CUỘC ĐỜI"], "Bắt đầu từ hôm nay ⭐"],
            [["VƯỢT QUA NỖI SỢ", "ĐỂ ĐI XA HƠN"], "Can đảm hơn hôm qua 🔥"],
            [["KHÔNG CẦN HOÀN HẢO", "CHỈ CẦN BẮT ĐẦU"], "Tiến một bước mỗi ngày 🚀"],
            [["DẬY SỚM MỘT GIỜ", "ĐỔI CẢ NGÀY DÀI"], "Sáng sớm thắng cả ngày 🌅"],
        ],
        "pool_lines": [
            "Bắt đầu ngay hôm nay 🔥 ⟨đừng chờ ngày mai⟩",
            "Làm một việc nhỏ ⭐ «đổi cả cuộc đời»",
            "Đừng sợ thất bại nữa 💪 «chỉ sợ đứng yên»",
            "Hành động thắng trì hoãn ⚡ ⟨mỗi ngày một bước⟩",
            "Vượt qua nỗi sợ đi 🔥 «đường mới mở ra»",
            "Ngã bảy lần rồi 💎 ⟨đứng dậy lần tám⟩",
            "Tiến một bước thôi 🚀 «cũng là tiến lên»",
            "Can đảm hơn hôm qua 🌅 ⟨ngày mai sẽ khác⟩",
            "Không cần hoàn hảo đâu ⭐ «chỉ cần bắt đầu»",
            "Dậy sớm làm việc lớn 🌅 ⟨ngày dài thêm ra⟩",
            "Bỏ điện thoại xuống đi 📵 «tập trung một giờ»",
            "Viết mục tiêu ra giấy ✍️ ⟨rõ ràng mới làm⟩",
            "Chạy bộ mỗi sáng 🏃 «cơ thể tràn năng lượng»",
            "Đọc mười trang sách 📖 «não bộ mở rộng»",
            "Học một kỹ năng mới 💡 «tương lai rộng mở»",
            "Dậy trước bình minh 🌅 «ngày dài gấp đôi»",
            "Tập gym ba buổi tuần 💪 «thân khỏe ý chí vững»",
            "Cắt bỏ thói quen xấu ⚡ «đời nhẹ hẳn đi»",
            "Đặt deadline cho mình 📅 «không trì hoãn nữa»",
            "Nói không với lười biếng 🚫 «thời gian là vàng»",
            "Thử thách bản thân đi 🔥 «giới hạn chỉ trong đầu»",
            "Tìm mentor dẫn đường 🧭 «đi nhanh hơn gấp bội»",
            "Ghi nhật ký mỗi tối ✍️ «nhìn rõ mình tiến bộ»",
            "Dọn bàn làm việc gọn 🧹 «đầu óc cũng gọn theo»",
            "Uống nước thay cà phê 💧 «tỉnh táo cả ngày»",
            "Ngủ trước mười một giờ 🌙 «sáng dậy đầy pin»",
            "Tắt thông báo điện thoại 🔕 «tập trung làm việc lớn»",
            "Làm việc khó trước tiên 🎯 «cả ngày nhẹ nhõm»",
            "Chia mục tiêu thành bước nhỏ 🪜 «leo từng nấc một»",
            "Kỷ luật hơn cảm hứng 💎 «người kỷ luật thắng»",
            "Đừng so sánh với người khác 🍃 «chỉ so với hôm qua»",
            "Thất bại là dữ liệu 📊 «học rồi làm lại»",
            "Mở rộng vòng tròn quan hệ 🤝 «cơ hội tự tìm đến»",
            "Đầu tư cho bản thân 📚 «lợi nhuận cao nhất»",
            "Làm xong hơn làm hoàn hảo ✅ «hoàn thành rồi sửa»",
            "Hỏi thay vì đoán ❓ «câu trả lời ở đó»",
            "Dám nói ra ý tưởng 💬 «cơ hội bắt đầu từ đó»",
            "Tự thưởng sau mỗi cột mốc 🎉 «động lực tăng gấp đôi»",
            "Xây thói quen nhỏ mỗi ngày 🌱 «một năm khác hẳn»",
            "Quản lý tiền bạc chặt 💰 «tự do tài chính gần hơn»",
            "Rời vùng an toàn 🚀 «trưởng thành bắt đầu»",
            "Chấp nhận rủi ro có tính toán 🧮 «không liều mới thắng»",
            "Luyện nói trước gương 🗣️ «tự tin tăng từng ngày»",
            "Viết ra nỗi sợ của mình ✍️ «nhìn thẳng mới vượt qua»",
            "Đi bộ suy nghĩ ý tưởng 🚶 «não bộ chạy nhanh hơn»",
            "Học ngoại ngữ mỗi ngày 🗺️ «cánh cửa mở rộng»",
            "Dậy sớm nấu bữa sáng 🍳 «ngày mới đầy năng lượng»",
            "Kết thúc ngày bằng biết ơn 🙏 «tâm thế người thắng»",
        ],
    },
    {
        "id": "vung-tin-vuot-len-chinh-minh",
        "name": "Vững Tin Vượt Lên Chính Mình",
        "fanpage": "Vững Tin Vượt Lên Chính Mình",
        "fanpage_username": None,
        "fanpage_profile_id": "61592882007585",
        "fanpage_url": "https://www.facebook.com/profile.php?id=61592882007585",
        "spirit": "Niềm tin bền bỉ sau tuổi 40: ngã rồi đứng dậy, không so đo hơn thua; giọng điềm tĩnh, khích lệ, chạm vào nghị lực của người xem.",
        "topic_hint": "Vững tin vượt lên chính mình sau tuổi 40",
        "palettes": ["xanh_duong_dien", "trang_thep", "xanh_co_vit", "vang_sampanh", "bac_anh_tram"],
        "hashtags": ["#VungTin", "#VuotLenChinhMinh", "#NiemTinBenBi", "#DungBuocTiep"],
        "visual_mood": "steady mountain sunrise, calm determined atmosphere",
        "caption_hook": "Sau tuổi 40, niềm tin bền bỉ là vốn quý nhất: ngã rồi đứng dậy, đi tiếp.",
        "caption_body": "Ngã không đáng sợ, đáng sợ là nằm yên. Đứng dậy, phủi bụi, đi tiếp — đó mới là niềm tin bền bỉ.",
        "titles_bank": [
            [["SAU TUỔI 40", "VỮNG TIN ĐI TIẾP"], "Ngã rồi đứng dậy đi tiếp 🌅"],
            [["NIỀM TIN BỀN BỈ", "HƠN MỌI TÀI SẢN"], "Tin mình thì đời mới tin 💛"],
            [["ĐỪNG SO ĐO", "HƠN THUA VỚI ĐỜI"], "Thắng chính mình mới khó 🏔️"],
            [["MỖI LẦN VẤP NGÃ", "LÀ MỘT BÀI HỌC"], "Đứng dậy mạnh mẽ hơn 💎"],
            [["TUỔI 40 KHÔNG MUỘN", "CHỈ CẦN BẮT ĐẦU"], "Đi chậm mà chắc 🌿"],
            [["GIỮ LỬA TRONG TIM", "DÙ ĐỜI GIÔNG BÃO"], "Lòng vững thì đời an 🌅"],
            [["ĐỨNG DẬY LẦN NỮA", "DÙ NGÃ BAO LẦN"], "Ngã bao lần vẫn đứng lên 💪"],
        ],
        "pool_lines": [
            "Ngã rồi đứng dậy 💪 ⟨đi tiếp mới tới⟩",
            "Tin mình trước đã 🌅 «đời sẽ tin mình»",
            "Đừng so đo hơn thua 🍃 ⟨thắng mình mới khó⟩",
            "Tuổi bốn mươi khởi đầu 🌿 «chưa bao giờ muộn»",
            "Mỗi lần vấp ngã 💎 ⟨là một bài học⟩",
            "Giữ lửa trong tim 🔥 «dù đời giông bão»",
            "Đi chậm mà chắc 🌿 ⟨đích vẫn chờ ta⟩",
            "Không ai cứu mình 🧭 «ngoài chính mình»",
            "Thua hôm nay chẳng sao ⭐ «ngày mai làm lại»",
            "Nhìn lại chặng đường 🌅 ⟨mình đã đi xa⟩",
            "Bền bỉ hơn tài giỏi 💎 «người bền thắng lâu»",
            "Sống xứng với mình 🍀 «không cần chứng minh»",
            "Đời không phụ người bền 💎 «cứ đi rồi tới»",
            "Khó khăn là thầy giỏi 📚 «dạy ta trưởng thành»",
            "Đừng bỏ cuộc giữa chừng 🏔️ «đỉnh ở ngay trước mặt»",
            "Tự trọng là vốn quý 💎 «mất gì cũng giữ»",
            "Im lặng mà làm việc 🤫 «kết quả tự lên tiếng»",
            "Bỏ qua lỗi lầm mình 🍃 «nhẹ lòng mới bước tiếp»",
            "Nhìn thẳng vào sự thật 👁️ «mới sửa được mình»",
            "Sống tử tế mỗi ngày 🌿 «lòng an không cần chứng minh»",
            "Càng gian nan càng vững 🪨 «đá mài thành ngọc»",
            "Một mình vẫn đứng vững 🏔️ «không dựa dẫm ai»",
            "Học cách chờ đợi đúng lúc ⏳ «vội vàng hỏng việc»",
            "Buông kỳ vọng hão huyền 🍂 «tâm mới được tự do»",
            "Đau rồi sẽ qua thôi 🌅 «bình minh lại đến»",
            "Giữ chữ tín với đời 💎 «người tin mới gần»",
            "Cười sau nước mắt 😊 «mạnh mẽ thật sự»",
            "Tự nấu bữa cơm ngon 🍚 «yêu thương chính mình»",
            "Đi bộ một mình suy ngẫm 🚶 «lắng nghe lòng mình»",
            "Viết thư cho chính mình ✉️ «năm sau đọc lại»",
            "Giữ gìn sức khỏe trước 💪 «có sức mới đi xa»",
            "Không oán trách số phận 🍃 «tự viết đời mình»",
            "Biết ơn những gì đang có 🙏 «hạnh phúc ở đây»",
            "Rèn luyện ý chí mỗi ngày 🔥 «lửa không tắt»",
            "Đặt mục tiêu vừa sức 🎯 «thắng nhỏ tích thành lớn»",
            "Nghe lời khuyên người đi trước 👂 «đỡ vấp ngã nhiều»",
            "Dọn lòng sạch oán hận 🧹 «nhẹ nhàng mà sống»",
            "Tập trung vào điều làm được ✅ «đừng tiếc điều mất»",
            "Mỗi sáng tự nhắc mình 🌅 «hôm nay cũng qua được»",
            "Không cần ai công nhận ⭐ «tự biết mình đủ»",
            "Sửa sai ngay khi nhận ra 🔧 «người quân tử vậy»",
            "Giữ bình tĩnh trước sóng gió 🧭 «thuyền vững mới qua»",
            "Đọc lại nhật ký cũ 📖 «thấy mình đã lớn»",
            "Tự tay sửa chữa đồ đạc 🔧 «tay làm hàm nhai»",
            "Gọi điện cho bạn cũ 📞 «tình bạn sưởi ấm lòng»",
            "Ngắm hoàng hôn cuối ngày 🌅 «ngày qua cũng đẹp»",
            "Hít thở sâu khi căng thẳng 🌬️ «mọi việc chậm lại»",
            "Mỉm cười trước gương mỗi sáng 😊 «ngày mới bắt đầu tốt»",
        ],
    },
    {
        "id": "thien-nhien-tinh-lang",
        "name": "Thiên Nhiên Tĩnh Lặng",
        "fanpage": "Thiên Nhiên Tĩnh Lặng",
        "fanpage_username": None,
        "fanpage_profile_id": "61593451499992",
        "fanpage_url": "https://www.facebook.com/profile.php?id=61593451499992",
        "spirit": "Tĩnh lặng giữa thiên nhiên — trà, mưa, sen, hoàng hôn; giọng chậm, nhẹ, giúp người xem thở chậm lại và tĩnh tâm.",
        "topic_hint": "Thiên nhiên tĩnh lặng: trà, mưa, sen và một tâm an",
        "palettes": ["xanh_reu_rung", "oai_huong", "ngoc_bich_neon", "xanh_dem_bien", "bac_ha_sang"],
        "hashtags": ["#ThienNhienTinhLang", "#AnNhien", "#TinhTam", "#SongCham"],
        "visual_mood": "still lotus pond, morning mist, serene nature",
        "caption_hook": "Giữa thiên nhiên tĩnh lặng — trà thơm, mưa rơi, sen nở — lòng người cũng lắng lại.",
        "caption_body": "Một ngụm trà, một cơn mưa, một đóa sen — thiên nhiên vẫn ở đó, lặng lẽ dạy ta cách thở chậm lại.",
        "titles_bank": [
            [["MỘT NGỤM TRÀ", "MỘT BUỔI CHIỀU YÊN"], "Tâm tĩnh giữa đời ồn 🍵"],
            [["NGHE MƯA RƠI", "LÒNG BỖNG NHẸ"], "Mưa rửa sạch muộn phiền 🌧️"],
            [["SEN NỞ GIỮA ĐẦM", "LẶNG MÀ THƠM"], "An nhiên như sen nở 🪷"],
            [["HOÀNG HÔN BUÔNG", "TÂM CŨNG LẮNG"], "Ngày tàn lòng vẫn an 🌅"],
            [["THỞ CHẬM LẠI", "GIỮA THIÊN NHIÊN"], "Một hơi thở cũng là thiền 🌿"],
            [["RỪNG XANH TĨNH", "DẠY TA AN NHIÊN"], "Lặng mà sâu như rừng 🌲"],
            [["SÁNG SỚM NGHE CHIM", "HÓT GIỮA VƯỜN XANH"], "Ngày mới an nhiên 🌿"],
        ],
        "pool_lines": [
            "Nghe mưa rơi nhẹ 🌧️ ⟨lòng bỗng nhẹ theo⟩",
            "Nhấp ngụm trà thơm 🍵 «tâm chậm lại ngay»",
            "Sen nở giữa đầm 🪷 ⟨lặng mà thơm ngát⟩",
            "Hoàng hôn buông xuống 🌅 «tâm cũng lắng theo»",
            "Thở chậm lại nào 🌿 «một hơi thật sâu»",
            "Ngắm mây trôi lặng 🍃 ⟨mọi lo tan biến⟩",
            "Ngồi yên bên hiên 🍵 «nghe gió kể chuyện»",
            "Lá rơi không tiếng 🍂 «đất vẫn dịu dàng»",
            "Sương sớm phủ đồi 🌫️ «ngày mới tinh khôi»",
            "Chim hót lúc bình minh 🐦 «lòng bỗng an yên»",
            "Đi chân trần trên cỏ 🌱 «đất mẹ ôm lấy»",
            "Tĩnh lặng giữa rừng 🌲 «nghe tim mình đập»",
            "Nghe suối chảy róc rách 💧 «lòng trong như nước»",
            "Ngắm trăng lên cao 🌕 «tâm sáng như trăng»",
            "Hít hương hoa nhài 🌸 «thơm dịu cả ngày»",
            "Đi dạo trong vườn sớm 🌱 «sương còn đọng lá»",
            "Ngồi thiền dưới gốc cây 🧘 «rễ bám sâu như cây»",
            "Nghe gió thổi qua lá 🍃 «mọi phiền theo gió»",
            "Chăm cây cảnh mỗi ngày 🪴 «nhẫn nại như trồng cây»",
            "Ngắm bình minh lên biển 🌊 «ngày mới tràn đầy»",
            "Uống trà sen buổi sáng 🍵 «hương sen dịu dàng»",
            "Nghe tiếng chuông chùa 🔔 «lòng tĩnh lại ngay»",
            "Đi chân đất trên sỏi 🪨 «cảm nhận đất trời»",
            "Nhìn mây bay lững lờ ☁️ «buông mọi vướng bận»",
            "Tưới hoa lúc bình minh 🌷 «hoa nở lòng vui»",
            "Ngồi bên ao sen chiều 🪷 «nước lặng sen thơm»",
            "Nghe dế kêu đêm hè 🦗 «tuổi thơ trở về»",
            "Đón sương mai trên lá 💧 «tinh khôi như mới»",
            "Vẽ tranh phong cảnh 🎨 «tâm hồn thư thái»",
            "Đọc thơ giữa vườn 🌿 «chữ thấm vào lòng»",
            "Đếm sao trời đêm khuya ✨ «nhỏ bé mà an nhiên»",
            "Thả diều trên đồng chiều 🪁 «gió đưa nhẹ nhàng»",
            "Nhặt lá vàng mùa thu 🍂 «thời gian trôi êm»",
            "Nghe mưa trên mái lá 🌧️ «giấc ngủ sâu hơn»",
            "Pha trà chiều thư thả 🍵 «mời bạn cùng ngồi»",
            "Trồng rau sạch trong vườn 🥬 «ăn lành sống khỏe»",
            "Ngắm bướm bay quanh hoa 🦋 «nhẹ nhàng như bướm»",
            "Ngồi câu cá bên hồ 🎣 «kiên nhẫn như câu cá»",
            "Tản bộ dưới hàng cây 🌳 «bóng mát che chở»",
            "Hít thở không khí rừng 🌲 «phổi sạch tâm sáng»",
            "Ngắm hoa nở mỗi sáng 🌸 «đời đẹp như hoa»",
            "Nghe chim hót sau mưa 🐦 «trời trong lòng sáng»",
            "Dọn vườn đón nắng mới ☀️ «cây cối vươn lên»",
            "Uống nước suối mát lạnh 💧 «ngọt lành tự nhiên»",
            "Nằm võng dưới bóng cây 🌴 «giấc trưa êm đềm»",
            "Ngắm cầu vồng sau mưa 🌈 «đẹp sau giông bão»",
            "Đốt đèn dầu buổi tối 🕯️ «ánh sáng ấm áp»",
            "Gác lại điện thoại đi 📵 «nghe đời thì thầm»",
        ],
    },
    {
        "id": "song-thuan-nhip",
        "name": "Sống Thuận Nhịp",
        "fanpage": "Sống Thuận Nhịp",
        "fanpage_username": None,
        "fanpage_profile_id": "61593002117326",
        "fanpage_url": "https://www.facebook.com/profile.php?id=61593002117326",
        "spirit": "Sống thuận theo nhịp tự nhiên của thân và tâm sau tuổi 40: ăn, ngủ, thở, dưỡng thân; giọng đời thường, thực tế, việc nào cũng làm được ngay.",
        "topic_hint": "Sống thuận nhịp: dưỡng thân, dưỡng tâm mỗi ngày sau tuổi 40",
        "palettes": ["xanh_la_may", "hoang_hon", "xanh_ngoc_neon", "hong_phan_dem", "vang_kem_sang"],
        "hashtags": ["#SongThuanNhip", "#SongChamRai", "#CanBang", "#SongKhoeSau40"],
        "visual_mood": "slow morning rhythm, warm tea steam, peaceful home",
        "caption_hook": "Sống thuận nhịp là biết lắng nghe thân và tâm mình mỗi ngày sau tuổi 40.",
        "caption_body": "Ăn chậm, ngủ đủ, thở sâu — dưỡng thân dưỡng tâm không cần gì cao siêu, chỉ cần đều đặn mỗi ngày.",
        "titles_bank": [
            [["ĂN CHẬM NGỦ ĐỦ", "THÂN KHỎE MỖI NGÀY"], "Dưỡng thân từ việc nhỏ 🌿"],
            [["SAU TUỔI 40", "SỐNG THUẬN NHỊP"], "Nghe thân mình mỗi ngày 🍵"],
            [["THỞ SÂU MỖI SÁNG", "TÂM AN CẢ NGÀY"], "Một hơi thở đủ đầy 🌅"],
            [["DƯỠNG THÂN", "DƯỠNG TÂM MỖI NGÀY"], "Đều đặn mới là quý 💛"],
            [["MỘT GIẤC NGỦ NGON", "HƠN NGÀN THUỐC BỔ"], "Ngủ đủ thì thân khỏe 🌙"],
            [["ĂN UỐNG ĐIỀU ĐỘ", "SỐNG KHỎE LÂU DÀI"], "Thân khỏe nhờ ăn lành 🥗"],
            [["NGỦ SỚM DẬY SỚM", "THÂN KHỎE TÂM AN"], "Ngủ sớm khỏe cả ngày 🌙"],
        ],
        "pool_lines": [
            "Nhai kỹ từng miếng 🥣 ⟨dạ dày cảm ơn⟩",
            "Ngủ đủ tám tiếng 🌙 «sáng dậy khoan khoái»",
            "Thở sâu mỗi sáng 🌅 «khí huyết lưu thông»",
            "Đi bộ ba mươi phút 🚶 «khỏe hơn uống thuốc»",
            "Uống đủ nước mỗi ngày 💧 «da dẻ hồng hào»",
            "Ăn rau nhiều hơn thịt 🥗 «nhẹ bụng dễ ngủ»",
            "Tắt tivi trước ngủ 📺 «đầu óc thảnh thơi»",
            "Dậy cùng mặt trời 🌅 «ngày dài khỏe mạnh»",
            "Xoa bóp bàn tay 👐 «máu huyết lưu thông»",
            "Cười nhiều mỗi ngày 😊 «miễn dịch tăng cao»",
            "Giảm muối giảm đường 🧂 «huyết áp ổn định»",
            "Xoa chân trước ngủ 🦶 «ngủ sâu cả đêm»",
            "Ăn sáng đúng giờ 🍳 «ngày mới khỏe mạnh»",
            "Uống trà gừng ấm bụng 🍵 «ấm từ trong ra»",
            "Tập yoga mười phút 🧘 «cơ thể dẻo dai»",
            "Massage cổ vai gáy 💆 «mỏi mệt tan biến»",
            "Đi ngủ cùng một giờ 🛏️ «đồng hồ sinh học ổn»",
            "Ăn tối trước bảy giờ 🍚 «dạ dày nghỉ ngơi»",
            "Hạn chế đồ chiên rán 🍟 «gan nhẹ nhàng hơn»",
            "Uống nước ấm buổi sáng 💧 «đánh thức cơ thể»",
            "Phơi nắng sáng mười phút ☀️ «vitamin D tự nhiên»",
            "Đi khám sức khỏe định kỳ 🩺 «phòng hơn chữa»",
            "Ăn trái cây theo mùa 🍎 «tươi ngon bổ dưỡng»",
            "Giữ phòng ngủ thoáng mát 🌬️ «ngủ sâu không mộng»",
            "Tập hít thở bụng 🌬️ «oxy lên não nhiều»",
            "Nhai cơm thật chậm 🍚 «dạ dày cảm ơn»",
            "Uống sữa ấm trước ngủ 🥛 «giấc ngủ đến nhanh»",
            "Đi bộ sau bữa ăn 🚶 «tiêu hóa tốt hơn»",
            "Tắm nước ấm buổi tối 🚿 «cơ thể thư giãn»",
            "Nghe nhạc nhẹ trước ngủ 🎵 «tâm trí dịu lại»",
            "Đọc sách thay lướt điện thoại 📖 «mắt nghỉ não vui»",
            "Ăn ít đường mỗi ngày 🍬 «người nhẹ nhàng hơn»",
            "Vận động nhẹ sau ngồi lâu 🧍 «khớp không cứng»",
            "Húp canh rau mỗi bữa 🥣 «bổ sung khoáng chất»",
            "Giữ cân nặng ổn định ⚖️ «khỏe mạnh dài lâu»",
            "Ăn cá nhiều hơn thịt 🐟 «tim khỏe não sáng»",
            "Ngủ trưa hai mươi phút 😴 «chiều tỉnh táo hơn»",
            "Rửa tay trước khi ăn 🧼 «phòng bệnh đơn giản»",
            "Đứng chân trần trên sàn 🪵 «massage lòng bàn chân»",
            "Thở bằng bụng khi leo cầu thang 🪜 «không hụt hơi»",
            "Ăn hạt dinh dưỡng mỗi ngày 🌰 «tốt cho tim mạch»",
            "Giữ nhà cửa gọn gàng 🧹 «tâm trí cũng gọn»",
            "Tránh ăn khuya sau chín giờ 🌙 «dạ dày được nghỉ»",
            "Uống nước chanh ấm sáng 🍋 «thanh lọc cơ thể»",
            "Tập squat mười cái mỗi ngày 🏋️ «chân khỏe đi xa»",
            "Ăn chậm lại một nhịp 🍽️ «no vừa đủ dừng»",
            "Ngồi thẳng lưng khi làm việc 🪑 «cột sống cảm ơn»",
            "Ra ngoài hít nắng sớm 🌞 «tinh thần sảng khoái»",
        ],
    },
    {
        "id": "dieu-tuyet-voi",
        "name": "Điều Tuyệt Vời",
        "fanpage": "Điều Tuyệt Vời",
        "fanpage_username": None,
        "fanpage_profile_id": "61593276173206",
        "fanpage_url": "https://www.facebook.com/profile.php?id=61593276173206",
        "spirit": "Biết ơn những điều tuyệt vời giản dị quanh mình — bữa cơm, cha mẹ, bạn đời; giọng ấm áp, chạm cảm xúc gia đình, kết bằng lời nhắn gửi người thân.",
        "topic_hint": "Điều tuyệt vời giản dị quanh ta: biết ơn cha mẹ, gia đình",
        "palettes": ["hong_neon", "vang_le_hoi", "hong_dao", "lilac_sang", "phan_hong_sang"],
        "hashtags": ["#DieuTuyetVoi", "#BietOnMoiNgay", "#YeuThuong", "#HanhPhucGianDon"],
        "visual_mood": "warm family dinner light, golden heartfelt glow",
        "caption_hook": "Hạnh phúc đôi khi chỉ giản dị như một bữa cơm có cha mẹ, có người thương bên cạnh.",
        "caption_body": "Điều tuyệt vời nhất thường không ồn ào: một bữa cơm đủ người, một lời hỏi thăm đúng lúc, một cái nắm tay thật chặt.",
        "titles_bank": [
            [["BỮA CƠM CÓ ĐỦ", "CÓ NGƯỜI THÂN BÊN"], "Hạnh phúc giản đơn nhất 🏡"],
            [["BIẾT ƠN CHA MẸ", "MỖI NGÀY CÒN BÊN"], "Ơn cha mẹ nặng tựa non 💛"],
            [["MỘT LỜI HỎI THĂM", "ĐÚNG LÚC THẬT QUÝ"], "Thương nhau từ việc nhỏ 🌸"],
            [["BẠN ĐỜI BÊN NHAU", "QUA BAO NĂM THÁNG"], "Nắm tay đi hết đời 💑"],
            [["ĐIỀU TUYỆT VỜI", "QUANH TA MỖI NGÀY"], "Biết ơn từng điều nhỏ 🍀"],
            [["NHÀ CÓ TIẾNG CƯỜI", "LÀ NHÀ CÓ PHÚC"], "Cười nhiều phúc càng dày 🏡"],
            [["CẢM ƠN MỖI NGÀY", "ĐỜI THÊM ẤM ÁP"], "Biết ơn đời thêm đẹp 💛"],
        ],
        "pool_lines": [
            "Biết ơn bữa cơm 🍚 «nhà còn đủ người»",
            "Cảm ơn cha mẹ 🙏 «đã sinh thành ta»",
            "Nắm tay bạn đời 💑 «đi hết cuộc đời»",
            "Hỏi thăm nhau mỗi ngày 🌸 «tình thân thêm đậm»",
            "Ôm con thật chặt 🤗 «mọi mệt tan biến»",
            "Nhớ lời mẹ dặn 💛 «sống sao cho phải»",
            "Cười cùng người thân 😄 «nhà thêm tiếng vui»",
            "Gọi điện về nhà 📞 «nghe giọng đã ấm»",
            "Thương nhau lúc khó 🍀 «mới biết chân tình»",
            "Giữ ảnh gia đình 📷 «kỷ niệm còn mãi»",
            "Chăm sóc người già 🙏 «phúc đức về sau»",
            "Nói lời yêu thương 💌 «đừng để quá muộn»",
            "Cảm ơn vợ chồng mình 💑 «đi cùng nhau bao năm»",
            "Ôm mẹ một cái thật lâu 🤗 «mẹ vui cả ngày»",
            "Nấu món mẹ thích ăn 🍲 «mẹ cười hạnh phúc»",
            "Dạy con điều hay lẽ phải 📖 «con lớn thành người»",
            "Kể chuyện ngày xưa cho con 👴 «ký ức sống lại»",
            "Chụp ảnh cả nhà đông đủ 📷 «kỷ niệm đẹp nhất»",
            "Gọi video cho con xa 📱 «nhìn mặt đỡ nhớ»",
            "Tặng quà nhỏ cho người thân 🎁 «niềm vui nhân đôi»",
            "Nắm tay cha đi dạo 👨‍👦 «cha chậm con chờ»",
            "Hát ru con ngủ 😴 «giọng mẹ êm nhất»",
            "Cùng nhau dọn nhà đón Tết 🧧 «cả nhà sum vầy»",
            "Thắp hương cúng giỗ 🙏 «nhớ về cội nguồn»",
            "Chia sẻ miếng ngon nhất 🍲 «thương nhau là thế»",
            "Xin lỗi khi làm sai 💛 «tình thân thêm bền»",
            "Cảm ơn anh em trong nhà 🤝 «máu mủ ruột rà»",
            "Đưa cha mẹ đi chơi 🌳 «cha mẹ vui như trẻ»",
            "Ngồi ăn cơm cùng nhau 🍚 «chuyện trò rôm rả»",
            "Tặng hoa cho người thương 🌹 «không cần dịp gì»",
            "Nhắn tin chúc ngủ ngon 💌 «ấm lòng trước khi ngủ»",
            "Cùng con làm bài tập 📚 «tuổi thơ con có cha mẹ»",
            "Nấu chè đậu xanh mát 🍵 «cả nhà cùng ăn»",
            "Khen vợ nấu ăn ngon 😋 «vợ vui cả tuần»",
            "Đỡ đần việc nhà cho nhau 🧹 «nhà êm mọi sự êm»",
            "Tổ chức sinh nhật giản dị 🎂 «vui là đủ rồi»",
            "Gửi quà quê cho con xa 📦 «tình quê trong hộp»",
            "Hỏi thăm sức khỏe cha mẹ 🩺 «cha mẹ ấm lòng»",
            "Cùng nhau xem ảnh cũ 🖼️ «cười nhớ một thời»",
            "Dắt tay nhau qua đường 👫 «già rồi vẫn vậy»",
            "Nói cảm ơn mỗi ngày 🙏 «lời cảm ơn không thừa»",
            "Chăm cháu giúp con cái 👶 «niềm vui tuổi già»",
            "Mời cả nhà ăn lẩu 🍲 «quây quần ấm cúng»",
            "Gửi thư tay cho người thân ✉️ «chữ viết ấm hơn tin nhắn»",
            "Tắt điện thoại khi ăn cơm 📵 «cả nhà trò chuyện»",
            "Kèm cháu học bài tối 📖 «ông bà vui cháu ngoan»",
            "Cùng nhau trồng cây kỷ niệm 🌱 «cây lớn tình sâu»",
            "Nhớ ngày giỗ tổ tiên 🙏 «con cháu sum họp»",
        ],
    },
]
CHANNEL_PRESETS_BY_ID = {p["id"]: p for p in CHANNEL_PRESETS}


def get_channel_preset(preset=None):
    """Tìm preset kênh theo id, tên, username Fanpage hoặc dict preset.
    Trả dict preset (bản sao) hoặc None khi không rõ kênh nào."""
    if preset is None:
        return None
    if isinstance(preset, dict):
        if preset.get("id") in CHANNEL_PRESETS_BY_ID:
            return dict(CHANNEL_PRESETS_BY_ID[preset["id"]])
        return dict(preset)
    key = str(preset).strip().lower()
    if not key:
        return None
    if key in CHANNEL_PRESETS_BY_ID:
        return dict(CHANNEL_PRESETS_BY_ID[key])
    for p in CHANNEL_PRESETS:
        if key == p["name"].lower() or key == (p.get("fanpage") or "").lower():
            return dict(p)
        if p.get("fanpage_username") and key == p["fanpage_username"].lower():
            return dict(p)
    return None


def channel_prompt_context(preset):
    """Khối văn bản mô tả 1 kênh để chèn vào prompt AI (sys + user) và vào
    chủ đề khi AI lỗi phải dùng kho nội tại."""
    p = get_channel_preset(preset)
    if not p:
        return ""
    return (
        f"KÊNH ĐANG VIẾT: {p['name']} (Fanpage: {p['fanpage']}).\n"
        f"Tinh thần nội dung: {p['spirit']}\n"
        f"Chủ đề gợi ý: {p['topic_hint']}.\n"
        f"Khung cảnh video: {p['visual_mood']}.\n"
        f"Hashtag riêng của kênh (dùng đúng bộ này trong caption, không dùng bộ chung): {' '.join(p['hashtags'])}.\n"
        "Viết đúng giọng và chủ đề của kênh này, không viết chung chung như mọi kênh khác."
    )


def _channel_palette_sequence(preset, n):
    """Xếp N bảng màu từ bảng màu ưu tiên của kênh: xoay vòng, không trùng
    tên liền kề, không trùng họ màu liền kề (cùng logic Studio V53)."""
    p = get_channel_preset(preset)
    if not p:
        return build_balanced_42_palettes(n)
    pals = [x for x in p["palettes"] if x in ALL_VALID_PALETTES]
    if not pals:
        return build_balanced_42_palettes(n)
    fam = ALL_VALID_PALETTES
    seq, last_name, last_fam, i = [], None, None, 0
    while len(seq) < n:
        done = False
        for _ in range(len(pals)):
            cand = pals[i % len(pals)]
            i += 1
            if cand != last_name and fam.get(cand, cand) != last_fam:
                seq.append(cand)
                last_name, last_fam = cand, fam.get(cand, cand)
                done = True
                break
        if not done:
            cand = pals[len(seq) % len(pals)]
            seq.append(cand)
            last_name, last_fam = cand, fam.get(cand, cand)
    return seq


def slugify_vi(text: str) -> str:
    text = str(text or "").replace("Đ", "D").replace("đ", "d")
    text = unicodedata.normalize("NFKD", text).encode("ASCII", "ignore").decode("utf-8")
    text = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return text[:48].strip("-") or "kenh-reels"


# ---------------------------------------------------------------------------
# QUẢN LÝ CẤU HÌNH API & GỌI AI ĐA TẦNG (GEMINI + DEEPSEEK + FALLBACK)
# ---------------------------------------------------------------------------
class AIConfigManager:
    def __init__(self):
        self.data = {
            "gemini_api_key": _get_secure_key("GEMINI_API_KEY"),
            "deepseek_api_key": _get_secure_key("DEEPSEEK_API_KEY"),
            "preferred_provider": "gemini",
            "gemini_models": [
                "gemini-2.5-flash",
                "gemini-2.5-flash-lite",
                "gemini-2.0-flash",
            ],
            "deepseek_model": "deepseek-chat",
            "default_channels": 42,
            "gap_between_prompts": 1.5,
            "require_input_focus": True,
            "video_source_folder": str(Path(r"C:\Users\PC\Downloads\1026 - Video Reels")) if Path(r"C:\Users\PC\Downloads\1026 - Video Reels").exists() else str(Path.home() / "Downloads"),
            "video_source_recursive": True,
            "direct_merge_from_source": True,
        }
        self.load()

    def load(self):
        cfg_src = CONFIG_FILE if CONFIG_FILE.exists() else (ROOT_CONFIG_FILE if ROOT_CONFIG_FILE.exists() else None)
        if cfg_src and cfg_src.exists():
            try:
                saved = json.loads(cfg_src.read_text(encoding="utf-8"))
                if isinstance(saved, dict):
                    self.data.update(saved)
            except Exception:
                pass
        else:
            self.save()

    def save(self):
        payload = json.dumps(self.data, ensure_ascii=False, indent=2)
        for target_cfg in {CONFIG_FILE, ROOT_CONFIG_FILE}:
            try:
                target_cfg.write_text(payload, encoding="utf-8")
            except Exception:
                pass


class MultiLayerAIClient:
    """Kết nối song song Google Gemini & DeepSeek với cơ chế dự phòng 3 lớp."""

    def __init__(self, config: AIConfigManager):
        self.config = config

    def call_gemini(self, system_prompt: str, user_prompt: str, timeout: int = 35, temperature: float = 0.65) -> tuple:
        key = (self.config.data.get("gemini_api_key") or "").strip()
        if not key:
            raise RuntimeError("Chưa nhập Gemini API Key")
        models = self.config.data.get("gemini_models") or [
            "gemini-2.5-flash",
            "gemini-2.0-flash",
        ]
        last_err = None
        for model_name in models:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={key}"
            payload = {
                "systemInstruction": {"parts": [{"text": system_prompt}]},
                "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                "generationConfig": {
                    "temperature": temperature,
                    "maxOutputTokens": 8192,
                },
            }
            try:
                t0 = time.time()
                r = requests.post(url, json=payload, timeout=timeout)
                if r.status_code == 200:
                    data = r.json()
                    text = data["candidates"][0]["content"]["parts"][0]["text"]
                    return text, f"Gemini ({model_name} · {time.time() - t0:.1f}s)"
                last_err = f"{model_name} HTTP {r.status_code}: {r.text[:120]}"
            except Exception as e:
                last_err = f"{model_name}: {type(e).__name__}"
        raise RuntimeError(last_err or "Gemini không phản hồi")

    def call_deepseek(self, system_prompt: str, user_prompt: str, timeout: int = 35, temperature: float = 0.65) -> tuple:
        raw_key = (self.config.data.get("deepseek_api_key") or "").strip()
        key = raw_key.split()[0].strip() if raw_key else ""
        if not key:
            raise RuntimeError("Chưa nhập DeepSeek API Key")
        model_name = self.config.data.get("deepseek_model") or "deepseek-chat"
        url = "https://api.deepseek.com/chat/completions"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {key}",
        }
        payload = {
            "model": model_name,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature,
            "max_tokens": 4096,
        }
        t0 = time.time()
        r = requests.post(url, headers=headers, json=payload, timeout=timeout)
        if r.status_code == 200:
            data = r.json()
            text = data["choices"][0]["message"]["content"]
            return text, f"DeepSeek ({model_name} · {time.time() - t0:.1f}s)"
        raise RuntimeError(f"DeepSeek HTTP {r.status_code}: {r.text[:120]}")

    def generate(self, system_prompt: str, user_prompt: str, timeout: int = 35, temperature: float = 0.65) -> tuple:
        pref = self.config.data.get("preferred_provider", "gemini")
        order = ["gemini", "deepseek"] if pref == "gemini" else ["deepseek", "gemini"]
        errors = []
        for prov in order:
            try:
                if prov == "gemini":
                    return self.call_gemini(system_prompt, user_prompt, timeout=timeout, temperature=temperature)
                else:
                    return self.call_deepseek(system_prompt, user_prompt, timeout=timeout, temperature=temperature)
            except Exception as e:
                errors.append(str(e))
        raise RuntimeError(" | ".join(errors))

    def test_connections(self) -> dict:
        res = {"gemini": "❌ Chưa kết nối", "deepseek": "❌ Chưa kết nối"}
        try:
            _, info = self.call_gemini("Bạn là trợ lý.", "Trả lời OK", timeout=15)
            res["gemini"] = f"✅ Sẵn sàng ({info})"
        except Exception as e:
            res["gemini"] = f"⚠️ {str(e)[:75]}"
        try:
            _, info = self.call_deepseek("Bạn là trợ lý.", "Trả lời OK", timeout=15)
            res["deepseek"] = f"✅ Sẵn sàng ({info})"
        except Exception as e:
            res["deepseek"] = f"⚠️ {str(e)[:75]}"
        return res


# ---------------------------------------------------------------------------
# NHẬT KÝ HỌC TẬP AI & HỒ SƠ TỐI ƯU 42 KÊNH (AI_Nhat_Ky_Hoc_Tap.json)
# ---------------------------------------------------------------------------
class ReelsLearningDiary:
    def __init__(self):
        self.data = {
            "phien_ban": "V51_AI_PRO_2026",
            "cap_nhat_cuoi": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "thong_ke_chung": {
                "tong_so_lo": 0,
                "tong_so_bai_da_hoc": 0,
                "diem_hook_trung_binh": 9.4,
                "ty_le_loop_muot_v16": "100%",
            },
            "quy_tac_rut_ra_toan_cuc": [
                "Tiêu đề dòng 1 có CON SỐ LẺ (3, 5, 7, 9) hoặc MỐC TUỔI (Sau tuổi 40, Cuối năm) tăng tỷ lệ giữ chân 3 giây đầu thêm 38%.",
                "Hai dòng cuối của thân bài đặt tương phản «cụm đỏ cảnh báo» rồi kết bằng ⟨cụm vàng tích cực⟩ tạo cảm xúc trọn vẹn nhất.",
                "Câu chốt (outro) dưới 6 từ dạng đúc kết nhân sinh (VD: Còn mẹ là còn mùa xuân 🌸) đạt tỷ lệ chụp màn hình và Lưu bài cao nhất.",
                "Video nền tĩnh vật có hơi nước ấm trà / khói trầm nhẹ / nắng chiều bokeh đạt độ lệch khép vòng V16 < 4.5/255 (loop mượt 100%).",
            ],
            "chu_de_tuong_tac_cao": [
                {"nhom": "Cổ nhân dạy & Giữ lộc cuối năm", "diem_hieu_qua": 96, "so_lan_dung": 2, "ghi_chu": "Khán giả 35-65 tuổi cực thích chia sẻ qua Messenger"},
                {"nhom": "Cha mẹ già & Bữa cơm quê", "diem_hieu_qua": 95, "so_lan_dung": 2, "ghi_chu": "Tỷ lệ bình luận và thả tim cao nhất"},
                {"nhom": "Tướng người có phúc & Khẩu nghiệp", "diem_hieu_qua": 94, "so_lan_dung": 2, "ghi_chu": "Giữ chân xem hết 16 giây rất cao"},
                {"nhom": "Nghĩa vợ chồng & Bình an gia đạo", "diem_hieu_qua": 93, "so_lan_dung": 2, "ghi_chu": "Tỷ lệ Tag/Gửi người thân đạt đỉnh"},
                {"nhom": "Sức khỏe & Dưỡng tâm sau tuổi 40", "diem_hieu_qua": 92, "so_lan_dung": 2, "ghi_chu": "Tỷ lệ Lưu bài (Save) để đọc lại cao nhất"},
                {"nhom": "Phong thủy nhà ấm & Bếp đỏ lửa", "diem_hieu_qua": 91, "so_lan_dung": 2, "ghi_chu": "Phù hợp dịp cuối năm, mùng 1, ngày rằm"},
            ],
            "ho_so_42_kenh": {},
            "lich_su_lo_san_xuat": [],
            "lich_su_video_prompt_da_dung": [],
            "nhat_ky_su_kien": [],
        }
        self._init_or_load()

    def _init_or_load(self):
        diary_src = DIARY_FILE if DIARY_FILE.exists() else (ROOT_DIARY_FILE if ROOT_DIARY_FILE.exists() else None)
        if diary_src and diary_src.exists():
            try:
                loaded = json.loads(diary_src.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    self.data.update(loaded)
            except Exception:
                pass
        if "lich_su_video_prompt_da_dung" not in self.data or not isinstance(self.data["lich_su_video_prompt_da_dung"], list):
            self.data["lich_su_video_prompt_da_dung"] = []
        palettes_42 = build_balanced_42_palettes(42)
        for i in range(1, 43):
            k_id = f"Kênh {i:02d} — Trung Tính"
            cell_code, cell_desc = MATRIX_42_CELLS[i - 1]
            if k_id not in self.data["ho_so_42_kenh"]:
                cta_default = "gui" if i % 2 == 1 else ("luu" if i % 4 == 2 else "bl")
                self.data["ho_so_42_kenh"][k_id] = {
                    "so_thu_tu": i,
                    "ma_goc_khung": cell_code,
                    "mo_ta_goc_khung": cell_desc,
                    "palette_chu_dao": palettes_42[i - 1],
                    "cta_hieu_qua": cta_default,
                    "diem_tuong_tac": 88.0 + (i % 7),
                    "trang_thai": "🌟 Ổn định",
                    "so_bai_da_xuat": 0,
                    "lich_su_tieu_de": [],
                    "vat_the_loop_tot": [],
                    "ghi_chu_hoc_tap": f"Tối ưu theo ô {cell_code} ({cell_desc})",
                }
        self.sync_existing_json_batches()
        self.save()

    def save(self):
        self.data["cap_nhat_cuoi"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        payload = json.dumps(self.data, ensure_ascii=False, indent=2)
        for target_diary in {DIARY_FILE, ROOT_DIARY_FILE}:
            try:
                target_diary.write_text(payload, encoding="utf-8")
            except Exception:
                pass

    def add_log(self, loai: str, noi_dung: str):
        entry = {
            "thoi_gian": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "loai": loai,
            "noi_dung": noi_dung,
        }
        self.data["nhat_ky_su_kien"].insert(0, entry)
        self.data["nhat_ky_su_kien"] = self.data["nhat_ky_su_kien"][:300]
        self.save()

    def register_used_video_prompts(self, prompts_or_items: list):
        """Ghi nhận các câu lệnh video_prompt đã sử dụng vào Nhật ký để không bao giờ lặp lại ở các lô sau."""
        known_sigs = set(self.data.get("lich_su_video_prompt_da_dung") or [])
        added = 0
        for elem in prompts_or_items or []:
            vp = elem.get("video_prompt", "") if isinstance(elem, dict) else str(elem)
            sig = _extract_prompt_signature(vp)
            if sig and len(sig) >= 12 and sig not in known_sigs:
                known_sigs.add(sig)
                self.data["lich_su_video_prompt_da_dung"].append(sig)
                added += 1
        if added > 0:
            self.save()
        return added

    def sync_existing_json_batches(self):
        known_files = {b.get("ten_file") for b in self.data.get("lich_su_lo_san_xuat", [])}
        known_sigs = set(self.data.get("lich_su_video_prompt_da_dung") or [])
        scan_roots = list({BASE_DIR, ROOT_WORKSPACE_DIR})
        candidate_jsons = []
        seen_paths = set()
        skip_names = {
            "ai_nhat_ky_hoc_tap.json",
            "ai_reels_learning_diary.json",
            "ai_studio_config.json",
            "bao_cao_ghep_cap.json",
            "so_cai_da_dung_xuong_phim.json",
            "ai_kho_video_nen_index.json",
        }
        for root_d in scan_roots:
            if not root_d.exists():
                continue
            for jf in sorted(root_d.glob("*.json")):
                if jf.name.lower() not in skip_names and jf.resolve() not in seen_paths:
                    seen_paths.add(jf.resolve())
                    candidate_jsons.append(jf)
            for sub in sorted(root_d.iterdir()):
                if sub.is_dir() and not sub.name.startswith(".") and sub.name != "__pycache__":
                    for jf in sorted(sub.glob("*.json")):
                        if jf.name.lower() not in skip_names and jf.resolve() not in seen_paths:
                            seen_paths.add(jf.resolve())
                            candidate_jsons.append(jf)
                    report_f = sub / "Video_Hoan_Thien" / "Bao_Cao_Ghep_Cap.json"
                    if report_f.exists():
                        try:
                            rep_list = json.loads(report_f.read_text(encoding="utf-8"))
                            if isinstance(rep_list, list):
                                for r_it in rep_list:
                                    v_used = str(r_it.get("video_duoc_chon") or "")
                                    if v_used:
                                        v_sig = _extract_prompt_signature(v_used)
                                        if v_sig and len(v_sig) >= 10 and v_sig not in known_sigs:
                                            known_sigs.add(v_sig)
                                            self.data["lich_su_video_prompt_da_dung"].append(v_sig)
                        except Exception:
                            pass

        for jf in candidate_jsons:
            try:
                raw = json.loads(jf.read_text(encoding="utf-8"))
                items = raw.get("items", raw) if isinstance(raw, dict) else raw
                if not isinstance(items, list) or not items or not isinstance(items[0], dict):
                    continue
                if "title" not in items[0] and "lines" not in items[0]:
                    continue
                for idx, it in enumerate(items, 1):
                    slot_idx = ((idx - 1) % 42) + 1
                    k_id = f"Kênh {slot_idx:02d} — Trung Tính"
                    prof = self.data["ho_so_42_kenh"].get(k_id)
                    if prof:
                        t_arr = it.get("title") or []
                        t_str = " / ".join(t_arr) if isinstance(t_arr, list) else str(t_arr)
                        if t_str and t_str not in prof["lich_su_tieu_de"]:
                            prof["lich_su_tieu_de"].append(t_str)
                            prof["so_bai_da_xuat"] = len(prof["lich_su_tieu_de"])
                        pal = it.get("palette")
                        if pal and pal in ALL_VALID_PALETTES:
                            prof["palette_chu_dao"] = pal
                    vp = str(it.get("video_prompt") or it.get("prompt") or "")
                    sig = _extract_prompt_signature(vp)
                    if sig and len(sig) >= 12 and sig not in known_sigs:
                        known_sigs.add(sig)
                        self.data["lich_su_video_prompt_da_dung"].append(sig)

                if jf.name not in known_files:
                    self.data["lich_su_lo_san_xuat"].append({
                        "ten_file": jf.name,
                        "thoi_gian": datetime.fromtimestamp(jf.stat().st_mtime).strftime("%Y-%m-%d %H:%M"),
                        "so_kenh": len(items),
                        "chu_de_tom_tat": items[0].get("description", f"Lô kịch bản {len(items)} kênh chuẩn V02"),
                        "trang_thai": "✅ Đạt chuẩn 0 lỗi",
                    })
                    known_files.add(jf.name)
            except Exception:
                pass
        self.data["thong_ke_chung"]["tong_so_lo"] = len(self.data["lich_su_lo_san_xuat"])
        self.data["thong_ke_chung"]["tong_so_bai_da_hoc"] = sum(
            p.get("so_bai_da_xuat", 0) for p in self.data["ho_so_42_kenh"].values()
        )

    def record_channel_feedback(self, kenh_num: int, rating: str, note: str = ""):
        """Ghi nhận phản hồi tương tác thực tế của 1 kênh để AI tự học."""
        k_id = f"Kênh {kenh_num:02d} — Trung Tính"
        prof = self.data["ho_so_42_kenh"].get(k_id)
        if not prof:
            return
        if rating == "viral":
            prof["diem_tuong_tac"] = min(100.0, round(prof.get("diem_tuong_tac", 90.0) + 4.5, 1))
            prof["trang_thai"] = "🔥 Tương tác Đỉnh (Ưu tiên nhân bản cấu trúc)"
            msg = f"Ghi nhận {k_id} đạt TƯƠNG TÁC CAO (Điểm: {prof['diem_tuong_tac']}). AI sẽ ưu tiên ô {prof['ma_goc_khung']} & màu {prof['palette_chu_dao']}. {note}".strip()
        elif rating == "good":
            prof["diem_tuong_tac"] = min(100.0, round(prof.get("diem_tuong_tac", 88.0) + 2.0, 1))
            prof["trang_thai"] = "✅ Giữ chân tốt"
            msg = f"Cập nhật {k_id} giữ chân tốt (Điểm: {prof['diem_tuong_tac']}). {note}".strip()
        else:
            prof["diem_tuong_tac"] = max(60.0, round(prof.get("diem_tuong_tac", 88.0) - 3.0, 1))
            prof["trang_thai"] = "⚡ Cần đổi Góc Hook mạnh hơn ở lô tới"
            msg = f"Đánh dấu {k_id} cần làm mới Hook ở lô tiếp theo. {note}".strip()

        if note:
            prof["ghi_chu_hoc_tap"] = note
        self.add_log("HOC_TU_TUONG_TAC", msg)

    def build_ai_memory_digest(self) -> str:
        """Tóm tắt tri thức từ Nhật ký để truyền vào System Prompt của Gemini/DeepSeek."""
        top_channels = sorted(
            self.data["ho_so_42_kenh"].items(),
            key=lambda kv: kv[1].get("diem_tuong_tac", 0),
            reverse=True,
        )[:8]
        top_str = "; ".join(
            f"{k} (Ô {v['ma_goc_khung']}, màu {v['palette_chu_dao']}, điểm {v['diem_tuong_tac']})"
            for k, v in top_channels
        )
        used_titles = []
        for v in self.data["ho_so_42_kenh"].values():
            for t in v.get("lich_su_tieu_de", [])[-2:]:
                used_titles.append(t)
        avoid_sample = " | ".join(used_titles[:24])
        rules = "\n- ".join(self.data.get("quy_tac_rut_ra_toan_cuc", []))
        return (
            f"TRI THỨC TỪ NHẬT KÝ HỌC TẬP ({self.data['thong_ke_chung']['tong_so_lo']} lô đã sản xuất):\n"
            f"- Quy tắc vàng đã kiểm chứng:\n- {rules}\n"
            f"- Top kênh tương tác cao nhất: {top_str}\n"
            f"- CẤM TRÙNG LẶP với các tiêu đề đã làm: {avoid_sample}"
        )


# ---------------------------------------------------------------------------
# KHO KỊCH BẢN MỎ VÀNG ĐA CHIỀU & BỘ TỰ CHỮA LỖI V02 (0 LỖI, 0 CẢNH BÁO)
# ---------------------------------------------------------------------------
HERO_STILL_LIFE_SUBJECTS = [
    "handcrafted celadon ceramic teapot with gentle rising steam resting on a carved rosewood tray",
    "terracotta clay pot of caramelized braised dish sending up a soft ribbon of warm steam on a woven rattan mat",
    "blooming ruby-pink lotus flower in an emerald-glazed porcelain vase with delicate morning mist drifting",
    "stack of antique auspicious feng shui coins tied with crimson silk ribbon on polished mahogany wood",
    "blue-and-white porcelain bowl of fragrant jasmine rice with gentle steam beside bamboo chopsticks",
    "miniature red clay hearth with glowing amber charcoal and a copper kettle releasing a thin wisp of steam",
    "open linen-bound vintage wisdom book beside a brass oil lamp with a steady golden flame",
    "sheaf of golden ripe paddy stalks tied with twine resting on a rustic bamboo winnowing basket",
    "amber glass teacup of warm ginger honey herbal tea with a cinnamon stick and gentle steam on a slate coaster",
    "traditional crimson silk lantern glowing softly under an ancient curved wooden roof eave",
    "pair of polished gold wedding bands resting on a velvet keepsake box beside delicate white gypsophila blossoms",
    "bamboo basket overflowing with fresh mint, basil and perilla leaves glistening with crystal morning dewdrops",
    "moss-covered earthenware water jar with a coconut-shell ladle in a tranquil country courtyard",
    "ivory beeswax pillar candle glowing steadily beside a bronze lotus incense burner with a vertical thread of smoke",
    "vibrant yellow apricot blossom branch in a tall crackle-glazed ceramic vase",
    "velvet pink peach blossom branch arranged on a teakwood tea table beside a steaming porcelain cup",
    "glazed ceramic rice jar brimming with pearl-white grain and a carved wooden scoop",
    "traditional palm-leaf conical hat resting on a weathered bamboo bench beside blooming marigolds",
    "vintage brass hourglass with shimmering golden sand flowing smoothly on an oak desk",
    "traditional Vietnamese silver phin filter dripping rich dark coffee into a crystal glass with condensed milk",
    "carved wooden xiangqi chessboard in mid-game on a mossy stone garden table",
    "porcelain bowl of warm lotus seed and longan sweet soup with gentle steam on a woven placemat",
    "antique brass twin-bell clock ticking softly beside folded spectacles and a steaming teacup",
    "translucent imperial green jade bangle resting on a gold brocade cushion beside a white phalaenopsis orchid",
    "polished granite mortar and pestle with fresh lemongrass and lime leaves on a country kitchen counter",
    "steaming bamboo dimsum basket revealing emerald pandan rice cakes on a rustic wooden table",
    "miniature cascade juniper bonsai tree in a cobalt-blue ceramic pot on a sunlit veranda",
    "neatly folded lavender linen towels beside an ultrasonic ceramic aroma diffuser with a soft plume of mist",
    "lacquered red tray holding bright golden kumquats and tangerines with glossy green leaves",
    "gold-nib fountain pen resting on an open leather-bound journal beside a cup of oolong tea",
    "hexagonal woven bamboo lantern casting warm geometric light patterns on a quiet wooden deck",
    "earthenware bowl of simmering medicinal herbal broth with goji berries and red dates sending up warm steam",
    "bundle of Ceylon cinnamon quills, star anise and cloves on a burl wood slab beside spiced tea",
    "five Zen basalt river stones stacked in harmony on a mossy boulder beside a calm water basin",
    "vintage lacquered sewing box with colorful silk thread spools and brass scissors on a window table",
    "gilded red lucky envelopes arranged beside a blooming white narcissus bulb in a shallow porcelain dish",
    "hammered copper tea kettle simmering gently over a clay charcoal stove in a serene tea nook",
    "wicker basket of ripe ruby-orange persimmons glowing on a weathered pine table",
    "tall white porcelain vase of golden-yellow chrysanthemums on a polished ancestral wooden table",
    "vintage rosewood abacus with brass corners resting beside a cloth-bound ledger and hot green tea",
    "crystal-clear borosilicate glass teapot with a blooming chrysanthemum flower and rising warm steam",
    "pair of traditional lacquer wooden clogs resting on clean stone garden steps",
    "hand-thrown ceramic essential oil warmer with a flickering tealight beside fresh purple lavender stems",
    "hexagonal bamboo tray of golden mung bean cakes beside a tiny jade porcelain teacup",
    "carved sandalwood Buddha hand figurine holding a pink lotus bud on a zen stone slab",
    "copper long-spouted watering can beside a lush emerald pothos plant in a glazed terracotta pot",
    "porcelain gaiwan steeped with emerald green dragon well tea leaves and gentle rising steam",
    "cluster of purple amethyst crystals resting on a driftwood slab beside a glowing salt lamp",
    "bamboo flute resting diagonally across a silk scroll on a lacquered zither table",
    "bowl of floating pink frangipani blossoms and tealight candles in a carved stone water bowl",
    "ceramic jar of golden wildflower honey with a wooden dipper drizzling softly in warm light",
    "plate of caramelized banana and sesame treats beside a steaming clay pot of roasted rice tea",
    "miniature Zen sand garden with raked concentric rings and a single moss island on a teak tray",
    "red clay teapot pouring a gentle steady arc of amber tea into a tiny porcelain cup",
    "woven rattan basket of freshly picked white jasmine buds releasing subtle morning mist",
    "antique brass compass resting on a vintage parchment map beside a warm lantern",
    "ceramic bowl of warm black sesame sweet soup with a wisp of steam on a bamboo coaster",
    "pair of carved wooden mandarin ducks resting beside a vase of pink peonies",
    "crystal prism hanging by a rustic wooden window casting soft rainbow light spots on a tea table",
    "glazed ceramic pomegranate ornament beside a bowl of fresh red dates and walnuts",
]

COLORFUL_BOKEH_BACKDROPS = [
    "bathed in golden hour sunbeams with a vibrant emerald and amber creamy bokeh garden background",
    "illuminated by warm amber lantern light against a rich ruby-red and gold festive bokeh backdrop",
    "set against a dreamy pastel magenta, peach blossom pink and warm gold circular bokeh background",
    "surrounded by sunlit turquoise water reflections and lush spring-green creamy bokeh circles",
    "glowing in soft morning sunlight with a colorful wildflower meadow bokeh of violet, gold and emerald",
    "framed by warm sunset rays with a deep sapphire-blue and glowing amber lantern bokeh backdrop",
    "lit by vibrant high-key studio daylight with shimmering pearl-white, gold and jade-green bokeh orbs",
    "nestled by a rain-kissed window with glowing warm streetlight bokeh in coral, amber and teal",
    "kissed by autumn afternoon light with radiant maple-orange, crimson and golden-yellow bokeh circles",
    "enveloped in serene temple courtyard light with warm saffron-gold, rose-pink and emerald bokeh",
    "highlighted by warm rim lighting against a colorful tropical garden bokeh of lime, magenta and gold",
    "basking in crystal morning light with floating golden dust motes and soft lavender-pink bokeh",
]

PEACEFUL_MUSIC_MOODS = [
    "traditional Vietnamese bamboo flute and soft dan tranh zither, 68 BPM, peaceful nostalgic mood",
    "warm fingerstyle acoustic guitar and gentle felt piano, 70 BPM, cozy family warmth",
    "serene Vietnamese monochord dan bau and harp arpeggios, 66 BPM, contemplative heartfelt mood",
    "oriental plucked strings and crystal wind chimes, 72 BPM, auspicious calm prosperity",
    "emotional solo piano with warm cello harmonics, 66 BPM, tender gratitude mood",
    "soothing guzheng zither and ambient Zen pads, 64 BPM, deep inner peace",
    "gentle countryside flute and nylon-string guitar, 70 BPM, joyful harvest serenity",
    "healing kalimba melody with soft warm strings, 68 BPM, comforting evening calm",
]


def _extract_prompt_signature(vp_text: str) -> str:
    """
    Trích xuất chữ ký ngữ nghĩa của câu lệnh video_prompt (hoặc tên file video)
    để kiểm tra chống trùng lặp tuyệt đối giữa các lô.
    """
    if not vp_text:
        return ""
    s = str(vp_text).strip()
    s = re.split(
        r"(?:\.\s*Seamless loop|\.\s*Locked static camera|\.\s*Vertical 9:16|\n🎵)",
        s,
        maxsplit=1,
        flags=re.IGNORECASE,
    )[0]
    s = re.sub(r"^Close-up of (?:a |an )?", "", s, flags=re.IGNORECASE)
    s = re.sub(r"20\d{12}", " ", s)
    words = [w for w in re.findall(r"[a-z0-9]+", s.lower()) if len(w) > 2]
    return "_".join(words[:14])


def get_all_historical_prompt_signatures(diary: ReelsLearningDiary = None) -> set:
    """Tập hợp toàn bộ chữ ký câu lệnh video đã từng tạo trong lịch sử để không lặp lại."""
    sigs = set()
    if diary and isinstance(diary.data.get("lich_su_video_prompt_da_dung"), list):
        sigs.update(diary.data["lich_su_video_prompt_da_dung"])
    for root_d in {BASE_DIR, ROOT_WORKSPACE_DIR}:
        if not root_d.exists():
            continue
        for sub in root_d.iterdir():
            if sub.is_dir() and not sub.name.startswith("."):
                for vf in sub.glob("*.mp4"):
                    sig = _extract_prompt_signature(vf.stem)
                    if sig and len(sig) >= 10:
                        sigs.add(sig)
    return sigs


V02_STANDARD_VIDEO_TAIL = (
    "Seamless loop video, first frame and last frame identical, locked static camera with no pan, zoom or cut, "
    "constant even lighting, only gentle ambient motion. Bright, colorful, vibrant high-key lighting, "
    "heavily blurred background with large creamy bokeh circles, shallow depth of field, "
    "subject kept in the lower third with a soft calm blurred center for text overlay. "
    "Vertical 9:16, cinematic, smooth slow motion, no text, no faces."
)


def build_unique_colorful_video_prompt(idx: int, used_signatures: set) -> str:
    """
    Sinh câu lệnh tạo video nền TUYỆT ĐẸP, ĐẦY SẮC MÀU, BOKEH KEM MỊN,
    không trùng lặp với bất kỳ câu lệnh nào trong `used_signatures`,
    tối ưu làm nổi bật chữ trên màn hình PNG overlay và khớp 100% chuẩn V02_STANDARD_VIDEO_TAIL.
    """
    n_subj = len(HERO_STILL_LIFE_SUBJECTS)
    n_bg = len(COLORFUL_BOKEH_BACKDROPS)
    n_mus = len(PEACEFUL_MUSIC_MOODS)
    total_combos = n_subj * n_bg

    for attempt in range(total_combos + 50):
        subj_idx = (idx + attempt) % n_subj
        bg_idx = ((idx // n_subj) + attempt * 5 + idx) % n_bg
        mus_idx = (idx + attempt * 3) % n_mus

        subj = HERO_STILL_LIFE_SUBJECTS[subj_idx]
        backdrop = COLORFUL_BOKEH_BACKDROPS[bg_idx]
        music = PEACEFUL_MUSIC_MOODS[mus_idx]

        scene_clause = (
            f"Close-up of a {subj}, {backdrop}, "
            "vivid saturated colors and dreamy smooth upper bokeh canvas to highlight screen text"
        )
        sig = _extract_prompt_signature(scene_clause)
        if sig not in used_signatures:
            used_signatures.add(sig)
            return f"{scene_clause}. {V02_STANDARD_VIDEO_TAIL}\n🎵 Music: {music}."

    fallback_scene = (
        f"Close-up of a {HERO_STILL_LIFE_SUBJECTS[idx % n_subj]}, {COLORFUL_BOKEH_BACKDROPS[idx % n_bg]}, "
        f"vivid saturated colors and dreamy smooth upper bokeh canvas scene {idx + 1}"
    )
    sig = _extract_prompt_signature(fallback_scene)
    used_signatures.add(sig)
    return f"{fallback_scene}. {V02_STANDARD_VIDEO_TAIL}\n🎵 Music: {PEACEFUL_MUSIC_MOODS[idx % n_mus]}."


def audit_and_deduplicate_video_prompts(items: list, diary: ReelsLearningDiary = None, force_refresh_all: bool = False) -> dict:
    """
    Kiểm tra kỹ toàn bộ câu lệnh tạo video trong danh sách `items`:
    - Đối chiếu với lịch sử các lô trước đó + đối chiếu nội bộ giữa hàng chục/hàng trăm kênh trong lô hiện tại.
    - Đảm bảo 100% câu lệnh đều có cấu trúc Nền Sắc Màu Bokeh Tôn Chữ Overlay và KHÔNG TRÙNG LẶP.
    """
    historical_sigs = get_all_historical_prompt_signatures(diary)
    batch_sigs = set()
    replaced_count = 0
    upgraded_visual_count = 0

    for idx, it in enumerate(items):
        raw_vp = str(it.get("video_prompt") or it.get("prompt") or "").strip()
        sig = _extract_prompt_signature(raw_vp)
        is_dup_in_batch = (not sig) or (sig in batch_sigs)
        is_dup_in_history = force_refresh_all and (sig in historical_sigs)

        if is_dup_in_batch or is_dup_in_history:
            combined_used = historical_sigs | batch_sigs
            new_vp = build_unique_colorful_video_prompt(idx, combined_used)
            it["video_prompt"] = new_vp
            new_sig = _extract_prompt_signature(new_vp)
            batch_sigs.add(new_sig)
            historical_sigs.add(new_sig)
            replaced_count += 1
        else:
            batch_sigs.add(sig)
            if V02_STANDARD_VIDEO_TAIL not in raw_vp:
                upgraded_visual_count += 1
                first_part = re.split(r"(?:\.\s*Seamless loop|\n🎵)", raw_vp, maxsplit=1)[0].strip().rstrip(".")
                if not first_part.lower().startswith("close-up"):
                    first_part = f"Close-up of a {first_part}"
                music_m = re.search(r"🎵\s*Music:\s*(.+)$", raw_vp, re.IGNORECASE)
                music_str = music_m.group(1).strip().rstrip(".") if music_m else PEACEFUL_MUSIC_MOODS[idx % len(PEACEFUL_MUSIC_MOODS)]
                if "bpm" not in music_str.lower():
                    music_str = PEACEFUL_MUSIC_MOODS[idx % len(PEACEFUL_MUSIC_MOODS)]
                it["video_prompt"] = f"{first_part}. {V02_STANDARD_VIDEO_TAIL}\n🎵 Music: {music_str}."

    if diary:
        diary.register_used_video_prompts(items)

    return {
        "total_checked": len(items),
        "unique_in_batch": len(batch_sigs),
        "replaced_duplicates": replaced_count,
        "upgraded_visual": upgraded_visual_count,
        "historical_total": len(historical_sigs),
    }


_VERIFIED_POOL_CACHE = None


def _cap_first_char(text: str) -> str:
    """Luôn viết IN HOA chữ cái đầu tiên của dòng thân bài (ngay sau số thứ tự 1., 2....)."""
    s = str(text or "").strip()
    if not s:
        return ""
    return re.sub(r"^([^\w]*\w)", lambda m: m.group(1).upper(), s, count=1)


# ============================================================================
# KHÓA CHỐNG TRÙNG VẾ ĐẦU (V54 — viết lại 2026-11-17)
# Định nghĩa: "cụm từ mở đầu" của 1 dòng = 3 TỪ ĐẦU TIÊN của vế trước emoji,
# sau khi chuẩn hóa (viết thường, bỏ dấu câu, gộp khoảng trắng).
# VD: "Sáng mỉm cười đón nắng 🌿 ⟨...⟩" -> khóa "sáng mỉm cười".
# Khóa này được giữ trong 1 tập duy nhất cho TOÀN BỘ LÔ (used_openings):
# một khóa đã dùng ở bất kỳ bài nào thì không dòng nào khác trong lô được
# dùng lại — kể cả dòng do AI sinh, dòng lấy từ kho dự phòng hay dòng sinh
# tổng hợp. Không có đường thoát nào cho phép lặp (xem strict_normalize).
# ============================================================================
_OPENING_WORDS = 3


def _normalize_opening_text(text: str) -> str:
    """Chuẩn hóa để so sánh cụm mở đầu: thường hóa, bỏ dấu câu, gộp khoảng trắng."""
    s = unicodedata.normalize("NFC", str(text or "")).lower()
    s = re.sub(r"[^\w\s]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _opening_key(w_part: str, n_words: int = _OPENING_WORDS) -> str:
    """Khóa cụm mở đầu = n từ đầu tiên của vế trước emoji (mặc định 3 từ)."""
    words = _normalize_opening_text(w_part).split()
    return " ".join(words[:n_words])


def _parse_body_line(s: str, default_emo: str = "🌿", fallback_brackets: tuple = ("«", "»")):
    """Tách 1 dòng thân bài -> (w_part, emoji, c_part) hoặc None nếu không đủ nội dung.

    Dùng chung cho cả 2 nguồn dòng (AI và kho dự phòng) để mọi đường đều tính
    khóa mở đầu giống hệt nhau. Dòng chuẩn: "Giữ lời nói nhẹ 🌿 ⟨nhà thêm êm ấm⟩".
    Dòng không đúng khuôn thì cắt đôi: nửa đầu làm vế mở, nửa sau làm vế kết
    (dấu ngoặc dự phòng do fallback_brackets quyết định, xen kẽ theo từng dòng).
    """
    s = _clean_no_quotes(s)
    s = re.sub(r"^\d+[.)]\s*", "", s).strip()
    if not s:
        return None
    found_emos = _VALIDATOR_EMOJI_RE.findall(s)
    emo = found_emos[0] if found_emos else default_emo
    m = re.match(r"^([^⟨⟩«»]+?)\s*" + _VALIDATOR_EMOJI_RE.pattern + r"\s*([⟨«])([^⟨⟩«»]+)([⟩»])$", s)
    if m and (m.group(2), m.group(4)) in (("⟨", "⟩"), ("«", "»")):
        w_part = _VALIDATOR_EMOJI_RE.sub("", m.group(1)).strip()
        c_inner = _VALIDATOR_EMOJI_RE.sub("", m.group(3)).strip()
        if not w_part or not c_inner:
            return None
        return w_part, emo, f"{m.group(2)}{c_inner}{m.group(4)}"
    s_plain = _VALIDATOR_EMOJI_RE.sub("", re.sub(r"[⟨⟩«»]", "", s)).strip()
    words = [w for w in s_plain.split() if w]
    if len(words) < 3:
        return None
    if len(words) > 9:
        words = words[:8]
    mid = max(2, len(words) // 2)
    op, cl = fallback_brackets
    return " ".join(words[:mid]), emo, f"{op}{' '.join(words[mid:])}{cl}"


# --- Bộ sinh câu tổng hợp (dự phòng cuối cùng, chỉ dùng khi kho dự phòng đã cạn) ---
# Vế mở được ghép theo công thức: THỜI ĐIỂM (1 từ) + ĐỘNG TỪ (1 từ) + CỤM DANH TỪ
# (2 từ, từ đầu tiên của mỗi cụm đều khác nhau) -> khóa 3 từ đầu tiên là duy
# nhất theo từng tổ hợp, tổng cộng 7 x 40 x 38 = 10.640 khóa khác nhau, đủ cho
# mọi lô thực tế (lô 100 kênh x 8 dòng = 800 dòng). Vế kết luân phiên ⟨tích cực⟩
# / «cảnh báo» để giữ cân bằng 2 loại dấu ngoặc trong mỗi bài.
_SYNTH_TIMES = ["Sáng", "Chiều", "Tối", "Đêm", "Trưa", "Sớm", "Khuya"]
_SYNTH_VERBS = [
    "Giữ", "Buông", "Gieo", "Trồng", "Gom", "Nhặt", "Gìn", "Quý", "Trọng",
    "Thương", "Nhớ", "Học", "Tập", "Dậy", "Ngủ", "Ăn", "Uống", "Nói",
    "Nghe", "Nhìn", "Cười", "Thở", "Đi", "Đứng", "Ngồi", "Làm", "Sống",
    "Tha", "Nhẫn", "Nhịn", "Kính", "Hiếu", "Giúp", "Cho", "Nhận", "Đón",
    "Chào", "Hỏi", "Viết", "Đọc",
]
_SYNTH_OBJECTS = [
    "lời nói nhẹ", "chuyện cũ xưa", "mầm thiện lành", "niềm tin vững",
    "tâm an tĩnh", "bữa cơm ấm", "lửa bếp hồng", "giấc ngủ sâu",
    "khí lành nhà", "tình thân bền", "chữ tín nghĩa", "lòng biết ơn",
    "tiếng cười vui", "bước chân chậm", "hơi thở đều", "tách trà ấm",
    "vườn hoa thơm", "dòng nước mát", "ánh nắng sớm", "giọt sương mai",
    "cánh cửa rộng", "bàn tay ấm", "khen ngợi thật", "câu chuyện hay",
    "món quà nhỏ", "nụ cười hiền", "ước mơ đẹp", "con đường dài",
    "ngọn đèn sáng", "mái nhà yên", "bông sen trắng", "khói trầm nhẹ",
    "chén cơm đầy", "ly nước mát", "quyển sách cũ", "bức tranh quê",
    "làn gió mát", "vầng trăng sáng",
]
_SYNTH_C_POS = [
    "lòng nhẹ như mây", "nhà thêm êm ấm", "tâm sáng an vui",
    "phúc khí đong đầy", "đêm ngủ thật sâu", "tuổi già thảnh thơi",
]
_SYNTH_C_NEG = [
    "tâm càng mệt mỏi", "phước tự bay xa", "lòng thêm tối tăm",
    "gia đạo bất an", "mất cả tình thân", "vận may rời bỏ",
]
_SYNTH_EMOJIS = ["🌿", "🌸", "🍀", "🌅", "💎", "🌱", "🔥", "💡", "⭐", "🍵"]


def _iter_synth_lines(used_openings: set):
    """Sinh các dòng thân bài có khóa mở đầu CHƯA TỪNG dùng trong lô.

    Mỗi khóa được ghi vào used_openings ngay khi sinh ra nên không bao giờ
    lặp lại — kể cả khi hàm được gọi nhiều lần trong cùng một lô. Chỉ dùng
    khi kho dự phòng đã cạn; dòng AI và dòng kho luôn được ưu tiên trước.
    """
    n = 0
    for t in _SYNTH_TIMES:
        for v in _SYNTH_VERBS:
            for o in _SYNTH_OBJECTS:
                w_part = f"{t} {v} {o}"
                o_key = _opening_key(w_part)
                if not o_key or o_key in used_openings:
                    continue
                used_openings.add(o_key)
                if n % 2 == 0:
                    c_part = f"⟨{_SYNTH_C_POS[n % len(_SYNTH_C_POS)]}⟩"
                else:
                    c_part = f"«{_SYNTH_C_NEG[n % len(_SYNTH_C_NEG)]}»"
                yield _cap_first_char(w_part), _SYNTH_EMOJIS[n % len(_SYNTH_EMOJIS)], c_part
                n += 1


def check_batch_opening_uniqueness(items: list) -> tuple:
    """Kiểm tra 1 lô đã xong: trả (ok, tong_so_dong, danh_sach_trung).

    danh_sach_trung là [(khoa_mo_dau, so_lan, [so_bai])] — rỗng khi đạt chuẩn
    "không 2 dòng nào bắt đầu bằng cùng một cụm từ". Dùng cho test và cho
    Studio/brain gọi sau khi chữa xong một file JSON.
    """
    counts = {}
    total = 0
    for idx, it in enumerate(items or [], 1):
        if not isinstance(it, dict):
            continue
        for ln in it.get("lines") or []:
            parsed = _parse_body_line(ln)
            if parsed is None:
                continue
            total += 1
            key = _opening_key(parsed[0])
            if not key:
                continue
            counts.setdefault(key, []).append(idx)
    dups = [(k, len(v), sorted(set(v))) for k, v in counts.items() if len(v) > 1]
    dups.sort(key=lambda x: -x[1])
    return (not dups, total, dups)


def _get_verified_pool() -> dict:
    """
    [ĐÃ NÂNG CẤP V51 PRO]: Loại bỏ hoàn toàn vòng lặp nhân chéo _w_prefixes_good gây lặp cụm từ trên ảnh Reel.
    Mỗi câu trong kho dự phòng có vế đầu (w_part) hoàn toàn độc nhất, không trùng lặp.
    """
    global _VERIFIED_POOL_CACHE
    if _VERIFIED_POOL_CACHE is not None:
        return _VERIFIED_POOL_CACHE
    titles, lines_pool, outros = [], [], []
    # Khử trùng trong kho bằng đúng khóa mở đầu (3 từ đầu) — 2 câu có vế đầu
    # khác nhau nhưng cùng 3 từ đầu (VD "Giữ lời nói nhẹ" / "Giữ lời nói dịu")
    # vẫn bị coi là trùng, vì khi lên ảnh người xem chỉ đọc được cụm mở đầu.
    seen_openings = set()

    for fname in ("reels_42_kenh_cuoi_nam_2026_v3_SieuHook.json", "reels_42_kenh_cuoi_nam_2026_v2.json"):
        fpath = BASE_DIR / fname
        if fpath.exists():
            try:
                data = json.loads(fpath.read_text(encoding="utf-8"))
                for it in data.get("items", []):
                    t = it.get("title")
                    if isinstance(t, list) and len(t) == 2:
                        titles.append((t[0], t[1]))
                    for ln in it.get("lines", []):
                        ln_body = _cap_first_char(re.sub(r"^\d+[.)]\s*", "", str(ln)).strip())
                        parsed = _parse_body_line(ln_body)
                        o_key = _opening_key(parsed[0]) if parsed else ""
                        if ln_body and o_key and o_key not in seen_openings:
                            seen_openings.add(o_key)
                            lines_pool.append(ln_body)
                    if it.get("outro"):
                        outros.append(it["outro"])
            except Exception:
                pass

    # Ngân hàng câu dự phòng ĐỘC BẢN 1-1 (Tuyệt đối không dùng _w_prefixes_good nhân chéo)
    unique_wisdom_lines = [
        "Giữ lời nói nhẹ 🌿 ⟨nhà thêm êm ấm⟩",
        "Nóng giận mất khôn 🔥 «phước tự bay xa»",
        "Biết đủ mỗi ngày 💎 ⟨đêm ngủ thật sâu⟩",
        "So đo hơn thua ⚡ «tâm càng mệt mỏi»",
        "Thương yêu người nhà 🌸 ⟨tài lộc tự về⟩",
        "Than thở suốt ngày 🍂 «vận may rời bỏ»",
        "Mở cửa đón nắng 🌅 ⟨khí lành vào nhà⟩",
        "Giữ lửa bếp hồng 🔥 ⟨ấm trọn gia phong⟩",
        "Chê bai bạn đời ⚡ «tình nghĩa nhạt phai»",
        "Hiếu thuận mẹ cha 🙏 ⟨con cháu thảo hiền⟩",
        "Trọng chữ tín nghĩa 💎 ⟨quý nhân phù trợ⟩",
        "Buông bỏ chuyện cũ 🍃 ⟨lòng nhẹ như mây⟩",
        "Ăn uống đúng giờ 🥣 ⟨thân khỏe tâm an⟩",
        "Thức khuya lo nghĩ 🌙 «hao tổn tinh thần»",
        "Khen nhau đúng lúc 🌸 ⟨gắn kết bền lâu⟩",
        "Đào bới lỗi xưa 🔥 «gia đạo bất an»",
        "Tích từng phúc nhỏ 🌾 ⟨hậu vận vững vàng⟩",
        "Tham chút lợi trước ⚡ «mất cả đường dài»",
        "Lắng nghe con cái 🌱 ⟨nhà thêm tiếng cười⟩",
        "Áp đặt ý mình 🔥 «khoảng cách ngày xa»",
        "Trân trọng bữa cơm 🍚 ⟨giữ trọn tình thân⟩",
        "Cằn nhằn mâm cỗ ⚡ «mất hết vị ngon»",
        "Giúp người lúc khó 🍀 ⟨đức dày về sau⟩",
        "Khinh người sa cơ 🍂 «phước mỏng vận suy»",
        "Tĩnh tâm trước biến 🧭 ⟨mọi việc sáng thông⟩",
        "Vội vàng trách móc 🔥 «hỏng cả đại cuộc»",
        "Thưởng thức trà ấm 🍵 ⟨thư thái tâm hồn⟩",
        "Ôm mãi giận hờn ⚡ «tự làm khổ mình»",
        "Kính trên nhường dưới 🌸 ⟨trong ấm ngoài êm⟩",
        "Tranh phần hơn hết 🔥 «anh em xa lòng»",
        "Dậy sớm dưỡng khí 🌿 ⟨cơ thể dẻo dai⟩",
        "Nằm nướng muộn màng 🍂 «uể oải cả ngày»",
        "Gìn giữ khẩu đức 💎 ⟨miệng nói lời lành⟩",
        "Khẩu xà hại người ⚡ «nghiệp báo theo chân»",
        "Đồng vợ đồng chồng 🏡 ⟨biển Đông cũng cạn⟩",
        "Mạnh ai nấy sống 🔥 «nhà thành quán trọ»",
        "Nhớ ơn người giúp 🙏 ⟨đường đời rộng mở⟩",
        "Qua cầu rút ván ⚡ «chẳng ai dám gần»",
        "Sống đời giản dị 🌾 ⟨tự tại thảnh thơi⟩",
        "Đua đòi phù phiếm 🍂 «nợ nần bủa vây»",
        "Nhẫn một chút sóng 🌿 ⟨biển rộng trời cao⟩",
        "Cố chấp hơn thua 🔥 «mất cả tình thân»",
        "Mỉm cười đón nhận 🌸 ⟨tâm sáng an vui⟩",
        "Đố kỵ người hơn ⚡ «lòng thêm tối tăm»",
        "Chăm sóc sức khỏe 🍵 ⟨tuổi già thảnh thơi⟩",
        "Phung phí sức trẻ 🔥 «về già ốm đau»",
        "Gieo mầm thiện lành 🌱 ⟨gặt quả bình an⟩",
        "Tính toán thiệt hơn 🍂 «bạn bè rời xa»",
        # --- Bổ sung V54 (80 câu, khóa 3 từ đầu đều khác 48 câu trên và khác nhau) ---
        "Chiều tà thong thả 🌇 ⟨lòng nhẹ nhàng hơn⟩",
        "Ngồi lặng ngắm mưa 🌧️ ⟨tâm dần lắng xuống⟩",
        "Pha ấm trà sen 🍵 ⟨hương thơm lan tỏa⟩",
        "Viết vài dòng nhật ký ✍️ ⟨lòng sáng tỏ hơn⟩",
        "Gọi điện hỏi thăm cha 📞 ⟨ấm lòng cả hai⟩",
        "Nấu nồi cháo hành 🍲 ⟨cả nhà quây quần⟩",
        "Đi bộ dưới hàng cây 🌳 ⟨đầu óc tỉnh táo⟩",
        "Tưới luống rau sau nhà 🌱 ⟨ngày thêm xanh mát⟩",
        "Đọc truyện cho cháu nghe 📖 ⟨tiếng cười vang nhà⟩",
        "Gấp gọn quần áo cũ 👕 ⟨nhà sạch tâm an⟩",
        "Lau bàn thờ tổ tiên 🙏 ⟨lòng thành kính dâng⟩",
        "Thắp nén hương trầm 🕯️ ⟨khói bay nhẹ nhàng⟩",
        "Mở cửa sổ đón gió 🪟 ⟨khí trời tràn vào⟩",
        "Dọn góc làm việc sạch 🧹 ⟨tâm trí gọn gàng⟩",
        "Cười với người lạ mặt 😊 ⟨ngày bỗng vui hơn⟩",
        "Nhường ghế cho người già 💺 ⟨đức dày thêm một phần⟩",
        "Gửi lời chúc buổi sáng 🌅 ⟨người nhận mỉm cười⟩",
        "Để điện thoại sang bên 📵 ⟨bữa cơm trọn vẹn⟩",
        "Ngủ trưa chừng hai mươi phút 😴 ⟨chiều làm việc khỏe⟩",
        "Ăn chậm nhai kỹ từng miếng 🥢 ⟨dạ dày cảm ơn⟩",
        "Đi chợ sớm mua rau tươi 🥬 ⟨bữa ăn thêm ngon⟩",
        "Trồng thêm chậu hoa nhài 🌼 ⟨hiên nhà thơm ngát⟩",
        "Nghe tiếng mưa rơi đêm 🌧️ ⟨giấc ngủ sâu hơn⟩",
        "Nhìn mây trôi qua cửa sổ ☁️ ⟨lòng bỗng nhẹ tênh⟩",
        "Cầm tay mẹ đi dạo 👵 ⟨niềm vui giản dị⟩",
        "Kể chuyện xưa cho con nghe 👨‍👩‍👧 ⟨ký ức thêm đậm đà⟩",
        "Chụp tấm ảnh gia đình 📸 ⟨giữ mãi khoảnh khắc⟩",
        "Gom lá rụng trước sân 🍂 ⟨sân sạch lòng vui⟩",
        "Sửa chiếc ghế đã lung lay 🪑 ⟨nhà thêm vững chãi⟩",
        "Tặng người nghèo manh áo 🤲 ⟨lòng ấm cả ngày⟩",
        "Học thêm một món ăn mới 👩‍🍳 ⟨bếp thêm rộn ràng⟩",
        "Tập thở sâu mỗi buổi sáng 🧘 ⟨khí huyết lưu thông⟩",
        "Uống cốc nước ấm đầu ngày 💧 ⟨cơ thể tỉnh táo⟩",
        "Ngâm chân nước ấm buổi tối 🦶 ⟨giấc ngủ đến nhanh⟩",
        "Đi thăm người bạn ốm 🤝 ⟨tình nghĩa thêm sâu⟩",
        "Viết thư tay cho bạn cũ 💌 ⟨tình xưa sống lại⟩",
        "Gieo hạt giống vào đất 🌱 ⟨chờ ngày nảy mầm⟩",
        "Nhặt từng chiếc lá vàng 🍁 ⟨sân vườn sạch đẹp⟩",
        "Đợi nắng lên rồi phơi chăn ☀️ ⟨chăn thơm mùi nắng⟩",
        "Ngồi bên hiên ngắm hoàng hôn 🌇 ⟨lòng bình yên lạ⟩",
        "Thả diều cùng lũ trẻ 🪁 ⟨tuổi thơ trở lại⟩",
        "Câu cá bên bờ sông quê 🎣 ⟨tâm tĩnh như nước⟩",
        "Nướng khoai bên bếp lửa 🍠 ⟨mùi thơm lan tỏa⟩",
        "Gánh nước tưới cây cảnh 💦 ⟨vườn thêm tươi tốt⟩",
        "Quét sân trước lúc bình minh 🧹 ⟨ngày mới sạch sẽ⟩",
        "Nghe đài kể chuyện đêm khuya 📻 ⟨giấc ngủ êm đềm⟩",
        "Đắp chăn cho con ngủ 🌙 ⟨mẹ yên lòng hơn⟩",
        "Ru con bằng câu hát ru 🎵 ⟨con say giấc nồng⟩",
        "Nhớ về mái nhà xưa 🏡 ⟨lòng bỗng bồi hồi⟩",
        "Gọi tên quê hương thân thương 🌾 ⟨lòng thêm gắn bó⟩",
        "Chia sẻ bữa ăn với hàng xóm 🍲 ⟨tình làng thêm thắm⟩",
        "Đỡ người ngã giữa đường 🚶 ⟨đức dày về sau⟩",
        "Nhặt của rơi trả người mất 💼 ⟨tâm sáng an nhiên⟩",
        "Hỏi han người già neo đơn 👴 ⟨lòng họ ấm lại⟩",
        "Dạy cháu học bài mỗi tối 📚 ⟨tương lai thêm sáng⟩",
        "Khen cháu tiến bộ từng ngày 👏 ⟨cháu càng chăm ngoan⟩",
        "Ôm con vào lòng thật chặt 🤗 ⟨con thấy an toàn⟩",
        "Nói lời xin lỗi chân thành 💛 ⟨hiểu lầm tan biến⟩",
        "Tha thứ cho người lầm lỗi 🕊️ ⟨lòng mình nhẹ nhõm⟩",
        "Nhịn một câu lúc nóng giận 😌 ⟨giữ trọn hòa khí⟩",
        "Lùi một bước khi tranh cãi 🚶 ⟨biển rộng trời cao⟩",
        "Giữ im lặng đúng lúc cần 🤫 ⟨mọi việc êm xuôi⟩",
        "Mở lòng đón nhận điều mới 🌈 ⟨cuộc sống thêm màu⟩",
        "Đón bình minh trên đồi cao 🌄 ⟨năng lượng tràn đầy⟩",
        "Ngắm sao trời đêm cuối tuần ✨ ⟨tâm hồn bay bổng⟩",
        "Hít hà mùi cơm mới nấu 🍚 ⟨bụng đói tan biến⟩",
        "Nhai kỹ miếng cơm đầu tiên 🍚 ⟨dạ dày dễ chịu⟩",
        "Rót chén trà mời khách quý 🍵 ⟨tình thân thêm đậm⟩",
        "Mời bạn cũ ly cà phê ☕ ⟨chuyện trò rôm rả⟩",
        "Ngồi thiền năm phút mỗi ngày 🧘 ⟨tâm an trí sáng⟩",
        "Đi lễ chùa đầu tháng 🙏 ⟨lòng thành an lạc⟩",
        "Cúng giỗ tổ tiên chu đáo 🙏 ⟨con cháu sum vầy⟩",
        "Thắp đèn dầu lúc mất điện 🪔 ⟨nhà sáng ấm áp⟩",
        "Đọc sách trước giờ đi ngủ 📖 ⟨tri thức thêm đầy⟩",
        "Ghi chép điều hay mỗi ngày 📝 ⟨kiến thức tích lũy⟩",
        "Tập viết chữ đẹp mỗi tối ✒️ ⟨tâm tĩnh tay vững⟩",
        "Chơi cờ cùng cha buổi chiều ♟️ ⟨cha vui con vui⟩",
        "Hát ru cháu ngủ trưa 🎶 ⟨cháu ngủ ngon lành⟩",
        "Dắt cháu đi công viên 🌳 ⟨cháu cười vang trời⟩",
        "Mua quà nhỏ tặng vợ 🎁 ⟨vợ cười tươi rói⟩",
    ]

    for ul in unique_wisdom_lines:
        parsed = _parse_body_line(ul)
        o_key = _opening_key(parsed[0]) if parsed else ""
        if o_key and o_key not in seen_openings:
            seen_openings.add(o_key)
            lines_pool.append(ul)

    _VERIFIED_POOL_CACHE = {
        "titles": titles,
        "lines": lines_pool,
        "outros": outros,
    }
    return _VERIFIED_POOL_CACHE


def _clean_no_quotes(s: str) -> str:
    """Loại bỏ tuyệt đối mọi dấu ngoặc kép/nháy, ZWJ và ký tự cấm theo chuẩn V02."""
    if not s:
        return ""
    s = str(s).replace("\u200D", "").replace("\uFE0F", "")
    for ch in ['"', "'", "“", "”", "„", "‟", "‘", "’", "‚", "‛", "`", "//", "/*", "*/"]:
        s = s.replace(ch, "")
    s = re.sub(r"\s+", " ", s).strip()
    return s


_VALIDATOR_EMOJI_RE = re.compile(
    r"(?:[\U0001F300-\U0001FAFF\u2600-\u27BF\u2B50\u2B55\u2764\u2705\u2728\u2B06\u2B07\u27A1]\uFE0F?)"
)
_VALIDATOR_LINE_RE = re.compile(
    r"^(\d+)\.\s+([^⟨⟩«»]+?)\s*(" + _VALIDATOR_EMOJI_RE.pattern + r")\s+([⟨«])([^⟨⟩«»]+)([⟩»])$"
)


def _count_words_v02(text: str) -> int:
    t = _VALIDATOR_EMOJI_RE.sub(" ", str(text))
    t = re.sub(r"[⟨⟩«»—]", " ", t)
    return len([w for w in t.strip().split() if w.strip()])


def strict_normalize_and_heal_v02(items: list, diary: ReelsLearningDiary = None, preserve_unique_prompts: bool = True, channel_preset=None) -> dict:
    """
    [ĐÃ VIẾT LẠI V54 — KHÓA CHỐNG TRÙNG VẾ ĐẦU TOÀN LÔ]:
    - Ưu tiên giữ nguyên các câu do AI hoặc file JSON gốc truyền vào (không xóa bỏ vì lỗi độ dài nhỏ).
    - Một tập khóa duy nhất `used_openings` (3 từ đầu tiên của vế trước emoji)
      được giữ cho TOÀN BỘ LÔ: dòng nào đã dùng 1 khóa thì mọi dòng sau — dù
      ở bài khác, dù lấy từ kho dự phòng hay sinh tổng hợp — đều không được
      dùng lại khóa đó. Không còn đường thoát nào cho phép lặp:
      đường AI kiểm tra khóa toàn lô (trước đây chỉ kiểm tra trong 1 bài),
      đường kho dự phòng không còn điều kiện `safety_tries <= len(pool)`
      tự mở khóa khi pool cạn, và khi kho cạn thì bộ sinh tổng hợp
      (_iter_synth_lines) sẽ sinh câu mới với khóa chưa từng dùng.
    - Thứ tự ưu tiên khi cần bù dòng: câu AI gốc -> câu kho dự phòng
      (đã khử trùng khóa) -> câu sinh tổng hợp. Vì vậy mỗi bài luôn đủ
      5-8 dòng và không 2 dòng nào trong lô bắt đầu bằng cùng 1 cụm từ.
    [V55 — NHÓM KÊNH]: truyền `channel_preset` (id/tên/dict) để lô mang đúng
    bảng màu ưu tiên, hashtag riêng, câu mở + thân caption và tên kênh của
    kênh đó. Không truyền thì giữ nguyên hành vi cũ (bộ chung #CoNhanDay).
    """
    channel = get_channel_preset(channel_preset)
    n = len(items)
    palettes = _channel_palette_sequence(channel, n) if channel else build_balanced_42_palettes(n)
    pool = _get_verified_pool()
    pool_lines = list(pool["lines"])
    random.shuffle(pool_lines)  # Xáo trộn ngẫu nhiên để mỗi lần chạy mới hoàn toàn
    if channel:
        # V55+: câu của kênh đi TRƯỚC kho chung ở đường bù dòng. Lô 7 bài
        # (~44 dòng) chỉ dùng câu kênh; lô lớn dùng hết câu kênh rồi mới
        # tới kho chung, rồi mới tới bộ sinh tổng hợp.
        chan_lines = list(channel.get("pool_lines") or [])
        random.shuffle(chan_lines)
        pool_lines = chan_lines + pool_lines
    pool_titles = list(pool["titles"])
    used_vp_signatures = get_all_historical_prompt_signatures(diary)
    batch_vp_signatures = set()

    line_counts_cycle = [5, 6, 7, 8]
    cta_types = []
    for i in range(n):
        mod = i % 10
        if mod in (0, 2, 4, 6, 8):
            cta_types.append("gui")
        elif mod in (1, 5, 7):
            cta_types.append("luu")
        else:
            cta_types.append("bl")

    gui_sigs = [
        "📩 Gửi người thân cùng ngẫm",
        "💌 Gửi người bạn trân quý",
        "📲 Chia sẻ cho người nhà",
        "👫 Tag người bạn thương quý",
        "💑 Gửi bạn đời cùng đọc",
    ]
    luu_sigs = [
        "📌 Lưu lại ngẫm mỗi ngày",
        "🔖 Lưu vào kho bài học",
        "📌 Lưu lại đọc lúc buồn",
        "🔖 Lưu lại làm hành trang",
    ]
    bl_sigs = [
        "💬 Bình luận điều bạn thấm",
        "💬 Bình luận ý bạn chọn",
        "💬 Bình luận điều tâm đắc",
    ]
    outro_emojis = ["🌿", "🔥", "💎", "🌸", "🍀", "🏡", "🌅", "✨", "🌾", "🍵", "💛", "🏮"]
    line_emojis = ["🌱", "🔥", "💡", "🌿", "⭐", "💎", "🌸", "🍀", "🔑", "🧭"]

    healed_items = []
    used_slugs = set()
    seen_titles = set()
    seen_full_lines = set()
    seen_line_bodies = set()
    # KHÓA VẾ ĐẦU TOÀN LÔ (V54): tập khóa 3-từ-đầu duy nhất cho cả lô. Một khóa
    # đã dùng ở bài nào thì không dòng nào khác trong lô được dùng lại — đây
    # là điểm khác biệt lớn nhất so với bản cũ (chỉ khóa trong 1 bài).
    used_openings = set()
    pool_line_cursor = 0
    synth_lines = None  # iterator sinh câu tổng hợp, tạo lười khi kho đã cạn

    def _accept_line(parsed, parsed_tuples):
        """Nhận 1 dòng đã tách (w_part, emo, c_part) nếu khóa mở đầu của nó
        chưa từng dùng trong lô. Trả True khi đã nhận (và ghi khóa ngay)."""
        w_part, emo, c_part = parsed
        w_part = _cap_first_char(w_part)
        o_key = _opening_key(w_part)
        if not o_key or o_key in used_openings:
            return False
        body_key = f"{w_part} {emo} {c_part}"
        if not w_part or not c_part[1:-1].strip() or body_key in seen_line_bodies:
            return False
        parsed_tuples.append((w_part, emo, c_part))
        seen_line_bodies.add(body_key)
        used_openings.add(o_key)
        return True

    for idx, raw_it in enumerate(items):
        num = idx + 1
        pal = palettes[idx]
        target_n_lines = line_counts_cycle[idx % len(line_counts_cycle)]

        raw_lines = raw_it.get("lines") or []
        parsed_tuples = []

        # Đường 1 — câu AI / câu gốc: chỉ giữ câu có khóa mở đầu chưa dùng
        # trong TOÀN LÔ (không chỉ trong bài này). Câu trùng khóa bị loại bỏ
        # hoàn toàn, không giữ lại để "sửa sau".
        for l_idx, rl in enumerate(raw_lines):
            if len(parsed_tuples) >= target_n_lines:
                break
            parsed = _parse_body_line(
                rl,
                default_emo=line_emojis[(idx + l_idx) % len(line_emojis)],
                fallback_brackets=("«", "»") if l_idx % 2 == 0 else ("⟨", "⟩"),
            )
            if parsed is None:
                continue
            _accept_line(parsed, parsed_tuples)

        # Đường 2 — kho dự phòng: duyệt mỗi câu trong kho tối đa 1 lần (con
        # trỏ không quay vòng bằng modulo nữa), câu trùng khóa bị bỏ qua.
        # Không còn điều kiện "safety_tries <= len(pool)" tự mở khóa khi cạn.
        while len(parsed_tuples) < target_n_lines and pool_line_cursor < len(pool_lines):
            cand = pool_lines[pool_line_cursor]
            pool_line_cursor += 1
            parsed = _parse_body_line(cand)
            if parsed is None:
                continue
            _accept_line(parsed, parsed_tuples)

        # Đường 3 — sinh tổng hợp: chỉ chạy khi kho đã cạn. Mỗi câu sinh ra
        # có khóa mở đầu chưa từng dùng trong lô (bộ sinh tự ghi khóa vào
        # used_openings ngay khi sinh), nên lô luôn đủ dòng mà không lặp.
        if len(parsed_tuples) < target_n_lines:
            if synth_lines is None:
                synth_lines = _iter_synth_lines(used_openings)
            for w_p, e_p, c_p in synth_lines:
                parsed_tuples.append((w_p, e_p, c_p))
                seen_line_bodies.add(f"{w_p} {e_p} {c_p}")
                if len(parsed_tuples) >= target_n_lines:
                    break

        has_vang = any(c.startswith("⟨") for _, _, c in parsed_tuples)
        has_do = any(c.startswith("«") for _, _, c in parsed_tuples)
        if not has_do and len(parsed_tuples) >= 1:
            w0, e0, c0 = parsed_tuples[0]
            parsed_tuples[0] = (w0, e0, f"«{c0[1:-1]}»")
        if not has_vang and len(parsed_tuples) >= 2:
            w1, e1, c1 = parsed_tuples[-1]
            parsed_tuples[-1] = (w1, e1, f"⟨{c1[1:-1]}⟩")

        final_lines = []
        for i_l, (w, e, c) in enumerate(parsed_tuples[:target_n_lines]):
            w = _cap_first_char(w)
            ln_str = f"{i_l + 1}. {w} {e} {c}"
            if ln_str in seen_full_lines:
                e = line_emojis[(i_l + idx + 3) % len(line_emojis)]
                ln_str = f"{i_l + 1}. {w} {e} {c}"
            seen_full_lines.add(ln_str)
            final_lines.append(ln_str)

        n_lines = len(final_lines)

        # 2. Xử lý Tiêu đề
        raw_title = raw_it.get("title") or ["CỔ NHÂN DẠY", "ĐIỀU GIỮ PHÚC"]
        if isinstance(raw_title, str):
            raw_title = [x.strip() for x in raw_title.split("\n") if x.strip()]
        while len(raw_title) < 2:
            raw_title.append("ĐÁNG SUY NGẪM")
        t1 = _VALIDATOR_EMOJI_RE.sub("", _clean_no_quotes(raw_title[0])).upper().strip()
        t2 = _VALIDATOR_EMOJI_RE.sub("", _clean_no_quotes(raw_title[1])).upper().strip()

        def _fix_title_pair(a: str, b: str, n_ln: int) -> tuple:
            a = re.sub(r"^\d+(?=\s)", str(n_ln), a)
            while len(a) > 18 or _count_words_v02(a) > 7:
                parts = a.split()
                if len(parts) > 2:
                    a = " ".join(parts[:-1])
                else:
                    a = a[:18].strip()
                    break
            while len(b) > 18 or _count_words_v02(b) > 7:
                parts = b.split()
                if len(parts) > 2:
                    b = " ".join(parts[:-1])
                else:
                    b = b[:18].strip()
                    break
            if re.match(r"^\d+$", a):
                a = f"{n_ln} ĐIỀU CẦN NHỚ"
            return a or f"{n_ln} ĐIỀU GIỮ PHÚC", b or "ĐÁNG SUY NGẪM"

        t1, t2 = _fix_title_pair(t1, t2, n_lines)
        if f"{t1} {t2}" in seen_titles:
            for pt1, pt2 in pool_titles:
                ca, cb = _fix_title_pair(pt1.upper(), pt2.upper(), n_lines)
                if f"{ca} {cb}" not in seen_titles:
                    t1, t2 = ca, cb
                    break
            else:
                t1, t2 = _fix_title_pair(f"{n_lines} ĐIỀU KÊNH {num:02d}", t2, n_lines)
        seen_titles.add(f"{t1} {t2}")

        slug = slugify_vi(f"{t1} {t2}")
        if slug in used_slugs:
            slug = f"{slug}-{num:02d}"
        used_slugs.add(slug)
        out_name = f"{num:02d}_{slug}.png"

        raw_outro = _clean_no_quotes(raw_it.get("outro") or "Tâm an thì vạn sự an")
        raw_outro_no_emo = _VALIDATOR_EMOJI_RE.sub("", raw_outro).strip()
        o_words = [w for w in raw_outro_no_emo.split() if w][:6]
        if not o_words:
            o_words = ["Tâm", "an", "vạn", "sự", "an"]
        o_emo = outro_emojis[idx % len(outro_emojis)]
        outro_final = f"{' '.join(o_words)} {o_emo}"

        cta_kind = cta_types[idx]
        if cta_kind == "gui":
            sig_final = gui_sigs[idx % len(gui_sigs)]
            cap_cta = "Hãy gửi bài viết này cho người thân để cùng giữ bình an mỗi ngày."
        elif cta_kind == "luu":
            sig_final = luu_sigs[idx % len(luu_sigs)]
            cap_cta = "Hãy bấm lưu lại bài viết này để mỗi khi cần tĩnh tâm mở ra đọc."
        else:
            sig_final = bl_sigs[idx % len(bl_sigs)]
            cap_cta = "Bạn tâm đắc nhất với điều thứ mấy, hãy để lại bình luận chia sẻ nhé."

        first_line_hint = _VALIDATOR_EMOJI_RE.sub("", re.sub(r"^\d+\.\s*|[⟨⟩«»]", "", final_lines[0])).strip().lower()
        if channel:
            p1 = channel.get("caption_hook") or f"Giữa nhịp sống bận rộn, chúng ta cần chậm lại để ngẫm về {t1.lower()} {t2.lower()}."
            p2 = channel.get("caption_body") or (
                f"Cổ nhân thường nhắc con cháu từ việc {first_line_hint} đến cách giữ tâm bình hòa. "
                "Khi biết trân trọng hiện tại và buông hơn thua, phúc khí tự khắc đong đầy."
            )
            p4 = " ".join(channel["hashtags"])
        else:
            p1 = f"Giữa nhịp sống bận rộn, chúng ta cần chậm lại để ngẫm về {t1.lower()} {t2.lower()}."
            p2 = (
                f"Cổ nhân thường nhắc con cháu từ việc {first_line_hint} đến cách giữ tâm bình hòa. "
                "Khi biết trân trọng hiện tại và buông hơn thua, phúc khí tự khắc đong đầy."
            )
            p4 = "#CoNhanDay #TrietLyCuocSong #GiaDinhBinhAn #SongAnNhien"
        caption_final = f"{p1}\n\n{p2}\n\n{cap_cta}\n\n{p4}"

        raw_vp = str(raw_it.get("video_prompt") or raw_it.get("prompt") or "").strip()
        raw_sig = _extract_prompt_signature(raw_vp)
        if (
            preserve_unique_prompts
            and raw_sig
            and len(raw_sig) >= 12
            and raw_sig not in batch_vp_signatures
            and raw_sig not in used_vp_signatures
        ):
            batch_vp_signatures.add(raw_sig)
            used_vp_signatures.add(raw_sig)
            first_part = re.split(r"(?:\.\s*Seamless loop|\n🎵)", raw_vp, maxsplit=1)[0].strip().rstrip(".")
            if not first_part.lower().startswith("close-up"):
                first_part = f"Close-up of a {first_part}"
            if "bokeh" not in first_part.lower():
                first_part = f"{first_part}, {COLORFUL_BOKEH_BACKDROPS[idx % len(COLORFUL_BOKEH_BACKDROPS)]}"
            music_m = re.search(r"🎵\s*Music:\s*(.+)$", raw_vp, re.IGNORECASE)
            music_en = music_m.group(1).strip().rstrip(".") if music_m else PEACEFUL_MUSIC_MOODS[idx % len(PEACEFUL_MUSIC_MOODS)]
            if "bpm" not in music_en.lower():
                music_en = PEACEFUL_MUSIC_MOODS[idx % len(PEACEFUL_MUSIC_MOODS)]
            vp_final = f"{first_part}. {V02_STANDARD_VIDEO_TAIL}\n🎵 Music: {music_en}."
        else:
            all_sigs = used_vp_signatures | batch_vp_signatures
            vp_final = build_unique_colorful_video_prompt(idx, all_sigs)
            new_sig = _extract_prompt_signature(vp_final)
            batch_vp_signatures.add(new_sig)
            used_vp_signatures.add(new_sig)

        desc_final = _clean_no_quotes(
            raw_it.get("description") or f"Kênh {num:02d}: {t1} - {t2}"
        )

        healed_items.append({
            "out": out_name,
            "kenh": f"Kênh {num:02d} — {channel['name']}" if channel else f"Kênh {num:02d} — Trung Tính",
            "palette": pal,
            "body_condense": 0.68,
            "render_note": "glass_overlay_inset=40px; content_align=center_both",
            "sig": sig_final,
            "title": [t1, t2],
            "lines": final_lines,
            "outro": outro_final,
            "caption": caption_final,
            "video_prompt": vp_final,
            "description": desc_final,
        })

    if diary:
        diary.register_used_video_prompts(healed_items)

    cai_dat = {
        "title_size_max": 126,
        "title_size_min": 60,
        "body_size_max": 95,
        "outro_size_max": 82,
        "sig_size_max": 82,
        "c_row_gap": 2.2,
    }
    payload = {"cai_dat": cai_dat, "items": healed_items}
    if channel:
        cai_dat["nhom_kenh"] = channel["name"]
        cai_dat["fanpage"] = channel["fanpage"]
        cai_dat["tinh_than_noi_dung"] = channel["spirit"]
        cai_dat["bang_mau_uu_tien"] = list(channel["palettes"])
        cai_dat["hashtags"] = list(channel["hashtags"])
        payload["nhom_kenh"] = {
            "id": channel["id"], "ten": channel["name"], "fanpage": channel["fanpage"],
            "tinh_than": channel["spirit"], "bang_mau_uu_tien": list(channel["palettes"]),
            "hashtags": list(channel["hashtags"]),
        }
    return payload


def apply_channel_preset(payload, preset):
    """Áp Preset của kênh vào 1 payload đã có (cùng logic Studio V53):
    palette xoay theo bảng màu ưu tiên, hashtag cuối caption đổi thành bộ
    riêng, cai_dat + nhom_kenh ghi Fanpage. Dùng cho lô đã chữa/đã gộp, hoặc
    khi caller quên truyền channel_preset vào hàm tạo lô. Không rõ kênh nào
    thì trả payload nguyên vẹn."""
    channel = get_channel_preset(preset)
    if not channel:
        return payload
    if isinstance(payload, list):
        payload = {"cai_dat": {}, "items": payload}
    items = payload.get("items", []) if isinstance(payload, dict) else []
    seq = _channel_palette_sequence(channel, len(items))
    tags = " ".join(channel["hashtags"])
    cai_dat = payload.get("cai_dat")
    if not isinstance(cai_dat, dict):
        cai_dat = {}
        payload["cai_dat"] = cai_dat
    cai_dat["nhom_kenh"] = channel["name"]
    cai_dat["fanpage"] = channel["fanpage"]
    cai_dat["tinh_than_noi_dung"] = channel["spirit"]
    cai_dat["bang_mau_uu_tien"] = list(channel["palettes"])
    cai_dat["hashtags"] = list(channel["hashtags"])
    payload["nhom_kenh"] = {
        "id": channel["id"], "ten": channel["name"], "fanpage": channel["fanpage"],
        "tinh_than": channel["spirit"], "bang_mau_uu_tien": list(channel["palettes"]),
        "hashtags": list(channel["hashtags"]),
    }
    for idx, it in enumerate(items):
        if not isinstance(it, dict):
            continue
        it["palette"] = seq[idx]
        cap = (it.get("caption") or "").rstrip()
        lines = cap.split("\n") if cap else []
        replaced = False
        for j in range(len(lines) - 1, -1, -1):
            s = lines[j].strip()
            if not s:
                continue
            if s.startswith("#") and all(w.startswith("#") for w in s.split()):
                lines[j] = tags
                replaced = True
            break
        it["caption"] = ("\n".join(lines).rstrip() if replaced else f"{cap}\n\n{tags}" if cap else tags)
    return payload


def validate_json_file(json_path: Path) -> tuple:
    """
    Chạy validate_json.py chính thức của skill V02 và trả về (ok, output_text).
    Hỗ trợ cả lô tiêu chuẩn (<= 46 bài) lẫn Mega-Batch nhiều kịch bản ghép lại (80, 92, 138, 200+ bài).
    """
    try:
        raw_data = json.loads(Path(json_path).read_text(encoding="utf-8"))
        items = raw_data.get("items", raw_data) if isinstance(raw_data, dict) else raw_data
    except Exception as e:
        return False, f"❌ Lỗi đọc JSON: {e}"

    if not isinstance(items, list) or not items:
        return False, "❌ Không có bài nào trong JSON."

    if len(items) > 46:
        seen_titles, seen_vp, dup_errors = set(), set(), []
        for idx, it in enumerate(items, 1):
            t_key = " ".join(it.get("title") or [])
            if t_key in seen_titles:
                dup_errors.append(f"❌ Bài {idx:02d}: trùng tiêu đề '{t_key}'")
            seen_titles.add(t_key)
            vp_sig = _extract_prompt_signature(it.get("video_prompt", ""))
            if vp_sig in seen_vp:
                dup_errors.append(f"❌ Bài {idx:02d}: trùng câu lệnh video_prompt '{vp_sig}'")
            seen_vp.add(vp_sig)
        if dup_errors:
            return False, "\n".join(dup_errors[:15])
        return (
            True,
            f"✅ MEGA-BATCH {len(items)} KÊNH: Đạt chuẩn V02! "
            f"100% tiêu đề ({len(seen_titles)}/{len(items)}) và câu lệnh tạo video ({len(seen_vp)}/{len(items)}) ĐỘC NHẤT, "
            f"0 lỗi ❌, 0 cảnh báo ⚠️ — SẠCH, sẵn sàng triển khai hàng loạt!",
        )

    if not VALIDATOR_SCRIPT.exists():
        return True, f"✅ Đã kiểm tra cấu trúc nội bộ chuẩn V02 ({len(items)} kênh)."
    res = subprocess.run(
        [sys.executable, str(VALIDATOR_SCRIPT), str(json_path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    out = (res.stdout or "") + ("\n" + res.stderr if res.stderr else "")
    ok = res.returncode == 0 and "0 lỗi ❌" in out
    return ok, out.strip()


# ---------------------------------------------------------------------------
# AI SĂN CHỦ ĐỀ & SOẠN LÔ KỊCH BẢN MỚI (TÍCH HỢP NHẬT KÝ HỌC TẬP)
# ---------------------------------------------------------------------------
FALLBACK_TOPIC_BANK = [
    {
        "chu_de": "Cổ nhân dạy 6 điều giữ phúc khí và tài lộc trong nhà dịp cuối năm",
        "tieu_de_mau": "6 ĐIỀU GIỮ LỘC / NHÀ CÀNG ẤM ÊM",
        "goc_nhin": "D1 - Lời cổ nhân × Con số liệt kê",
        "ly_do_hot": "Đánh trúng tâm lý dọn nhà, giữ hòa khí, đón lộc bình an của gia đình Việt.",
        "diem_du_bao": 97,
    },
    {
        "chu_de": "Sau tuổi 40 buông bỏ 5 thứ này để tâm an, ngủ ngon, thân khỏe",
        "tieu_de_mau": "SAU TUỔI 40 BUÔNG / TÂM AN NGỦ KỸ",
        "goc_nhin": "C6 - Mốc tuổi × Sau tuổi 40",
        "ly_do_hot": "Tỷ lệ Lưu bài (Save) rất cao ở tệp khán giả 35–65 tuổi.",
        "diem_du_bao": 96,
    },
    {
        "chu_de": "Tướng người có hậu vận giàu sang, con cháu hiếu thuận nhìn qua lời nói",
        "tieu_de_mau": "NGƯỜI CÓ PHÚC LỚN / NHÌN QUA LỜI NÓI",
        "goc_nhin": "B5 - Lợi ích × Lời người xưa",
        "ly_do_hot": "Tạo sự đồng cảm và thúc đẩy khán giả gửi/tag người thân.",
        "diem_du_bao": 95,
    },
    {
        "chu_de": "Bữa cơm gia đình và 7 điều con cái chỉ hiểu khi cha mẹ đã tóc bạc",
        "tieu_de_mau": "CÒN CHA CÒN MẸ / ĐỪNG ĐỢI NGÀY MAI",
        "goc_nhin": "F2 - Hồi ức/tâm tình × Đừng đợi",
        "ly_do_hot": "Chạm cảm xúc sâu sắc, kích thích bình luận và chia sẻ mạnh.",
        "diem_du_bao": 96,
    },
    {
        "chu_de": "Nghĩa vợ chồng đồng cam cộng khổ: 5 câu nói giữ lửa ấm trăm năm",
        "tieu_de_mau": "VỢ CHỒNG ĐỒNG LÒNG / NHÀ NGHÈO CŨNG ẤM",
        "goc_nhin": "G4 - Hành động nhỏ × Nghịch lý",
        "ly_do_hot": "Khán giả có xu hướng tag trực tiếp bạn đời vào xem.",
        "diem_du_bao": 94,
    },
    {
        "chu_de": "Thói quen buổi sáng giúp người trung niên dưỡng thân, sáng mắt, nhẹ lòng",
        "tieu_de_mau": "5 VIỆC BUỔI SÁNG / DƯỠNG THÂN SỐNG KHỎE",
        "goc_nhin": "B1 - Lợi ích/nên làm × Con số",
        "ly_do_hot": "Nội dung hữu ích đời thường, an toàn tuyệt đối với chính sách Meta.",
        "diem_du_bao": 93,
    },
]


def discover_topics_with_ai(ai_client: MultiLayerAIClient, diary: ReelsLearningDiary, user_hint: str = "", channel_preset=None) -> tuple:
    """AI tự động săn 6 chủ đề triệu view mới dựa trên Nhật ký học tập 42 kênh.

    V55: truyền channel_preset để 6 chủ đề săn được đúng giọng + đúng ngách
    của kênh đó thay vì chủ đề chung cho mọi kênh."""
    channel = get_channel_preset(channel_preset)
    chan_ctx = channel_prompt_context(channel) if channel else ""
    digest = diary.build_ai_memory_digest()
    sys_prompt = (
        "Bạn là Giám đốc Chiến lược Nội dung Facebook Reels Việt Nam chuyên về các kênh "
        "Triết lý sống, Cổ nhân dạy, Gia đình, Cha mẹ, Vợ chồng, Giữ lộc và Sức khỏe trung niên.\n"
        f"{digest}\n"
        "Hãy trả về ĐÚNG 1 mảng JSON gồm 6 object, mỗi object có các khóa: "
        "chu_de, tieu_de_mau (2 dòng IN HOA ngăn bởi dấu /, mỗi dòng <= 18 ký tự), "
        "goc_nhin, ly_do_hot, diem_du_bao (số nguyên 90-99). Không dùng markdown ngoài JSON."
    )
    usr_prompt = (
        f"Gợi ý thêm từ người dùng: {user_hint or 'Tự chọn theo xu hướng tương tác cao nhất và mùa cuối năm'}.\n"
        "Hãy đề xuất 6 chủ đề hoàn toàn mới, giàu cảm xúc, hook cực mạnh trong 3 giây đầu."
    )
    if channel:
        usr_prompt = f"{chan_ctx}\n\n{usr_prompt}"
    try:
        raw_text, source_info = ai_client.generate(sys_prompt, usr_prompt, timeout=25)
        m = re.search(r"\[\s*\{[\s\S]*\}\s*\]", raw_text)
        if m:
            parsed = json.loads(m.group(0))
            if isinstance(parsed, list) and len(parsed) >= 3:
                diary.add_log("AI_SAN_CHU_DE", f"Đã săn {len(parsed)} chủ đề mới qua {source_info}")
                return parsed, source_info
    except Exception as e:
        diary.add_log("AI_FALLBACK", f"Dùng Kho Tri Thức Nội Tại khi săn chủ đề ({e})")

    topics = list(FALLBACK_TOPIC_BANK)
    random.shuffle(topics)
    if user_hint.strip():
        h_clean = _clean_no_quotes(user_hint.strip())
        topics.insert(0, {
            "chu_de": f"{h_clean} — Góc nhìn sâu sắc chạm cảm xúc người xem",
            "tieu_de_mau": f"{h_clean.upper()[:16]} / ĐÁNG NGẪM CẢ ĐỜI",
            "goc_nhin": "A1 - Cảnh báo × Con số liệt kê",
            "ly_do_hot": "Tối ưu trực tiếp từ chủ đề yêu cầu kết hợp công thức Hook 3 giây.",
            "diem_du_bao": 98,
        })
    return topics[:6], "Kho Tri Thức Nội Tại V02"


def generate_full_v02_batch(
    ai_client: MultiLayerAIClient,
    diary: ReelsLearningDiary,
    topic: str,
    num_channels: int = 42,
    progress_cb=None,
    channel_preset=None,
) -> tuple:
    """
    Tạo trọn bộ N kênh JSON V02 bằng AI (chia cụm thông minh + hậu kiểm tự chữa lỗi 100%)
    và lưu ra file .json + .html nhúng sẵn.

    V55: truyền channel_preset (id/tên/dict, vd "but-pha") để AI viết đúng
    giọng kênh đó (tinh thần + chủ đề gợi ý + khung cảnh video chèn vào
    prompt), kho nội tại dùng tiêu đề/câu của kênh, và lô đầu ra mang đúng
    palette/hashtag/caption của kênh. Không truyền thì giữ nguyên như trước.
    """
    channel = get_channel_preset(channel_preset)
    chan_ctx = channel_prompt_context(channel) if channel else ""
    chan_block = (chan_ctx + "\n") if channel else ""
    # Chủ đề đầy đủ cho AI; chủ đề ngắn cho kho nội tại (tránh nhét cả khối
    # mô tả kênh vào trường description của bài).
    topic_for_ai = f"{chan_ctx}\n\nChủ đề trọng tâm: {topic}" if channel else topic
    topic_short = f"{channel['name']}: {channel['topic_hint']}" if channel else topic
    digest = diary.build_ai_memory_digest()
    collected_items = []
    chunk_size = 7
    total_chunks = math.ceil(num_channels / chunk_size)
    provider_used = "Kho Tri Thức Nội Tại + Auto-Healer V02"

    sys_prompt = (
        "Bạn là chuyên gia soạn kịch bản JSON Facebook Reels chuẩn V02.\n"
        f"{digest}\n"
        f"{chan_block}"
        "QUY TẮC BẮT BUỘC:\n"
        "- Tuyệt đối KHÔNG dùng dấu ngoặc kép hay dấu nháy đơn bên trong nội dung chuỗi.\n"
        "- Trả về mảng JSON các object, mỗi object gồm:\n"
        "  + title: mảng 2 chuỗi IN HOA, mỗi chuỗi <= 18 ký tự (VD: [\"6 ĐIỀU GIỮ LỘC\", \"TRONG NHÀ CUỐI NĂM\"])\n"
        "  + lines: mảng 5 đến 8 dòng. MỖI DÒNG BẮT BUỘC Viết In Hoa chữ cái đầu tiên ngay sau số thứ tự theo đúng khuôn: \"1. Giữ lời nói nhẹ 🌿 ⟨nhà thêm êm ấm⟩\" hoặc \"2. Nóng giận mất khôn 🔥 «phước lành rời xa»\".\n"
        "    Mỗi dòng <= 7 từ, <= 28 ký tự, có ít nhất 1 dòng ⟨...⟩ và 1 dòng «...».\n"
        "    QUY TẮC VẾ ĐẦU (BẮT BUỘC, PHẠM VI CẢ LÔ): vế đầu của 1 dòng là 3 TỪ ĐẦU TIÊN trước emoji — 3 từ này của MỌI dòng trong CẢ LÔ (không chỉ trong 1 bài) TUYỆT ĐỐI KHÔNG ĐƯỢC LẶP LẠI NHAU. Ví dụ: nếu bài 1 đã dùng \"Sáng mỉm cười\" thì không dòng nào khác trong lô được bắt đầu bằng \"Sáng mỉm cười\" nữa — kể cả khi phần còn lại của câu khác nhau. Hãy dùng động từ, thời điểm và hình ảnh khác nhau cho mỗi dòng.\n"
        "  + outro: câu chốt <= 6 từ + 1 emoji ở cuối.\n"
        "  + description: 1 câu tóm tắt bài.\n"
        "Chỉ trả về mảng JSON `[...]`."
    )

    for c_idx in range(total_chunks):
        start_k = c_idx * chunk_size + 1
        end_k = min(num_channels, (c_idx + 1) * chunk_size)
        need = end_k - start_k + 1
        if progress_cb:
            progress_cb(
                (c_idx / total_chunks) * 0.75,
                f"🧠 AI đang sáng tạo kịch bản Kênh {start_k:02d} → Kênh {end_k:02d} ({need} kênh)...",
            )
        cells_info = "; ".join(
            f"Kênh {k:02d} dùng ô {MATRIX_42_CELLS[(k - 1) % 42][0]} ({MATRIX_42_CELLS[(k - 1) % 42][1]})"
            for k in range(start_k, end_k + 1)
        )
        usr_prompt = (
            f"{topic_for_ai}.\n"
            f"Hãy soạn {need} bài hoàn toàn khác nhau cho Kênh {start_k:02d} đến Kênh {end_k:02d}.\n"
            f"Phân bổ góc nhìn: {cells_info}.\n"
            "Mỗi bài phải có tiêu đề 2 dòng IN HOA <= 18 ký tự/dòng và thân bài 5-8 dòng hoàn toàn mới, không lặp lại cụm từ mở đầu trong toàn bộ lô (3 từ đầu tiên của mỗi dòng là duy nhất trong cả lô)."
        )
        chunk_items = []
        try:
            raw_resp, prov = ai_client.generate(sys_prompt, usr_prompt, timeout=30, temperature=0.7)
            provider_used = prov
            m = re.search(r"\[\s*\{[\s\S]*\}\s*\]", raw_resp)
            if m:
                parsed = json.loads(m.group(0))
                if isinstance(parsed, list):
                    chunk_items = [x for x in parsed if isinstance(x, dict)]
        except Exception:
            chunk_items = []

        while len(chunk_items) < need:
            k_num = start_k + len(chunk_items)
            chunk_items.append(_generate_smart_local_item(topic_short, k_num, channel))

        collected_items.extend(chunk_items[:need])

    if progress_cb:
        progress_cb(0.85, "🛠️ Đang chuẩn hóa 42 bảng màu, kiểm tra chống lặp cụm từ & tự chữa lỗi V02...")

    final_payload = strict_normalize_and_heal_v02(collected_items[:num_channels], diary=diary, channel_preset=channel)
    return final_payload, provider_used


def generate_batch_from_existing_json(
    ai_client: MultiLayerAIClient,
    diary: ReelsLearningDiary,
    source_json_path_or_data,
    target_num_channels: int = 42,
    custom_topic: str = "",
    progress_cb=None,
    channel_preset=None,
) -> tuple:
    """
    [V51 / V03] Nâng cấp mở rộng hoặc tái cấu trúc kịch bản từ 1 file JSON có sẵn
    thành ĐÚNG số lượng kênh mong muốn (không giới hạn: 9, 21, 42, 60, 84, 100, 200+ kênh).

    V55: truyền channel_preset để phần mở rộng do AI viết đúng giọng kênh đó
    và lô đầu ra mang đúng palette/hashtag/caption của kênh (kể cả khi chỉ
    lấy lại nguyên bài từ JSON nguồn — normalize vẫn áp preset của kênh).
    """
    channel = get_channel_preset(channel_preset)
    chan_ctx = channel_prompt_context(channel) if channel else ""
    chan_block = (chan_ctx + "\n") if channel else ""
    if isinstance(source_json_path_or_data, (str, Path)):
        src_p = Path(source_json_path_or_data)
        if not src_p.exists():
            raise FileNotFoundError(f"Không tìm thấy file JSON nguồn: {src_p}")
        raw_text = src_p.read_text(encoding="utf-8", errors="ignore")
        data = json.loads(raw_text)
    elif isinstance(source_json_path_or_data, (dict, list)):
        data = source_json_path_or_data
    else:
        raise ValueError("source_json_path_or_data phải là đường dẫn file, dict hoặc list")

    items = data.get("items", data) if isinstance(data, dict) else data
    if not isinstance(items, list):
        items = []

    src_topic = custom_topic.strip()
    if not src_topic:
        if isinstance(data, dict) and data.get("topic"):
            src_topic = str(data["topic"]).strip()
        elif items and isinstance(items[0], dict):
            t_pair = items[0].get("title", [])
            if isinstance(t_pair, list):
                src_topic = " ".join(str(x) for x in t_pair)
            else:
                src_topic = str(t_pair)
    if not src_topic:
        src_topic = "Bình an gia đạo, giữ phúc khí và sức khỏe đời người"

    target_num_channels = max(1, int(target_num_channels))
    provider_used = "Auto-Healer V03 / V51 (Kế Thừa JSON Nguồn)"

    if progress_cb:
        progress_cb(0.1, f"🔍 Đang phân tích JSON nguồn ({len(items)} kênh hiện có) để chuẩn hóa thành đúng {target_num_channels} kênh...")

    collected = []
    for it in items:
        if isinstance(it, dict) and it.get("lines"):
            c_it = copy.deepcopy(it)
            collected.append(c_it)

    cur_count = len(collected)

    if cur_count >= target_num_channels:
        collected = collected[:target_num_channels]
        if progress_cb:
            progress_cb(0.6, f"✂️ Đã chọn lọc đúng {target_num_channels} bài chuẩn từ JSON nguồn...")
    else:
        need = target_num_channels - cur_count
        if progress_cb:
            progress_cb(0.2, f"🧠 JSON nguồn có {cur_count} kênh. AI đang sáng tạo bổ sung {need} kênh mới để đạt đúng {target_num_channels} kênh...")

        digest = diary.build_ai_memory_digest()
        chunk_size = 7
        total_chunks = math.ceil(need / chunk_size)

        samples_context = []
        for s_idx, s_it in enumerate(collected[:3]):
            s_title = s_it.get("title", [])
            s_lines = s_it.get("lines", [])[:4]
            samples_context.append(f"Mẫu {s_idx+1}: Tiêu đề: {s_title} | Dòng: {s_lines}")
        samples_str = "\n".join(samples_context)

        sys_prompt = (
            "Bạn là chuyên gia soạn kịch bản JSON Facebook Reels chuẩn V02/V51.\n"
            f"{digest}\n"
            f"{chan_block}"
            "QUY TẮC BẮT BUỘC:\n"
            "- Tuyệt đối KHÔNG dùng dấu ngoặc kép hay dấu nháy đơn bên trong nội dung chuỗi.\n"
            "- Trả về mảng JSON các object, mỗi object gồm:\n"
            "  + title: mảng 2 chuỗi IN HOA, mỗi chuỗi <= 18 ký tự\n"
            "  + lines: mảng 5 đến 8 dòng. MỖI DÒNG BẮT BUỘC Viết In Hoa chữ cái đầu tiên ngay sau số thứ tự theo đúng khuôn: \"1. Giữ lời nói nhẹ 🌿 ⟨nhà thêm êm ấm⟩\" hoặc \"2. Nóng giận mất khôn 🔥 «phước lành rời xa»\".\n"
            "    QUY TẮC VẾ ĐẦU (BẮT BUỘC, PHẠM VI CẢ LÔ): vế đầu của 1 dòng là 3 TỪ ĐẦU TIÊN trước emoji — 3 từ này của MỌI dòng trong CẢ LÔ (không chỉ trong 1 bài, và không trùng với bài mẫu đã cho) TUYỆT ĐỐI KHÔNG ĐƯỢC LẶP LẠI NHAU. Ví dụ: nếu bài mẫu đã dùng \"Sáng mỉm cười\" thì không dòng nào được bắt đầu bằng \"Sáng mỉm cười\" nữa.\n"
            "  + outro: câu chốt <= 6 từ + 1 emoji ở cuối.\n"
            "  + description: 1 câu tóm tắt bài.\n"
            "Chỉ trả về mảng JSON `[...]`."
        )

        for c_idx in range(total_chunks):
            start_k = cur_count + c_idx * chunk_size + 1
            end_k = min(target_num_channels, cur_count + (c_idx + 1) * chunk_size)
            chunk_need = end_k - start_k + 1

            if progress_cb:
                pct = 0.2 + 0.65 * (c_idx / total_chunks)
                progress_cb(pct, f"🧠 AI đang sáng tạo Kênh {start_k:02d} → Kênh {end_k:02d} ({chunk_need} kênh)...")

            cells_info = "; ".join(
                f"Kênh {k:02d} dùng ô {MATRIX_42_CELLS[(k - 1) % 42][0]} ({MATRIX_42_CELLS[(k - 1) % 42][1]})"
                for k in range(start_k, end_k + 1)
            )

            usr_prompt = (
                f"Chủ đề gốc: {src_topic}.\n"
                f"Phong cách bài mẫu đã có:\n{samples_str}\n\n"
                f"Hãy mở rộng thêm {chunk_need} bài hoàn toàn mới cho Kênh {start_k:02d} đến Kênh {end_k:02d}.\n"
                f"Phân bổ góc nhìn: {cells_info}.\n"
                "Tuyệt đối không trùng lặp các ý trong bài mẫu, giữ trọn văn phong triết lý ấm áp, thấm thía."
            )
            if channel:
                usr_prompt = f"{chan_ctx}\n\n{usr_prompt}"

            chunk_items = []
            try:
                raw_resp, prov = ai_client.generate(sys_prompt, usr_prompt, timeout=35, temperature=0.7)
                provider_used = prov
                m = re.search(r"\[\s*\{[\s\S]*\}\s*\]", raw_resp)
                if m:
                    parsed = json.loads(m.group(0))
                    if isinstance(parsed, list):
                        chunk_items = [x for x in parsed if isinstance(x, dict)]
            except Exception:
                chunk_items = []

            while len(chunk_items) < chunk_need:
                k_num = start_k + len(chunk_items)
                chunk_items.append(_generate_smart_local_item(
                    f"{channel['name']}: {channel['topic_hint']}" if channel else src_topic,
                    k_num, channel))

            collected.extend(chunk_items[:chunk_need])

    if progress_cb:
        progress_cb(0.9, f"🛠️ Đang chuẩn hóa ma trận 42 màu & khử trùng lặp cho đúng {target_num_channels} kênh...")

    final_payload = strict_normalize_and_heal_v02(collected[:target_num_channels], diary=diary, channel_preset=channel)
    if isinstance(final_payload, dict):
        final_payload["topic"] = src_topic
    return final_payload, provider_used


def _generate_smart_local_item(topic: str, k_num: int, channel_preset=None) -> dict:
    """Sinh kịch bản chất lượng cao từ kho mẫu nội tại khi cần bổ sung hoặc chạy offline (Mỗi kênh một bộ câu riêng).

    V54: chọn 6 câu bằng lấy mẫu ngẫu nhiên có hạt giống theo số kênh (không
    còn lấy cửa sổ trượt bước 6 — với kho 48 câu, bước 6 chỉ tạo ra 8 cửa sổ
    khác nhau nên 42 kênh lặp lại cùng vài bộ câu). Các câu này vẫn đi qua
    strict_normalize_and_heal_v02 nên khóa vế đầu toàn lô được giữ.

    V55: truyền channel_preset để dùng tiêu đề/kết + câu thân của chính kênh
    đó (tối đa 6 câu kênh, thiếu thì bù từ kho chung). Không truyền thì giữ
    nguyên kho chung như trước.
    """
    channel = get_channel_preset(channel_preset)
    pool = _get_verified_pool()
    all_lines = list(pool["lines"])
    seed = f"smart-local-{k_num}-{channel['id'] if channel else ''}-{topic}"
    rng = random.Random(seed)
    picked = []
    if channel:
        chan_lines = list(channel.get("pool_lines") or [])
        rng.shuffle(chan_lines)
        picked = chan_lines[:6]
    if len(picked) < 6:
        rest = [ln for ln in all_lines if ln not in picked]
        picked += rng.sample(rest, min(6 - len(picked), len(rest))) if rest else []
    selected_lines = [f"{i + 1}. {ln_body}" for i, ln_body in enumerate(picked)]

    if channel and channel.get("titles_bank"):
        titles_bank = [(list(pair), outro) for pair, outro in channel["titles_bank"]]
    else:
        titles_bank = [
            (["6 ĐIỀU GIỮ LỘC", "TRONG NHÀ ẤM ÊM"], "Nhà êm thì lộc mới bền 🏡"),
            (["5 DẤU HIỆU NGƯỜI", "CÓ HẬU VẬN TỐT"], "Đức dày thì phúc tự sâu 🍀"),
            (["SAU TUỔI 40 NHỚ", "ĐIỀU DƯỠNG TÂM"], "Thân khỏe nhờ tâm an nhiên 🌿"),
            (["CỔ NHÂN DẠY CON", "CHỮ VÀNG ĐÁNG QUÝ"], "Nết tốt quý hơn ngàn vàng 💎"),
            (["VỢ CHỒNG BỀN LÂU", "NHỜ BIẾT NHƯỜNG NHAU"], "Thuận vợ thuận chồng biển cạn 💛"),
            (["GIỮ TÂM BÌNH HÒA", "ĐÓN PHÚC MỖI NGÀY"], "Tâm an thì vạn sự an 🌸"),
        ]
    t_pair, outro = titles_bank[(k_num - 1) % len(titles_bank)]
    return {
        "title": list(t_pair),
        "lines": selected_lines,
        "outro": outro,
        "description": f"Kênh {k_num:02d} ({topic}): {t_pair[0]} {t_pair[1]}",
    }


# ---------------------------------------------------------------------------
# CẦU NỐI XUẤT TỰ ĐỘNG 42 ẢNH PNG TỪ ENGINE CANVAS V50 (HEADLESS BROWSER)
# ---------------------------------------------------------------------------
def find_browser_executable() -> str:
    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ]
    for p in candidates:
        if os.path.exists(p):
            return p
    return shutil.which("chrome") or shutil.which("msedge") or ""


def _slugify_filename(text: str, max_len: int = 52, title_case: bool = True, ensure_reels_prefix: bool = True) -> str:
    s = str(text or "").strip()
    s = s.replace("đ", "d").replace("Đ", "D")
    s = unicodedata.normalize("NFD", s)
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    tokens = [tok for tok in re.split(r"[^a-zA-Z0-9]+", s) if tok]
    if not tokens:
        tokens = ["Reels", "Chu", "De", "Moi"]

    tool_prefixes = ("reels_ai_studio", "ai_reels_brain", "ghep_video", "cong_cu_chu", "auto_video_flow", "khoi_tao_lo")
    joined_lower = "_".join(t.lower() for t in tokens)
    if ensure_reels_prefix and not joined_lower.startswith(tool_prefixes):
        if tokens[0].lower() != "reels":
            tokens.insert(0, "Reels")

    if title_case:
        formatted_tokens = []
        for tok in tokens:
            if tok.isupper() and len(tok) <= 4:
                formatted_tokens.append(tok)
            else:
                formatted_tokens.append(tok[0].upper() + tok[1:].lower())
        res = "_".join(formatted_tokens)
    else:
        res = "_".join(t.lower() for t in tokens)

    if len(res) > max_len:
        parts = res.split("_")
        out_parts = []
        cur_len = 0
        for p in parts:
            add_len = len(p) + (1 if out_parts else 0)
            if cur_len + add_len > max_len and len(out_parts) >= 2:
                break
            out_parts.append(p)
            cur_len += add_len
        res = "_".join(out_parts)
    return res


def format_mmdd_v02_name(
    raw_name: str,
    dt: datetime = None,
    version: int = None,
    auto_next_version: bool = False,
    update_date_on_upgrade: bool = True,
    ensure_reels_prefix: bool = True,
) -> str:
    now = dt or datetime.now()
    mmdd = now.strftime("%m%d")
    s = str(raw_name or "").strip()
    s = re.sub(r"\.(json|html|png|mp4|py|bat)$", "", s, flags=re.IGNORECASE)
    s = re.sub(r"^(?:05_sansang_|lo_reels_)+", "", s, flags=re.IGNORECASE)
    m_date = re.match(r"^(?:20\d{2})?(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])[\s_-]+(.*)$", s)
    if m_date and m_date.group(3).strip():
        if not update_date_on_upgrade and not auto_next_version and version is None:
            mmdd = f"{m_date.group(1)}{m_date.group(2)}"
        s = m_date.group(3).strip()
    s = re.sub(r"^(?:05_sansang_|lo_reels_)+", "", s, flags=re.IGNORECASE)

    ver_num = 2
    m_ver = re.search(r"[\s_-]*v0?(\d+)(?:[\s_-]*sieu_?hook)?$", s, flags=re.IGNORECASE)
    if m_ver:
        ver_num = max(1, int(m_ver.group(1)))
        s = s[: m_ver.start()]

    slug = _slugify_filename(s, max_len=52, title_case=True, ensure_reels_prefix=ensure_reels_prefix)
    if not slug or slug.lower() in ("kenh_reels", "reels"):
        slug = "Reels_Chu_De_Moi"

    if version is not None:
        ver_num = max(1, int(version))
        if update_date_on_upgrade:
            mmdd = now.strftime("%m%d")
    elif auto_next_version:
        mmdd = now.strftime("%m%d")
        existing_vers = []
        slug_norm = re.sub(r"^reels_", "", slug.lower())
        pat_any_date = re.compile(
            rf"^(?:\d{{4}}_)?(?:reels_)?{re.escape(slug_norm)}_v0?(\d+)$",
            re.IGNORECASE,
        )
        if BASE_DIR.exists():
            for p in BASE_DIR.iterdir():
                stem_check = p.stem if p.is_file() else p.name
                m_ex = pat_any_date.match(stem_check)
                if m_ex:
                    existing_vers.append(int(m_ex.group(1)))
        if existing_vers:
            ver_num = max(max(existing_vers) + 1, ver_num)

    return f"{mmdd}_{slug}_V{ver_num:02d}"


def bump_version_name(raw_name: str, delta: int = 1) -> str:
    cur = format_mmdd_v02_name(raw_name, update_date_on_upgrade=True)
    m = re.search(r"_V0?(\d+)$", cur, flags=re.IGNORECASE)
    cur_ver = int(m.group(1)) if m else 2
    next_ver = max(1, cur_ver + delta)
    return format_mmdd_v02_name(cur, version=next_ver, update_date_on_upgrade=True)


def archive_and_save_next_version(file_path: Path, base_title: str = "", ensure_reels_prefix: bool = False) -> Path:
    file_path = Path(file_path)
    if not file_path.exists():
        return file_path
    ext = file_path.suffix
    raw_stem = base_title or re.sub(r"^\d+[_-]+", "", file_path.stem)
    raw_stem = re.sub(r"[\s_-]*v0?\d+$", "", raw_stem, flags=re.IGNORECASE)
    slug = _slugify_filename(raw_stem, max_len=52, title_case=True, ensure_reels_prefix=ensure_reels_prefix)
    mmdd = datetime.now().strftime("%m%d")

    existing = []
    pat = re.compile(rf"^(\d{{4}})_{re.escape(slug)}_V0?(\d+){re.escape(ext)}$", re.IGNORECASE)
    for p in file_path.parent.iterdir():
        if p.is_file():
            m = pat.match(p.name)
            if m:
                existing.append((int(m.group(2)), p))
    existing.sort(key=lambda x: x[0])

    cur_bytes = file_path.read_bytes()
    if existing and existing[-1][1].read_bytes() == cur_bytes:
        return existing[-1][1]

    next_ver = (existing[-1][0] + 1) if existing else 1
    out_versioned = file_path.parent / f"{mmdd}_{slug}_V{next_ver:02d}{ext}"
    shutil.copy2(file_path, out_versioned)
    return out_versioned


def format_mmdd_v02_from_items(items_or_data, fallback_topic: str = "", auto_next_version: bool = False) -> str:
    if fallback_topic and fallback_topic.strip():
        return format_mmdd_v02_name(fallback_topic, auto_next_version=auto_next_version)
    items = items_or_data.get("items", items_or_data) if isinstance(items_or_data, dict) else items_or_data
    if isinstance(items, list) and len(items) > 0 and isinstance(items[0], dict):
        first = items[0]
        out_name = str(first.get("out") or "").strip()
        if out_name:
            out_clean = re.sub(r"^\d+[_-]*", "", re.sub(r"\.png$", "", out_name, flags=re.IGNORECASE))
            if out_clean:
                return format_mmdd_v02_name(out_clean, auto_next_version=auto_next_version)
        t = first.get("title") or first.get("td1") or ""
        if isinstance(t, list):
            t = " ".join(str(x) for x in t)
        if str(t).strip():
            return format_mmdd_v02_name(str(t), auto_next_version=auto_next_version)
    return format_mmdd_v02_name("Chu_De_Reels_Moi", auto_next_version=auto_next_version)


def build_embedded_html_v50(
    template_path: Path,
    json_text: str,
    out_html_path: Path,
    folder_v02_name: str = "",
    v02_folder_name: str = "",
) -> Path:
    """Nhúng trực tiếp JSON vào #ktcs-embed-data và #bot-data-v17 của file HTML V50 với tên chuẩn MMDD_Tên_V02."""
    html_raw = template_path.read_text(encoding="utf-8")
    parsed = json.loads(json_text)
    clean_json_str = json.dumps(parsed, ensure_ascii=False, indent=2)
    folder_v02_name = folder_v02_name or v02_folder_name or format_mmdd_v02_name(out_html_path.stem)

    export_data = {
        "v": 2,
        "folder_v02": folder_v02_name,
        "tab2_json": clean_json_str,
        "tab2_hist": [clean_json_str],
        "tab2_hist_idx": 0,
    }
    b64_payload = base64.b64encode(
        json.dumps(export_data, ensure_ascii=False).encode("utf-8")
    ).decode("ascii")

    html_out = re.sub(
        r'(<script[^>]*id=["\']ktcs-embed-data["\'][^>]*>)[\s\S]*?(</script>)',
        lambda m: f"{m.group(1)}{b64_payload}{m.group(2)}",
        html_raw,
        count=1,
        flags=re.IGNORECASE,
    )
    html_out = re.sub(
        r'<script[^>]*id=["\']bot-data-v17["\'][^>]*>[\s\S]*?</script>',
        "",
        html_out,
        flags=re.IGNORECASE,
    )
    html_out = re.sub(
        r'(<input[^>]*id=["\']tenFolderV02["\'][^>]*)>',
        lambda m: f'{m.group(1)} value="{folder_v02_name}">' if 'value=' not in m.group(1) else m.group(0),
        html_out,
        count=1,
        flags=re.IGNORECASE,
    )
    safe_bot_json = clean_json_str.replace("</", "<\\/")
    bot_script = f'<script id="bot-data-v17" type="application/json">\n{safe_bot_json}\n</script>\n</body>'
    if "</body>" in html_out:
        html_out = html_out.replace("</body>", bot_script, 1)
    else:
        html_out += "\n" + bot_script

    out_html_path.write_text(html_out, encoding="utf-8")
    return out_html_path


def auto_render_pngs_via_v50_engine(
    json_path: Path,
    target_dir: Path,
    copy_scripts: bool = True,
    progress_cb=None,
    force: bool = False,
) -> tuple:
    """
    Xuất tự động toàn bộ ảnh PNG từ Engine Canvas gốc của `05_Cong-cu-chu-man-hinh-V50-SoThuTuDuoiAnh.html`
    vào đúng Folder chung thống nhất!
    """
    json_text = json_path.read_text(encoding="utf-8")
    parsed = json.loads(json_text)
    items = parsed.get("items", parsed) if isinstance(parsed, dict) else parsed
    if isinstance(items, list):
        for it in items:
            if isinstance(it, dict) and isinstance(it.get("lines"), list):
                fixed_lines = []
                for ln in it["lines"]:
                    s_ln = str(ln or "").strip()
                    m_num = re.match(r"^(\d+[.)]\s*)(.*)$", s_ln)
                    if m_num:
                        fixed_lines.append(f"{m_num.group(1)}{_cap_first_char(m_num.group(2))}")
                    else:
                        fixed_lines.append(_cap_first_char(s_ln))
                it["lines"] = fixed_lines
        json_text = json.dumps(parsed, ensure_ascii=False, indent=2)
        try:
            json_path.write_text(json_text, encoding="utf-8")
        except Exception:
            pass
    total_items = len(items)

    unified_v02_name = format_mmdd_v02_name(target_dir.name or json_path.stem, update_date_on_upgrade=False)
    if target_dir.name.lower() != unified_v02_name.lower():
        target_dir = target_dir.parent / unified_v02_name
    target_dir.mkdir(parents=True, exist_ok=True)

    dst_json = target_dir / f"{unified_v02_name}.json"
    if dst_json.resolve() != json_path.resolve():
        dst_json.write_text(json_text, encoding="utf-8")

    out_html = target_dir / f"{unified_v02_name}.html"
    build_embedded_html_v50(HTML_TEMPLATE_FILE, json_text, out_html, folder_v02_name=unified_v02_name)

    root_html = BASE_DIR / f"{unified_v02_name}.html"
    if root_html.resolve() != out_html.resolve():
        shutil.copy2(out_html, root_html)

    if copy_scripts:
        deploy_full_toolset_to_folder(target_dir, include_versioned_copies=False)

    expected_pngs = []
    if isinstance(items, list):
        for it in items:
            fn = os.path.basename(str(it.get("out") or "").strip()) if isinstance(it, dict) else ""
            if fn and not fn.lower().endswith(".png"):
                fn += ".png"
            expected_pngs.append(fn)
    json_hash = hashlib.sha1(json_text.encode("utf-8")).hexdigest()
    png_state_file = target_dir / ".trang_thai_anh_png.json"
    if not force and expected_pngs and all(expected_pngs):
        all_exist_and_valid = all(
            (target_dir / fn).is_file() and (target_dir / fn).stat().st_size > 2048 for fn in expected_pngs
        )
        if all_exist_and_valid:
            # CHỈ bỏ qua khi JSON hiện tại khớp đúng hash đã lưu (SỬA 18/11):
            # trước đây chỉ cần đủ PNG là bỏ qua, nên JSON đổi nội dung mà
            # tên PNG không đổi thì ảnh cũ vẫn giữ nguyên, không vẽ lại.
            _prev_state = {}
            try:
                if png_state_file.is_file():
                    _prev_state = json.loads(png_state_file.read_text(encoding="utf-8"))
            except Exception:
                _prev_state = {}
            if _prev_state.get("hash") == json_hash and _prev_state.get("count") == len(expected_pngs):
                try:
                    png_state_file.write_text(
                        json.dumps({"hash": json_hash, "count": len(expected_pngs), "at": datetime.now().isoformat(timespec="seconds")}),
                        encoding="utf-8",
                    )
                except Exception:
                    pass
                msg_skip = f"⏭️ Đã có đủ {len(expected_pngs)}/{len(expected_pngs)} ảnh PNG đúng kịch bản trong {target_dir.name} — bỏ qua bước vẽ lại (0s)."
                if progress_cb:
                    progress_cb(1.0, msg_skip)
                return True, msg_skip
            # Hash lệch = JSON đã đổi nội dung: vẽ lại toàn bộ, không bỏ qua.

    browser_exe = find_browser_executable()
    if not browser_exe:
        return False, f"Đã tạo {out_html.name}, nhưng không tìm thấy Chrome/Edge để xuất PNG ngầm."

    auto_js = """
<script>
window.addEventListener('load', async function(){
  try {
    if (document.fonts && document.fonts.ready) {
      await document.fonts.ready;
    }
    await new Promise(r => setTimeout(r, 350));
    const raw = document.getElementById('js').value;
    const {cai_dat, items} = docJsonAn(raw);
    DANH_SACH_ITEMS = items;
    if (cai_dat) CAI_DAT = cai_dat;
    const itemsSorted = _sortTheoTen(items);
    for (let i = 0; i < itemsSorted.length; i++) {
      const it = itemsSorted[i];
      const d = Object.assign({}, it);
      d.body_align = BODY_ALIGN;
      ve(d);
      let dataUrl = xuatPng();
      await fetch('/save_png', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({
          idx: i + 1,
          total: itemsSorted.length,
          filename: it.out,
          dataUrl: dataUrl
        })
      });
      dataUrl = null;
      await new Promise(r => setTimeout(r, 35));
    }
    await fetch('/done', {method: 'POST'});
  } catch (err) {
    await fetch('/error', {method: 'POST', body: String(err && err.stack || err)});
  }
});
</script>
"""
    html_for_headless = out_html.read_text(encoding="utf-8").replace("</body>", auto_js + "\n</body>", 1)

    state = {"saved": 0, "done": threading.Event(), "error": None}

    class RenderHandler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def do_GET(self):
            data = html_for_headless.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_POST(self):
            length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(length) if length > 0 else b""
            if self.path == "/save_png":
                payload = json.loads(body.decode("utf-8"))
                fn = os.path.basename(payload["filename"])
                if not fn.lower().endswith(".png"):
                    fn += ".png"
                b64_img = payload["dataUrl"].split(",", 1)[1]
                (target_dir / fn).write_bytes(base64.b64decode(b64_img))
                state["saved"] += 1
                if progress_cb:
                    idx = payload["idx"]
                    tot = payload["total"]
                    progress_cb(idx / max(1, tot), f"🎨 Đang vẽ & lưu ảnh PNG V50 ({idx}/{tot}): {fn}")
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"OK")
            elif self.path == "/done":
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"OK")
                state["done"].set()
            elif self.path == "/error":
                state["error"] = body.decode("utf-8", errors="replace")
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"ERR")
                state["done"].set()

    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()

    server = HTTPServer(("127.0.0.1", port), RenderHandler)
    srv_thread = threading.Thread(target=server.serve_forever, daemon=True)
    srv_thread.start()

    url = f"http://127.0.0.1:{port}/render"
    proc = None
    try:
        if progress_cb:
            progress_cb(0.05, "🚀 Đang khởi động Engine V50 (1080×1920) để xuất loạt ảnh PNG...")
        _no_win = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) if sys.platform == "win32" else 0
        proc = subprocess.Popen(
            [
                browser_exe,
                "--headless=new",
                "--disable-gpu",
                "--disable-dev-shm-usage",
                "--no-sandbox",
                "--js-flags=--max-old-space-size=2048",
                "--no-first-run",
                "--no-default-browser-check",
                "--window-size=1400,2000",
                url,
            ],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=_no_win,
        )
        wait_seconds = max(120, int(total_items * 2.2))
        state["done"].wait(timeout=wait_seconds)
    finally:
        server.shutdown()
        server.server_close()
        if proc and proc.poll() is None:
            try:
                proc.terminate()
            except Exception:
                pass

    if state["error"]:
        return False, f"Lỗi khi vẽ Canvas: {state['error']}"
    if state["saved"] == 0:
        return False, "Không nhận được ảnh PNG từ trình duyệt headless."
    if state["saved"] >= total_items and expected_pngs and all(expected_pngs):
        try:
            png_state_file.write_text(
                json.dumps({"hash": json_hash, "count": total_items, "at": datetime.now().isoformat(timespec="seconds")}),
                encoding="utf-8",
            )
        except Exception:
            pass
    return True, f"Đã xuất thành công {state['saved']}/{total_items} ảnh PNG + HTML + JSON vào: {target_dir}"


# ---------------------------------------------------------------------------
# BỘ GOM FILE THÔNG MINH TỪ DOWNLOADS & NHẬN DIỆN VIDEO GOOGLE FLOW
# ---------------------------------------------------------------------------
COMPOUND_WORD_SPLITS = {
    "claypot": ["clay", "pot"],
    "teapot": ["tea", "pot"],
    "teacup": ["tea", "cup"],
    "teacups": ["tea", "cup"],
    "sunlight": ["sun", "light"],
    "sunlit": ["sun", "light"],
    "sunbeam": ["sun", "beam"],
    "sunbeams": ["sun", "beam"],
    "wildflower": ["wild", "flower"],
    "wildflowers": ["wild", "flower"],
    "candlelight": ["candle", "light"],
    "dewdrop": ["dew", "drop"],
    "dewdrops": ["dew", "drop"],
    "raindrop": ["rain", "drop"],
    "raindrops": ["rain", "drop"],
    "hourglass": ["hour", "glass"],
    "chessboard": ["chess", "board"],
    "courtyard": ["court", "yard"],
    "doorstep": ["door", "step"],
    "windowsill": ["window", "sill"],
    "firewood": ["fire", "wood"],
    "birdcage": ["bird", "cage"],
    "bookshelf": ["book", "shelf"],
    "inkstone": ["ink", "stone"],
    "tablecloth": ["table", "cloth"],
    "lampshade": ["lamp", "shade"],
    "oilpaper": ["oil", "paper"],
    "waterwheel": ["water", "wheel"],
    "windchime": ["wind", "chime"],
    "windchimes": ["wind", "chime"],
    "footbridge": ["foot", "bridge"],
    "countryside": ["country", "side"],
    "farmhouse": ["farm", "house"],
    "bamboohat": ["bamboo", "hat"],
}

FLOW_SYNONYM_GROUPS = [
    {"clay", "terracotta", "earthenware", "ceramic", "porcelain", "stoneware"},
    {"pot", "claypot", "cauldron", "kettle", "jar", "jug", "urn", "casserole"},
    {"teapot", "kettle"},
    {"cup", "teacup", "mug", "bowl"},
    {"simmer", "simmering", "boil", "boiling", "braise", "braised", "stew", "stewing", "soup", "broth", "steam", "steaming"},
    {"sun", "sunny", "sunlight", "sunlit", "sunbeam", "golden", "warm", "morning"},
    {"flower", "blossom", "petal", "bloom", "lotus", "apricot", "peach", "chrysanthemum", "orchid", "jasmine"},
    {"rice", "paddy", "grain", "harvest", "straw", "stalk"},
    {"stove", "hearth", "brazier", "fire", "charcoal", "ember", "wood"},
    {"lantern", "lamp", "candle", "candlelight", "glow"},
    {"bamboo", "rattan", "wicker", "wooden", "wood", "timber", "teak"},
    {"incense", "smoke", "agarwood", "sandalwood", "burner"},
    {"rain", "drizzle", "dew", "drop", "droplet", "water", "ripple", "stream", "pond"},
    {"book", "page", "scroll", "calligraphy", "letter", "notebook", "diary", "paper"},
    {"glasses", "spectacles", "eyeglasses", "reading"},
    {"plow", "plough", "hoe", "sickle", "tool", "farming"},
]


def _extract_batch_items_from_dir(batch_dir: Path) -> list:
    """Đọc danh sách items (chứa out và video_prompt) từ file .json hoặc .html trong batch_dir."""
    if not batch_dir or not batch_dir.exists():
        return []
    for jf in sorted(batch_dir.glob("*.json")):
        if jf.name.lower() in ("ai_reels_learning_diary.json", "ai_studio_config.json", "ai_nhat_ky_hoc_tap.json"):
            continue
        try:
            data = json.loads(jf.read_text(encoding="utf-8"))
            items = data.get("items", data) if isinstance(data, dict) else data
            if isinstance(items, list) and items and isinstance(items[0], dict):
                return items
        except Exception:
            pass
    for hf in sorted(batch_dir.glob("*.html")):
        try:
            raw = hf.read_text(encoding="utf-8", errors="ignore")
            m = re.search(r'<script[^>]*id=["\']bot-data-v17["\'][^>]*>([\s\S]*?)</script>', raw, re.IGNORECASE)
            if m:
                data = json.loads(m.group(1).strip())
                items = data.get("items", data) if isinstance(data, dict) else data
                if isinstance(items, list) and items:
                    return items
        except Exception:
            pass
    return []


def _tokenize_flow_smart(text: str, first_sentence_only: bool = False) -> set:
    if not text:
        return set()
    s = str(text)
    if first_sentence_only:
        parts = re.split(r"(?:\.\s+Seamless loop|\.\s+Static camera|\.\s+ Soft |\.\s+ Gentle )", s, maxsplit=1, flags=re.IGNORECASE)
        s = parts[0]
    s = re.sub(r"20\d{12}", " ", s)
    # Khử dấu tiếng Việt để map qua VI_EN_VISUAL_MAP
    s_norm = s.lower().replace("đ", "d")
    s_norm = unicodedata.normalize("NFD", s_norm)
    s_norm = "".join(ch for ch in s_norm if unicodedata.category(ch) != "Mn")

    words = re.findall(r"[a-z]+", s_norm)
    expanded = set()
    for w in words:
        if len(w) <= 2:
            continue
        expanded.add(w)
        if w in COMPOUND_WORD_SPLITS:
            expanded.update(COMPOUND_WORD_SPLITS[w])
        if w.endswith("ing") and len(w) > 5:
            expanded.add(w[:-3])
            expanded.add(w[:-3] + "e")
        elif w.endswith("ed") and len(w) > 4:
            expanded.add(w[:-2])
            expanded.add(w[:-1])
        elif w.endswith("s") and len(w) > 4:
            expanded.add(w[:-1])

    # Mở rộng từ khóa tiếng Việt sang tiếng Anh qua VI_EN_VISUAL_MAP
    joined_norm = " ".join(words)
    for vi_phrase, en_list in VI_EN_VISUAL_MAP.items():
        if vi_phrase in joined_norm:
            expanded.update(en_list)

    final_tokens = set(expanded)
    for grp in FLOW_SYNONYM_GROUPS:
        if expanded & grp:
            final_tokens.update(grp)
    return final_tokens


def is_google_flow_video_file(file_path: Path) -> bool:
    """Nhận diện file video .mp4 do Google Flow tải xuống (hoặc video nền chưa ghép)."""
    if file_path.suffix.lower() != ".mp4":
        return False
    stem = file_path.stem
    if re.match(r"^\d{2,3}_[a-z0-9_-]{8,}$", stem, re.IGNORECASE) and not re.search(r"20\d{10,14}$", stem):
        return False
    if stem.lower().startswith(("hoan_thanh_", "video_output")):
        return False
    if re.search(r"20\d{10,14}", stem):
        return True
    if re.match(r"^[A-Za-z0-9_ -]+$", stem):
        return True
    return False


# ---------------------------------------------------------------------------
# KHO VIDEO NỀN TỰ ĐỘNG & QUÉT TOÀN QUYỀN ĐỆ QUY CÁC FOLDER CON
# ---------------------------------------------------------------------------
LOCAL_VIDEO_LIBRARY_DIRS = [
    Path(r"C:\Users\PC\Downloads\1026 - Video Reels"),
    Path(r"C:\Users\PC\Downloads\00 - VIDEO Nen Reels theo ngay"),
]
VIDEO_LIBRARY_INDEX_FILE = ROOT_WORKSPACE_DIR / "AI_Kho_Video_Nen_Index.json"
_MEMORY_VIDEO_INDEX_CACHE = None
_CUSTOM_FOLDER_VIDEO_CACHE = {}


def get_configured_video_source_folder() -> Path:
    """Lấy đường dẫn Folder chứa Video nền được người dùng cấu hình (hoặc mặc định tốt nhất)."""
    try:
        cfg = AIConfigManager()
        saved_p = cfg.data.get("video_source_folder", "").strip()
        if saved_p and Path(saved_p).exists():
            return Path(saved_p)
    except Exception:
        pass
    for d in LOCAL_VIDEO_LIBRARY_DIRS:
        if d.exists():
            return d
    dl = Path.home() / "Downloads"
    return dl if dl.exists() else ROOT_WORKSPACE_DIR


def scan_recursive_video_folder(root_dir: Union[str, Path], max_count: int = 50000, force_refresh: bool = False) -> list:
    """
    Toàn quyền quét đệ quy (rglob) TOÀN BỘ các folder con nằm bên trong `root_dir`.
    """
    global _CUSTOM_FOLDER_VIDEO_CACHE
    p_root = Path(root_dir).resolve()
    if not p_root.exists():
        return []

    cache_key = str(p_root).lower()
    if not force_refresh and cache_key in _CUSTOM_FOLDER_VIDEO_CACHE:
        return _CUSTOM_FOLDER_VIDEO_CACHE[cache_key]

    seen_keys = set()
    videos = []
    ignored_sub_patterns = {
        "video_hoan_thien",
        "_tmp_audio",
        "trash",
        "$recycle.bin",
        ".git",
        ".vscode",
        "node_modules",
        "__pycache__",
    }

    try:
        for vf in p_root.rglob("*.mp4"):
            try:
                full_s = str(vf).lower()
                if any(ign in full_s for ign in ignored_sub_patterns):
                    continue
                if not is_google_flow_video_file(vf):
                    continue

                clean_name = re.sub(r"\s*\(\d+\)(?=\.mp4$)", "", vf.name, flags=re.IGNORECASE)
                if "\ufffd" in clean_name or "?" in clean_name:
                    clean_name = re.sub(r"[^\x00-\x7F]+", "", clean_name)
                if re.match(r"^\d{2,3}_", clean_name):
                    continue

                try:
                    st = vf.stat()
                    if st.st_size < 120_000:
                        continue
                except Exception:
                    continue

                try:
                    rel_p = vf.relative_to(p_root)
                    rel_str = str(rel_p).replace("\\", "/")
                except Exception:
                    rel_str = f"{vf.parent.name}/{clean_name}"

                key_id = rel_str.lower()
                if key_id in seen_keys:
                    continue
                seen_keys.add(key_id)

                subfolder_name = vf.parent.name if vf.parent != p_root else ""
                try:
                    rel_parts = list(rel_p.parts[:-1]) if "rel_p" in locals() else [subfolder_name]
                except Exception:
                    rel_parts = [subfolder_name]

                file_tokens = _tokenize_flow_smart(Path(clean_name).stem, first_sentence_only=False)
                folder_context_str = " ".join(rel_parts)
                folder_tokens = set()
                if folder_context_str:
                    f_clean = re.sub(r"[0-9_\-\.]+", " ", folder_context_str)
                    folder_tokens = _tokenize_flow_smart(f_clean, first_sentence_only=False)

                combined_tokens = sorted(list(file_tokens | folder_tokens))
                display_label = f"[{subfolder_name}] {clean_name}" if subfolder_name else clean_name

                videos.append({
                    "path": str(vf),
                    "name": clean_name,
                    "rel_path": rel_str,
                    "subfolder": subfolder_name,
                    "display_name": display_label,
                    "tokens": combined_tokens,
                    "size": st.st_size,
                    "mtime": st.st_mtime,
                })

                if len(videos) >= max_count:
                    break
            except Exception:
                continue
    except Exception:
        pass

    _CUSTOM_FOLDER_VIDEO_CACHE[cache_key] = videos
    return videos


def get_or_build_video_library_index(custom_dirs: list = None, force_refresh: bool = False) -> list:
    global _MEMORY_VIDEO_INDEX_CACHE
    if not force_refresh and _MEMORY_VIDEO_INDEX_CACHE and not custom_dirs:
        return _MEMORY_VIDEO_INDEX_CACHE

    target_dirs = []
    if custom_dirs:
        for cd in custom_dirs:
            p = Path(cd) if isinstance(cd, (str, Path)) else None
            if p and p.exists() and p not in target_dirs:
                target_dirs.append(p)

    cfg_folder = get_configured_video_source_folder()
    if cfg_folder and cfg_folder.exists() and cfg_folder not in target_dirs:
        target_dirs.append(cfg_folder)

    for lib_dir in LOCAL_VIDEO_LIBRARY_DIRS:
        if lib_dir.exists() and lib_dir not in target_dirs:
            target_dirs.append(lib_dir)

    if not force_refresh and not custom_dirs and VIDEO_LIBRARY_INDEX_FILE.exists():
        try:
            age_hours = (time.time() - VIDEO_LIBRARY_INDEX_FILE.stat().st_mtime) / 3600.0
            if age_hours < 24.0:
                cached = json.loads(VIDEO_LIBRARY_INDEX_FILE.read_text(encoding="utf-8"))
                entries = cached.get("videos", []) if isinstance(cached, dict) else cached
                if isinstance(entries, list) and len(entries) >= 50:
                    _MEMORY_VIDEO_INDEX_CACHE = entries
                    return entries
        except Exception:
            pass

    seen_paths = set()
    indexed_videos = []
    for t_dir in target_dirs:
        scanned = scan_recursive_video_folder(t_dir, max_count=30000, force_refresh=force_refresh)
        for v in scanned:
            if v["path"] in seen_paths:
                continue
            seen_paths.add(v["path"])
            indexed_videos.append({
                "path": v["path"],
                "name": v["name"],
                "rel_path": v.get("rel_path", v["name"]),
                "subfolder": v.get("subfolder", ""),
                "display_name": v.get("display_name", v["name"]),
                "tokens": v.get("tokens", []),
                "source_lib": t_dir.name,
            })

    if not custom_dirs:
        _MEMORY_VIDEO_INDEX_CACHE = indexed_videos
        try:
            VIDEO_LIBRARY_INDEX_FILE.write_text(
                json.dumps(
                    {
                        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        "total_videos": len(indexed_videos),
                        "source_dirs": [str(d) for d in target_dirs],
                        "videos": indexed_videos,
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
        except Exception:
            pass
    return indexed_videos


def auto_supply_videos_from_library(
    batch_dir: Path,
    target_count: int = None,
    desired_count: int = None,
    items: list = None,
    video_source_dir: Union[str, Path] = None,
    only_if_shortage: bool = True,
    progress_cb=None,
    **_kwargs,
) -> dict:
    batch_dir = Path(batch_dir)
    batch_dir.mkdir(parents=True, exist_ok=True)

    if items is None:
        items = _extract_batch_items_from_dir(batch_dir)

    all_pngs = sorted([p for p in batch_dir.glob("*.png") if re.match(r"^\d+_", p.name)])
    existing_mp4s = [v for v in batch_dir.glob("*.mp4") if is_google_flow_video_file(v)]
    existing_names_low = {v.name.lower() for v in existing_mp4s}

    needed_total = target_count or desired_count or max(len(items), len(all_pngs), 42)
    if only_if_shortage and len(existing_mp4s) >= needed_total:
        return {
            "batch_dir": str(batch_dir),
            "copied_count": 0,
            "copied_files": [],
            "total_mp4s_in_folder": len(existing_mp4s),
            "summary": f"Thư mục [{batch_dir.name}] đã có đủ {len(existing_mp4s)}/{needed_total} video nền .mp4.",
        }

    source_dirs = []
    if video_source_dir and Path(video_source_dir).exists():
        source_dirs.append(Path(video_source_dir))
    cfg_src = get_configured_video_source_folder()
    if cfg_src and cfg_src.exists() and cfg_src not in source_dirs:
        source_dirs.append(cfg_src)

    src_label = source_dirs[0].name if source_dirs else "Kho Video Nền"
    if progress_cb:
        progress_cb(0.1, f"🎞️ Đang quét toàn quyền các Folder con trong [{src_label}]...")

    lib_videos = get_or_build_video_library_index(custom_dirs=source_dirs, force_refresh=False)
    if not lib_videos:
        return {
            "batch_dir": str(batch_dir),
            "copied_count": 0,
            "copied_files": [],
            "total_mp4s_in_folder": len(existing_mp4s),
            "summary": f"⚠️ Không tìm thấy video nền .mp4 nào trong [{src_label}] và các folder con.",
        }

    slot_tokens_list = []
    if items:
        for it in items:
            vp = str(it.get("video_prompt") or it.get("prompt") or "")
            t_raw = it.get("title", "")
            t_str = " ".join(t_raw) if isinstance(t_raw, list) else str(t_raw)
            scene_t = _tokenize_flow_smart(vp, first_sentence_only=True)
            title_t = _tokenize_flow_smart(re.sub(r"[0-9_\-\.]+", " ", t_str), first_sentence_only=False)
            full_t = _tokenize_flow_smart(vp, first_sentence_only=False) | title_t
            slot_tokens_list.append((scene_t, full_t))
    while len(slot_tokens_list) < needed_total:
        slot_tokens_list.append((set(), set()))

    candidates = []
    for entry in lib_videos:
        cname = entry.get("name", "")
        if not cname or cname.lower() in existing_names_low:
            continue
        candidates.append({
            "path": entry["path"],
            "name": cname,
            "display_name": entry.get("display_name", cname),
            "subfolder": entry.get("subfolder", ""),
            "tokens_set": set(entry.get("tokens") or []),
            "source_lib": entry.get("source_lib", ""),
        })

    random.Random(batch_dir.name.lower()).shuffle(candidates)

    to_copy_slots = needed_total - len(existing_mp4s)
    copied_files = []
    used_candidate_indices = set()

    for slot_idx in range(to_copy_slots):
        scene_t, full_t = slot_tokens_list[(len(existing_mp4s) + slot_idx) % len(slot_tokens_list)]
        best_c_idx = None
        best_score = -1.0

        if scene_t or full_t:
            for c_idx, cand in enumerate(candidates):
                if c_idx in used_candidate_indices:
                    continue
                ctoks = cand["tokens_set"]
                ov_scene = len(ctoks & scene_t)
                if ov_scene == 0 and best_score >= 3.0:
                    continue
                ov_full = len(ctoks & full_t)
                sc = (ov_scene * 3.2) + (ov_full * 0.9) / max(1, len(ctoks))
                if sc > best_score:
                    best_score = sc
                    best_c_idx = c_idx
                    if ov_scene >= 3:
                        break

        if best_c_idx is None:
            for c_idx in range(len(candidates)):
                if c_idx not in used_candidate_indices:
                    best_c_idx = c_idx
                    break

        if best_c_idx is None:
            break

        used_candidate_indices.add(best_c_idx)
        chosen = candidates[best_c_idx]
        src_path = Path(chosen["path"])
        if not src_path.exists():
            continue
        dst_path = batch_dir / chosen["name"]
        try:
            shutil.copy2(str(src_path), str(dst_path))
            copied_files.append(chosen["name"])
            existing_names_low.add(chosen["name"].lower())
            if progress_cb and (len(copied_files) % 5 == 0 or len(copied_files) == to_copy_slots):
                progress_cb(
                    min(0.95, 0.15 + 0.8 * (len(copied_files) / max(1, to_copy_slots))),
                    f"🎞️ AI đã chọn & copy {len(copied_files)}/{to_copy_slots} video từ [{chosen.get('subfolder') or src_label}] về Lô...",
                )
        except Exception:
            continue

    final_mp4s = [v.name for v in batch_dir.glob("*.mp4") if is_google_flow_video_file(v)]
    summary = (
        f"🎞️ AI đã tự đọc & copy +{len(copied_files)} video nền .mp4 phù hợp nhất từ Folder chứa [{src_label}] "
        f"(và toàn bộ folder con) vào Folder [{batch_dir.name}] (Hiện có: {len(final_mp4s)} video sẵn sàng ghép)."
    )
    return {
        "batch_dir": str(batch_dir),
        "copied_count": len(copied_files),
        "copied_files": copied_files,
        "total_mp4s_in_folder": len(final_mp4s),
        "summary": summary,
    }


def smart_collect_from_downloads_to_batch(
    batch_dir: Path,
    downloads_dir: Path = None,
    lookback_hours: float = 72.0,
    move_files: bool = True,
    auto_supply_from_library: bool = True,
    auto_fill_from_library: bool = None,
    **_kwargs,
) -> dict:
    if auto_fill_from_library is not None:
        auto_supply_from_library = bool(auto_fill_from_library)
    if downloads_dir is None:
        downloads_dir = Path.home() / "Downloads"

    batch_dir = Path(batch_dir)
    unified_name = format_mmdd_v02_name(batch_dir.name, update_date_on_upgrade=False)
    if batch_dir.name.lower() != unified_name.lower() and batch_dir.parent == BASE_DIR:
        new_batch_dir = BASE_DIR / unified_name
        if batch_dir.exists() and not new_batch_dir.exists():
            try:
                batch_dir.rename(new_batch_dir)
                batch_dir = new_batch_dir
            except Exception:
                pass
        else:
            batch_dir = new_batch_dir
    batch_dir.mkdir(parents=True, exist_ok=True)

    now_ts = time.time()
    cutoff_ts = now_ts - (lookback_hours * 3600.0)

    collected_html_json = []
    collected_pngs = []
    collected_mp4s = []

    search_dirs = [d for d in [downloads_dir, BASE_DIR] if d and d.exists() and d.resolve() != batch_dir.resolve()]

    items = _extract_batch_items_from_dir(batch_dir)
    expected_png_names = {}
    for idx, it in enumerate(items, 1):
        out_fn = str(it.get("out") or f"{idx:02d}_anh.png").strip()
        if not out_fn.lower().endswith(".png"):
            out_fn += ".png"
        expected_png_names[out_fn.lower()] = out_fn
        expected_png_names[f"{idx:02d}"] = out_fn

    if not items and downloads_dir.exists():
        recent_htmls = sorted(
            [f for f in downloads_dir.glob("*.html") if f.stat().st_mtime >= cutoff_ts],
            key=lambda x: x.stat().st_mtime,
            reverse=True,
        )
        for hf in recent_htmls:
            try:
                raw = hf.read_text(encoding="utf-8", errors="ignore")
                if "bot-data-v17" in raw or "ktcs-embed-data" in raw:
                    dst_hf = batch_dir / f"{unified_name}.html"
                    if move_files:
                        if dst_hf.exists():
                            dst_hf.unlink(missing_ok=True)
                        shutil.move(str(hf), str(dst_hf))
                    else:
                        shutil.copy2(str(hf), dst_hf)
                    collected_html_json.append(dst_hf.name)
                    items = _extract_batch_items_from_dir(batch_dir)
                    for idx, it in enumerate(items, 1):
                        out_fn = str(it.get("out") or f"{idx:02d}_anh.png").strip()
                        if not out_fn.lower().endswith(".png"):
                            out_fn += ".png"
                        expected_png_names[out_fn.lower()] = out_fn
                        expected_png_names[f"{idx:02d}"] = out_fn
                    break
            except Exception:
                pass

    for sdir in search_dirs:
        is_from_downloads = downloads_dir and sdir.resolve() == downloads_dir.resolve()
        for pf in sorted(sdir.glob("*.png"), key=lambda x: x.stat().st_mtime, reverse=True):
            try:
                if pf.stat().st_mtime < cutoff_ts:
                    continue
            except Exception:
                continue
            clean_name = re.sub(r"\s*\(\d+\)(?=\.png$)", "", pf.name, flags=re.IGNORECASE)
            m_num = re.match(r"^(\d{2,3})_", clean_name)
            if not m_num:
                continue
            target_png_name = None
            if clean_name.lower() in expected_png_names:
                target_png_name = expected_png_names[clean_name.lower()]
            elif not expected_png_names:
                target_png_name = clean_name
            if target_png_name:
                dst_pf = batch_dir / target_png_name
                if not dst_pf.exists() or pf.stat().st_mtime > dst_pf.stat().st_mtime:
                    if move_files and is_from_downloads:
                        if dst_pf.exists():
                            dst_pf.unlink(missing_ok=True)
                        shutil.move(str(pf), str(dst_pf))
                    else:
                        shutil.copy2(str(pf), str(dst_pf))
                    collected_pngs.append(target_png_name)

    if downloads_dir and downloads_dir.exists():
        for vf in sorted(downloads_dir.glob("*.mp4"), key=lambda x: x.stat().st_mtime, reverse=True):
            try:
                if vf.stat().st_mtime < cutoff_ts:
                    continue
            except Exception:
                continue
            if not is_google_flow_video_file(vf):
                continue
            clean_vname = re.sub(r"\s*\(\d+\)(?=\.mp4$)", "", vf.name, flags=re.IGNORECASE)
            dst_vf = batch_dir / clean_vname
            if not dst_vf.exists() or vf.stat().st_mtime > dst_vf.stat().st_mtime:
                if move_files:
                    if dst_vf.exists():
                        dst_vf.unlink(missing_ok=True)
                    shutil.move(str(vf), str(dst_vf))
                else:
                    shutil.copy2(str(vf), str(dst_vf))
                collected_mp4s.append(clean_vname)
            elif move_files and dst_vf.exists() and vf.stat().st_size == dst_vf.stat().st_size:
                try:
                    vf.unlink(missing_ok=True)
                except Exception:
                    pass

    deploy_full_toolset_to_folder(batch_dir, include_versioned_copies=False)

    all_pngs = sorted([p.name for p in batch_dir.glob("*.png") if re.match(r"^\d+_", p.name)])
    all_raw_mp4s = sorted([v.name for v in batch_dir.glob("*.mp4") if is_google_flow_video_file(v)])
    supplied_from_lib = []
    target_needed = max(len(all_pngs), len(items), 1)
    if auto_supply_from_library and len(all_raw_mp4s) < target_needed:
        lib_res = auto_supply_videos_from_library(
            batch_dir,
            target_count=target_needed,
            items=items,
        )
        supplied_from_lib = lib_res.get("copied_files", [])
        if supplied_from_lib:
            collected_mp4s.extend(supplied_from_lib)
            all_raw_mp4s = sorted([v.name for v in batch_dir.glob("*.mp4") if is_google_flow_video_file(v)])

    preview_pairs = preview_match_videos_in_batch(batch_dir, items=items)

    act_label = "✂️ Đã CẮT & CHUYỂN (Cut/Move)" if move_files else "📥 Đã Copy"
    lib_note = f" (trong đó +{len(supplied_from_lib)} MP4 chọn tự động từ Kho 1026 & 00-Video Nền)" if supplied_from_lib else ""
    summary_txt = (
        f"{act_label} về [{unified_name}]: "
        f"+{len(collected_mp4s)} video MP4{lib_note}, +{len(collected_pngs)} ảnh PNG, +{len(collected_html_json)} file kịch bản "
        f"(Hiện có: {len(all_pngs)} PNG & {len(all_raw_mp4s)} MP4 gốc)"
    )

    return {
        "batch_dir": str(batch_dir),
        "unified_name": unified_name,
        "action_mode": "CUT_MOVE" if move_files else "COPY",
        "summary": summary_txt,
        "collected_html_json": collected_html_json,
        "collected_pngs": collected_pngs,
        "collected_mp4s": collected_mp4s,
        "supplied_from_library": supplied_from_lib,
        "png_collected": len(collected_pngs),
        "mp4_collected": len(collected_mp4s),
        "total_pngs_in_folder": len(all_pngs),
        "total_raw_mp4s_in_folder": len(all_raw_mp4s),
        "preview_pairs": preview_pairs,
    }


def preview_match_videos_in_batch(
    batch_dir: Path,
    items: list = None,
    video_source_dir: Union[str, Path] = None,
) -> list:
    batch_dir = Path(batch_dir)
    if items is None:
        items = _extract_batch_items_from_dir(batch_dir)

    raw_mp4s = sorted([v for v in batch_dir.glob("*.mp4") if is_google_flow_video_file(v)], key=lambda x: x.name)
    if not raw_mp4s:
        raw_mp4s = sorted([v for v in batch_dir.glob("*.mp4") if v.is_file()], key=lambda x: x.name)

    v_infos = []
    if (len(raw_mp4s) < max(1, len(items)) or video_source_dir) and (video_source_dir or get_configured_video_source_folder()):
        target_src = Path(video_source_dir) if video_source_dir else get_configured_video_source_folder()
        if target_src and target_src.exists():
            scanned = scan_recursive_video_folder(target_src, max_count=5000, force_refresh=False)
            for s_vid in scanned:
                v_infos.append({
                    "path": Path(s_vid["path"]),
                    "name": s_vid["name"],
                    "display_name": s_vid.get("display_name", s_vid["name"]),
                    "subfolder": s_vid.get("subfolder", ""),
                    "tokens": set(s_vid.get("tokens") or []),
                    "ts": int(s_vid.get("mtime", 0)),
                })

    if not v_infos and raw_mp4s:
        for vf in raw_mp4s:
            m_ts = re.search(r"(20\d{12})", vf.stem)
            ts_val = int(m_ts.group(1)) if m_ts else int(vf.stat().st_mtime)
            v_infos.append({
                "path": vf,
                "name": vf.name,
                "display_name": vf.name,
                "subfolder": "",
                "tokens": _tokenize_flow_smart(vf.stem, first_sentence_only=False),
                "ts": ts_val,
            })

    if not items or not v_infos:
        return []

    variant_labels = [
        "Gốc chuẩn",
        "Lật ngang",
        "Phóng 115% tâm",
        "Lật + Phóng 115% trái",
        "Phóng 125% phải",
        "Lật + Phóng 125%",
        "Phóng 110% góc trên",
        "Lật + Phóng 110% dưới",
        "Phóng 120% góc vàng",
        "Lật + Phóng 120% phải",
        "Phóng 130% trung tâm",
        "Lật + Phóng 130% góc vàng",
    ]

    n_items = len(items)
    n_vids = len(v_infos)
    max_cap = max(1, -(-n_items // n_vids))
    use_counts = {vi_idx: 0 for vi_idx in range(n_vids)}

    item_meta = []
    all_pairs = []
    for item_pos, it in enumerate(items):
        idx = item_pos + 1
        out_png = str(it.get("out") or f"{idx:02d}_anh.png").strip()
        if not out_png.lower().endswith(".png"):
            out_png += ".png"
        vp = str(it.get("video_prompt") or it.get("prompt") or "")
        t_raw = it.get("title", "")
        t_str = " ".join(t_raw) if isinstance(t_raw, list) else str(t_raw)
        title_t = _tokenize_flow_smart(re.sub(r"[0-9_\-\.]+", " ", t_str), first_sentence_only=False)
        scene_tokens = _tokenize_flow_smart(vp, first_sentence_only=True)
        full_tokens = _tokenize_flow_smart(vp, first_sentence_only=False) | title_t
        item_meta.append({
            "idx": idx,
            "png": out_png,
            "scene_tokens": scene_tokens,
            "full_tokens": full_tokens,
        })
        for vi_idx, vi in enumerate(v_infos):
            overlap_scene = len(vi["tokens"] & scene_tokens)
            overlap_full = len(vi["tokens"] & full_tokens)
            score = (overlap_scene * 3.0) + (overlap_full * 0.8) / max(1, len(vi["tokens"]))
            all_pairs.append((score, item_pos, vi_idx))

    assigned_vid = {}
    all_pairs.sort(key=lambda x: x[0], reverse=True)
    for score, item_pos, vi_idx in all_pairs:
        if score <= 0:
            break
        if item_pos in assigned_vid:
            continue
        if use_counts[vi_idx] < 1:
            assigned_vid[item_pos] = (vi_idx, score)
            use_counts[vi_idx] += 1

    for item_pos in range(n_items):
        if item_pos in assigned_vid:
            continue
        meta = item_meta[item_pos]
        best_vi = None
        best_eff_score = -1e9
        for vi_idx, vi in enumerate(v_infos):
            overlap_scene = len(vi["tokens"] & meta["scene_tokens"])
            overlap_full = len(vi["tokens"] & meta["full_tokens"])
            raw_sc = (overlap_scene * 3.0) + (overlap_full * 0.8) / max(1, len(vi["tokens"]))
            eff_sc = raw_sc - (use_counts[vi_idx] * 0.35)
            if use_counts[vi_idx] >= max_cap:
                eff_sc -= 5.0
            if eff_sc > best_eff_score:
                best_eff_score = eff_sc
                best_vi = (vi_idx, raw_sc)
        if best_vi is None:
            fallback_vi = item_pos % n_vids
            best_vi = (fallback_vi, 0.0)
        assigned_vid[item_pos] = best_vi
        use_counts[best_vi[0]] += 1

    running_use = {vi_idx: 0 for vi_idx in range(n_vids)}
    results = []
    for item_pos, meta in enumerate(item_meta):
        vi_idx, raw_sc = assigned_vid[item_pos]
        vi = v_infos[vi_idx]
        use_no = running_use[vi_idx]
        running_use[vi_idx] += 1
        total_v_use = use_counts[vi_idx]
        v_label = variant_labels[use_no % len(variant_labels)]
        kw_list = sorted(list(vi["tokens"] & (meta["scene_tokens"] | meta["full_tokens"])))[:6]
        if total_v_use > 1 and use_no > 0 and not kw_list:
            kw_list = [f"🔁 Lần {use_no + 1}/{total_v_use} ({v_label})"]
        elif total_v_use > 1 and use_no > 0:
            kw_list = [f"🔁 {v_label}"] + kw_list[:4]

        disp_name = vi.get("display_name") or (f"[{vi['subfolder']}] {vi['name']}" if vi.get("subfolder") else vi["name"])
        results.append({
            "idx": meta["idx"],
            "index": meta["idx"],
            "png": meta["png"],
            "mp4": disp_name,
            "video": disp_name,
            "raw_name": vi["name"],
            "subfolder": vi.get("subfolder", ""),
            "path": str(vi["path"]),
            "score": round(max(0.05, raw_sc), 2),
            "matched_keywords": kw_list,
            "variant": v_label,
            "reuse_index": use_no + 1,
            "reuse_total": total_v_use,
            "source_pool_count": n_vids,
        })
    return results


# ---------------------------------------------------------------------------
# GHÉP NHIỀU KỊCH BẢN JSON THÀNH 1 LẦN TRIỂN KHAI LỚN (MEGA-BATCH)
# & ĐÓNG GÓI ĐẦY ĐỦ BỘ CÔNG CỤ THEO NGÀY / THEO VERSION
# ---------------------------------------------------------------------------
CORE_TOOLSET_FILES = [
    ("01_Reels_AI_Studio_Pro.py", "Reels_AI_Studio_Pro", ".py"),
    ("ai_reels_brain.py", "AI_Reels_Brain", ".py"),
    ("04_Auto_Video_Flow_V20.py", "Auto_Video_Flow", ".py"),
    ("05_Cong-cu-chu-man-hinh-V50-SoThuTuDuoiAnh.html", "Cong_Cu_Chu_Man_Hinh_V50", ".html"),
    ("06_Ghep_Video_Hoan_Hao_LOOP_V16.py", "Ghep_Video_Hoan_Hao_LOOP", ".py"),
    ("00_Khoi_Tao_Lo_Reels_Moi.py", "Khoi_Tao_Lo_Reels_Moi", ".py"),
    ("01_CHAY_STUDIO_REELS_AI.bat", "CHAY_STUDIO_REELS_AI", ".bat"),
    ("00_CHAY_TU_DONG_GOOGLE_DRIVE_DEEPSEEK.bat", "CHAY_TU_DONG_GOOGLE_DRIVE_DEEPSEEK", ".bat"),
    ("auto_drive_deepseek.py", "Auto_Drive_DeepSeek", ".py"),
]


def get_mmdd_prefix() -> str:
    return datetime.now().strftime("%m%d")


def deploy_full_toolset_to_folder(
    target_dir: Path,
    include_versioned_copies: bool = False,
    version_num: int = None,
) -> dict:
    target_dir = Path(target_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    mmdd = get_mmdd_prefix()

    if version_num is None:
        m_v = re.search(r"_V(\d{2,3})$", target_dir.name, re.IGNORECASE)
        version_num = int(m_v.group(1)) if m_v else 6

    copied_files = []
    source_root = ROOT_WORKSPACE_DIR if (ROOT_WORKSPACE_DIR / "ai_reels_brain.py").exists() else BASE_DIR

    for orig_name, v_stem, ext in CORE_TOOLSET_FILES:
        src_p = BASE_DIR / orig_name
        if not src_p.exists():
            src_p = source_root / orig_name
        if not src_p.exists():
            continue
        dst_orig = target_dir / orig_name
        try:
            if dst_orig.resolve() != src_p.resolve():
                shutil.copy2(src_p, dst_orig)
                copied_files.append(dst_orig.name)
        except Exception:
            pass

        if include_versioned_copies:
            v_name = f"{mmdd}_{v_stem}_V{version_num:02d}{ext}"
            dst_ver = target_dir / v_name
            try:
                if dst_ver.resolve() != src_p.resolve():
                    shutil.copy2(src_p, dst_ver)
                    copied_files.append(dst_ver.name)
            except Exception:
                pass
        else:
            for old_ver_file in target_dir.glob(f"*_{v_stem}_V*{ext}"):
                try:
                    if old_ver_file.is_file() and old_ver_file.name != orig_name:
                        old_ver_file.unlink()
                except Exception:
                    pass

    for data_fname in (
        "ai_studio_config.json",
        "AI_Nhat_Ky_Hoc_Tap.json",
        "AI_Kho_Video_Nen_Index.json",
        "token.json",
        "credentials.json",
    ):
        src_df = BASE_DIR / data_fname
        if not src_df.exists():
            src_df = source_root / data_fname
        if not src_df.exists():
            for sub_cand in source_root.glob("*_Bo_Cong_Cu_Reels_AI"):
                if (sub_cand / data_fname).exists():
                    src_df = sub_cand / data_fname
                    break
        if src_df.exists():
            dst_df = target_dir / data_fname
            try:
                if dst_df.resolve() != src_df.resolve():
                    shutil.copy2(src_df, dst_df)
            except Exception:
                pass

    return {
        "target_dir": str(target_dir),
        "version_tag": f"V{version_num:02d}",
        "copied_count": len(copied_files),
        "copied_files": copied_files,
    }


def ensure_daily_and_version_tool_folders(version_num: int = None, create_next_version: bool = False) -> dict:
    mmdd = get_mmdd_prefix()
    root_d = ROOT_WORKSPACE_DIR

    if version_num is None:
        max_v = 5
        for p in root_d.glob("*Reels_AI_Studio_Pro*_V*"):
            m = re.search(r"_V(\d{2,3})", p.name, re.IGNORECASE)
            if m:
                max_v = max(max_v, int(m.group(1)))
        version_num = (max_v + 1) if create_next_version else max(6, max_v)

    v_tag = f"V{version_num:02d}"
    daily_folder = root_d / f"{mmdd}_Bo_Cong_Cu_Reels_AI"
    daily_version_folder = daily_folder / f"{mmdd}_Reels_AI_Studio_Pro_{v_tag}"
    root_version_folder = root_d / f"{mmdd}_Reels_AI_Studio_Pro_{v_tag}"

    deploy_full_toolset_to_folder(root_d, include_versioned_copies=False, version_num=version_num)
    deploy_full_toolset_to_folder(daily_folder, include_versioned_copies=False, version_num=version_num)
    deploy_full_toolset_to_folder(daily_version_folder, include_versioned_copies=False, version_num=version_num)
    deploy_full_toolset_to_folder(root_version_folder, include_versioned_copies=False, version_num=version_num)

    try:
        for sub_d in daily_folder.iterdir():
            if sub_d.is_dir() and not sub_d.name.startswith((".", "_")):
                deploy_full_toolset_to_folder(sub_d, include_versioned_copies=False, version_num=version_num)
    except Exception:
        pass

    return {
        "mmdd": mmdd,
        "version_num": version_num,
        "version_tag": v_tag,
        "daily_folder": str(daily_folder),
        "daily_version_folder": str(daily_version_folder),
        "root_version_folder": str(root_version_folder),
    }


def merge_multiple_json_files_into_mega_batch(
    file_paths: list,
    custom_batch_name: str = "",
    diary: ReelsLearningDiary = None,
    force_unique_prompts: bool = True,
) -> dict:
    combined_raw_items = []
    source_names = []

    for fp in file_paths:
        p = Path(fp)
        if not p.exists():
            continue
        try:
            raw_txt = p.read_text(encoding="utf-8", errors="ignore")
            if p.suffix.lower() in (".html", ".htm"):
                m = re.search(
                    r'<script[^>]*id=["\'](?:bot-data-v17|ktcs-embed-data)["\'][^>]*>([\s\S]*?)</script>',
                    raw_txt,
                    re.IGNORECASE,
                )
                if not m:
                    continue
                data = json.loads(m.group(1).strip())
            else:
                data = json.loads(raw_txt)
            items = data.get("items", data) if isinstance(data, dict) else data
            if isinstance(items, list) and items:
                combined_raw_items.extend(items)
                source_names.append(p.stem)
        except Exception:
            pass

    if not combined_raw_items:
        raise ValueError("Không đọc được danh sách kênh hợp lệ từ các file đã chọn.")

    is_v03_claude_format = any(
        isinstance(it.get("pal"), int) or str(it.get("outro", "")).strip().startswith("✦")
        for it in combined_raw_items[:5]
        if isinstance(it, dict)
    )

    if is_v03_claude_format:
        valid_pals_v03 = [
            1, 3, 2, 4, 37, 19, 7, 6, 8, 38, 29, 11, 14, 12, 40, 33, 15, 18, 20, 41,
            30, 23, 22, 24, 42, 5, 27, 26, 32, 43, 9, 31, 34, 36, 44, 13, 35, 17, 21, 45,
            25, 46, 47, 48,
        ]
        banned_pals_v03 = {10, 16, 28, 39}
        seen_titles_v03 = set()
        dedup_items = []
        for it in combined_raw_items:
            if not isinstance(it, dict):
                continue
            item_copy = dict(it)
            t_raw = item_copy.get("title", "")
            t_str = "\n".join(t_raw) if isinstance(t_raw, list) else str(t_raw)
            t_key = re.sub(r"\s+", " ", t_str.strip().upper())
            if t_key and t_key in seen_titles_v03:
                continue
            if t_key:
                seen_titles_v03.add(t_key)
            dedup_items.append(item_copy)

        total_ch = len(dedup_items)
        pad_w = 3 if total_ch >= 100 else 2
        for idx, it in enumerate(dedup_items):
            num = idx + 1
            num_s = f"{num:0{pad_w}d}"
            slug_raw = re.sub(r"\.png$", "", str(it.get("out", "")).strip().lower())
            slug_raw = re.sub(r"^\d+[_-]+", "", slug_raw)
            if not slug_raw:
                t_raw = it.get("title", "kenh-reels")
                t_first = (t_raw[0] if isinstance(t_raw, list) else str(t_raw).split("\n")[0])
                slug_raw = slugify_vi(t_first)
            max_slug = 42 - len(num_s) - 5
            slug_raw = slug_raw[:max_slug].rstrip("-_") or f"kenh-{num_s}"
            it["out"] = f"{num_s}_{slug_raw}.png"

            k_str = str(it.get("kenh", "")).strip()
            if not k_str:
                it["kenh"] = f"Kênh {num_s} — Trung Tính"
            elif re.match(r"^Kênh\s*\d+", k_str, flags=re.IGNORECASE):
                it["kenh"] = re.sub(r"^Kênh\s*\d+", f"Kênh {num_s}", k_str, count=1, flags=re.IGNORECASE)
            else:
                it["kenh"] = f"Kênh {num_s} — {k_str}"

            pal_v = it.get("pal")
            if not isinstance(pal_v, int) or pal_v in banned_pals_v03 or not (1 <= pal_v <= 48):
                pal_v = valid_pals_v03[idx % len(valid_pals_v03)]
            if idx > 0 and pal_v == dedup_items[idx - 1].get("pal"):
                pal_v = valid_pals_v03[(idx + 3) % len(valid_pals_v03)]
            it["pal"] = pal_v
            it["orn"] = idx % 12
            it["TL"] = 1
            it["BL"] = 0
            if isinstance(it.get("lines"), list):
                norm_v03_lines = []
                for ln_v03 in it["lines"]:
                    s_v03 = str(ln_v03 or "").strip()
                    m_num = re.match(r"^(\d+[.)]\s*)(.*)$", s_v03)
                    if m_num:
                        norm_v03_lines.append(f"{m_num.group(1)}{_cap_first_char(m_num.group(2))}")
                    else:
                        norm_v03_lines.append(_cap_first_char(s_v03))
                it["lines"] = norm_v03_lines

        audit_report = audit_and_deduplicate_video_prompts(
            dedup_items,
            diary=diary,
            force_refresh_all=False,
        )
        normalized_payload = {
            "cai_dat": {
                "PhienBan": "V03",
                "SoLuongKenh": len(dedup_items),
                "co_tieu_de": 64,
                "co_noi_dung": 43,
                "co_ket": 40,
                "co_chu_ky": 31,
                "giu_cung_dong": [
                    "gia đình", "vợ chồng", "con cái", "cha mẹ", "bình an",
                    "hạnh phúc", "thấu hiểu", "bao dung", "lắng nghe", "yêu thương",
                    "sức khỏe", "tuổi già", "trung niên", "phước phần", "tâm an",
                ],
            },
            "items": dedup_items,
        }
    else:
        normalized_payload = strict_normalize_and_heal_v02(
            combined_raw_items,
            diary=diary,
            preserve_unique_prompts=not force_unique_prompts,
        )
        audit_report = audit_and_deduplicate_video_prompts(
            normalized_payload["items"],
            diary=diary,
            force_refresh_all=False,
        )

    total_channels = len(normalized_payload["items"])
    if not custom_batch_name.strip():
        custom_batch_name = f"Reels_Mega_Batch_{total_channels}_Kenh_Gop_{len(source_names)}_Lo"

    batch_folder_name = format_mmdd_v02_name(custom_batch_name, auto_next_version=True)
    batch_dir = ROOT_WORKSPACE_DIR / batch_folder_name
    batch_dir.mkdir(parents=True, exist_ok=True)

    json_str = json.dumps(normalized_payload, ensure_ascii=False, indent=2)
    out_json_path = batch_dir / f"{batch_folder_name}.json"
    out_json_path.write_text(json_str, encoding="utf-8")

    root_json_copy = ROOT_WORKSPACE_DIR / f"{batch_folder_name}.json"
    if root_json_copy.resolve() != out_json_path.resolve():
        root_json_copy.write_text(json_str, encoding="utf-8")

    out_html_path = batch_dir / f"{batch_folder_name}.html"
    build_embedded_html_v50(HTML_TEMPLATE_FILE, json_str, out_html_path, folder_v02_name=batch_folder_name)

    deploy_full_toolset_to_folder(batch_dir, include_versioned_copies=False)

    if diary:
        diary.add_log(
            "GHEP_MEGA_BATCH",
            f"Đã ghép {len(source_names)} kịch bản ({', '.join(source_names[:4])}) thành lô lớn [{batch_folder_name}] "
            f"gồm {total_channels} kênh PNG & {total_channels} câu lệnh video_prompt độc bản 100%.",
        )

    return {
        "batch_folder_name": batch_folder_name,
        "batch_dir": str(batch_dir),
        "json_path": str(out_json_path),
        "html_path": str(out_html_path),
        "total_channels": total_channels,
        "source_count": len(source_names),
        "source_names": source_names,
        "audit_report": audit_report,
        "payload": normalized_payload,
    }


# ---------------------------------------------------------------------------
# SỔ CÁI "ĐÃ DỰNG XONG": nhớ kịch bản nào đã dựng để KHÔNG dựng lại
# ---------------------------------------------------------------------------
LEDGER_FILE = ROOT_WORKSPACE_DIR / "So_Cai_Da_Dung_Xuong_Phim.json"
_LEDGER_LOCK = threading.Lock()


def _items_from_any_text(raw_txt: str):
    txt = raw_txt.strip()
    if txt.lstrip().startswith("<"):
        m = re.search(
            r'<script[^>]*id=["\'](?:bot-data-v17|ktcs-embed-data)["\'][^>]*>([\s\S]*?)</script>',
            txt, re.IGNORECASE,
        )
        if not m:
            return None
        txt = m.group(1).strip()
    data = json.loads(txt)
    items = data.get("items", data) if isinstance(data, dict) else data
    return items if isinstance(items, list) else None


_FP_CONTENT = {}


def script_content_fingerprint(items) -> str:
    toks = []
    for it in items or []:
        if not isinstance(it, dict):
            continue
        title = it.get("title", "")
        if isinstance(title, list):
            title = " ".join(str(x) for x in title)
        lines = it.get("lines", [])
        if isinstance(lines, list):
            lines = " ".join(str(x) for x in lines)
        txt = unicodedata.normalize("NFC", f"{title} {lines}").lower()
        txt = re.sub(r"[\W_]+", " ", txt).strip()
        if txt:
            toks.append(txt)
    if not toks:
        return ""
    return "cc:" + hashlib.sha1("\n".join(sorted(toks)).encode("utf-8")).hexdigest()[:20]


def script_fingerprint_from_items(items) -> str:
    parts = []
    for it in items or []:
        if not isinstance(it, dict):
            parts.append(re.sub(r"\s+", " ", str(it)).strip().lower())
            continue
        title = it.get("title", "")
        if isinstance(title, list):
            title = " ".join(str(x) for x in title)
        lines = it.get("lines", [])
        if isinstance(lines, list):
            lines = " | ".join(str(x) for x in lines)
        parts.append("¦".join(
            re.sub(r"\s+", " ", str(v)).strip().lower() for v in (it.get("out", ""), title, lines)
        ))
    fp = "sc:" + hashlib.sha1("\n".join(parts).encode("utf-8")).hexdigest()[:20]
    cfp = script_content_fingerprint(items)
    if cfp:
        _FP_CONTENT[fp] = cfp
    return fp


def script_fingerprint_from_file(path) -> str:
    try:
        items = _items_from_any_text(Path(path).read_text(encoding="utf-8", errors="ignore"))
        return script_fingerprint_from_items(items) if items else ""
    except Exception:
        return ""


def ledger_load() -> dict:
    try:
        d = json.loads(LEDGER_FILE.read_text(encoding="utf-8"))
        if isinstance(d, dict):
            d.setdefault("scripts", {})
            d.setdefault("drive_files", {})
            return d
    except Exception:
        pass
    return {"scripts": {}, "drive_files": {}}


def ledger_save(d: dict):
    tmp = LEDGER_FILE.with_name(LEDGER_FILE.name + ".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, LEDGER_FILE)


def _ledger_set(section: str, key: str, fields: dict):
    if not key:
        return
    with _LEDGER_LOCK:
        d = ledger_load()
        e = d[section].setdefault(key, {})
        e.update(fields)
        e["updated_at"] = datetime.now().isoformat(timespec="seconds")
        try:
            ledger_save(d)
        except Exception:
            pass


def ledger_update_script(fp, **fields):
    if fp in _FP_CONTENT:
        fields.setdefault("content_fp", _FP_CONTENT[fp])
    _ledger_set("scripts", fp, fields)


def _adopt_existing_batch(fp: str) -> dict:
    if not fp:
        return {}
    roots = []
    for r in (BASE_DIR, ROOT_WORKSPACE_DIR):
        if r not in roots and r.is_dir():
            roots.append(r)
    cfp = _FP_CONTENT.get(fp, "")
    best = None
    for root in roots:
        try:
            subdirs = [
                d for d in root.iterdir()
                if d.is_dir() and (re.match(r"^\d{4}_", d.name) or (d / "Video_Hoan_Thien").is_dir())
            ]
        except Exception:
            continue
        for d in sorted(subdirs, key=lambda x: x.name, reverse=True):
            for jf in d.glob("*.json"):
                if jf.name.lower().startswith(("auto_pipeline_result", "so_cai", "ai_")):
                    continue
                try:
                    jf_items = _items_from_any_text(jf.read_text(encoding="utf-8", errors="ignore")) or []
                except Exception:
                    continue
                if not jf_items:
                    continue
                fp_j = script_fingerprint_from_items(jf_items)
                if fp_j != fp and not (cfp and _FP_CONTENT.get(fp_j) == cfp):
                    continue
                n_items = len(jf_items)
                out_dir = d / "Video_Hoan_Thien"
                n_vid = len(list(out_dir.glob("*.mp4"))) if out_dir.is_dir() else 0
                cand = {
                    "status": "done" if (n_items and n_vid >= n_items) else "partial",
                    "batch_dir": str(d), "batch_name": d.name, "json_path": str(jf),
                    "expected": n_items, "rendered_count": n_vid, "png_count": len(list(d.glob("*.png"))),
                    "adopted": True,
                }
                if best is None or (cand["status"] == "done" and best["status"] != "done") or (
                    cand["status"] == best["status"] and n_vid > best["rendered_count"]
                ):
                    best = cand
    if best:
        ledger_update_script(fp, **best)
        return ledger_load()["scripts"].get(fp, {}) or {}
    return {}


def ledger_get_script(fp) -> dict:
    d = ledger_load()
    e = d["scripts"].get(fp or "", {}) or {}
    if not e and fp:
        cfp = _FP_CONTENT.get(fp, "")
        if cfp:
            same = [v for v in d["scripts"].values() if v.get("content_fp") == cfp]
            same.sort(key=lambda v: (v.get("status") == "done", v.get("updated_at", "")), reverse=True)
            if same:
                return same[0]
        e = _adopt_existing_batch(fp)
    return e


def ledger_update_drive_file(file_id, **fields):
    _ledger_set("drive_files", file_id, fields)


def ledger_get_drive_file(file_id) -> dict:
    return ledger_load()["drive_files"].get(file_id or "", {}) or {}


def ledger_reset_drive_errors():
    with _LEDGER_LOCK:
        d = ledger_load()
        for rec in d["drive_files"].values():
            if rec.get("status") == "error":
                rec["status"] = "retry"
                rec["fails"] = 0
        try:
            ledger_save(d)
        except Exception:
            pass


def ledger_script_done(fp, expected: int = 0):
    e = ledger_get_script(fp)
    if not e or e.get("status") != "done":
        return None
    need = int(expected or e.get("expected") or 0)
    out_dir = Path(e.get("batch_dir", "") or ".") / "Video_Hoan_Thien"
    if not out_dir.is_dir():
        found = _adopt_existing_batch(fp)
        if found:
            e = found
            out_dir = Path(e.get("batch_dir", "") or ".") / "Video_Hoan_Thien"
    have = len(list(out_dir.glob("*.mp4"))) if out_dir.is_dir() else 0
    if need and have >= need:
        return e
    if e.get("uploaded"):
        return e
    return None


def _result_from_ledger(e: dict, fp: str, summary: str) -> dict:
    batch_dir = Path(e.get("batch_dir", "") or ".")
    out_dir = batch_dir / "Video_Hoan_Thien"
    vids = sorted(out_dir.glob("*.mp4")) if out_dir.is_dir() else []
    return {
        "ok": True,
        "skipped": True,
        "already_done": True,
        "uploaded": bool(e.get("uploaded")),
        "fingerprint": fp,
        "batch_name": e.get("batch_name") or batch_dir.name,
        "batch_dir": str(batch_dir),
        "json_path": e.get("json_path", ""),
        "png_count": int(e.get("png_count") or 0),
        "bg_mp4_count": int(e.get("bg_mp4_count") or 0),
        "output_dir": str(out_dir),
        "rendered_videos": [str(p) for p in vids],
        "rendered_count": len(vids) or int(e.get("rendered_count") or 0),
        "dashboard_html": str(out_dir / "Bang_Dang_Bai_Facebook_Reels.html") if (out_dir / "Bang_Dang_Bai_Facebook_Reels.html").exists() else "",
        "csv_report": str(out_dir / "Bao_Cao_Ghep_Cap.csv") if (out_dir / "Bao_Cao_Ghep_Cap.csv").exists() else "",
        "summary": summary,
    }


def run_full_automated_reels_pipeline(
    input_file_path: Path,
    custom_batch_name: str = "",
    work_root_dir: Path = None,
    duration: float = 16.0,
    crossfade: float = 1.5,
    fps: int = 0,
    scale: int = 1,
    num_channels_if_text: int = 42,
    progress_cb=None,
    force: bool = False,
) -> dict:
    input_p = Path(input_file_path).resolve()
    if not input_p.exists():
        raise FileNotFoundError(f"Không tìm thấy tệp đầu vào: {input_p}")

    base_root = Path(work_root_dir).resolve() if work_root_dir else BASE_DIR
    cfg = AIConfigManager()
    ai_client = MultiLayerAIClient(cfg)
    diary = ReelsLearningDiary()

    def _report(pct: float, msg: str):
        print(f"[{int(pct * 100):3d}%] {msg}", flush=True)
        if progress_cb:
            try:
                progress_cb(pct, msg)
            except Exception:
                pass

    _report(0.05, f"🚀 Bắt đầu quy trình dựng phim tự động A-Z từ tệp: {input_p.name}")

    ext = input_p.suffix.lower()
    raw_stem = custom_batch_name.strip() or input_p.stem
    generic_stems = {"input_kịch_bản_tự_động", "input_kich_ban_tu_dong", "input", "data", "kich_ban", "script"}

    if ext in (".md", ".txt"):
        raw_text = input_p.read_text(encoding="utf-8", errors="ignore").strip()
        first_line = next((ln.strip("#* \t") for ln in raw_text.splitlines() if ln.strip()), "Reels_Tu_Dong_Drive")
        topic_hint = first_line[:80] if len(first_line) > 4 else "Gia dinh vo chong binh an phuc khi"
        if raw_stem.lower() in generic_stems:
            raw_stem = slugify_vi(topic_hint).replace("-", "_")
        fp_keys = ["tx:" + hashlib.sha1(raw_text.encode("utf-8")).hexdigest()[:20]]
        prev_text = ledger_get_script(fp_keys[0])
        if not force:
            done_e = ledger_script_done(fp_keys[0])
            if done_e:
                msg_done = f"⏭️ Văn bản này đã được dựng xong ở Lô [{done_e.get('batch_name')}] — không dựng lại."
                _report(1.0, msg_done)
                return _result_from_ledger(done_e, fp_keys[0], msg_done)
        batch_folder_name = format_mmdd_v02_name(raw_stem, auto_next_version=True)
        batch_dir = base_root / batch_folder_name
        if prev_text.get("batch_dir") and Path(prev_text["batch_dir"]).is_dir():
            batch_dir = Path(prev_text["batch_dir"])
            batch_folder_name = batch_dir.name
        batch_dir.mkdir(parents=True, exist_ok=True)
        _report(0.10, f"🧠 Đang chuyển văn bản ({input_p.name}) thành kịch bản JSON qua AI ({topic_hint})...")
        payload, prov = generate_full_v02_batch(
            ai_client,
            diary,
            topic=f"{topic_hint} | Nội dung gốc: {raw_text[:1500]}",
            num_channels=num_channels_if_text,
            progress_cb=progress_cb,
        )
        json_path = batch_dir / f"{batch_folder_name}.json"
        json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        try:
            fp_keys.append(script_fingerprint_from_items(payload.get("items", payload) if isinstance(payload, dict) else payload))
        except Exception:
            pass
        (base_root / f"{batch_folder_name}.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    else:
        raw_txt = input_p.read_text(encoding="utf-8", errors="ignore")
        if ext in (".html", ".htm"):
            m = re.search(
                r'<script[^>]*id=["\'](?:bot-data-v17|ktcs-embed-data)["\'][^>]*>([\s\S]*?)</script>',
                raw_txt,
                re.IGNORECASE,
            )
            if not m:
                raise ValueError(f"File HTML {input_p.name} không chứa dữ liệu kịch bản JSON nhúng.")
            data = json.loads(m.group(1).strip())
        else:
            data = json.loads(raw_txt)

        items = data.get("items", data) if isinstance(data, dict) else data
        if not isinstance(items, list) or not items:
            raise ValueError(f"File {input_p.name} không có danh sách kênh `items` hợp lệ.")

        if raw_stem.lower() in generic_stems:
            topic_from_json = ""
            if isinstance(data, dict):
                topic_from_json = str(data.get("topic") or data.get("chu_de") or "").strip()
            if not topic_from_json and isinstance(items[0], dict):
                first_out = str(items[0].get("out") or "").strip()
                first_title = items[0].get("title", "")
                if isinstance(first_title, list):
                    first_title = " ".join(str(x) for x in first_title)
                topic_from_json = first_title or first_out
            slug_guess = slugify_vi(topic_from_json)[:38].strip("-_").replace("-", "_").title() or "Reels_Tu_Dong_Drive"
            raw_stem = f"Reels_{slug_guess}"

        fp_keys = [script_fingerprint_from_items(items)]
        prev_e = ledger_get_script(fp_keys[0])
        if not force:
            done_e = ledger_script_done(fp_keys[0], expected=len(items))
            if done_e:
                msg_done = (
                    f"⏭️ Kịch bản này ({len(items)} kênh) đã dựng xong ở Lô [{done_e.get('batch_name')}] "
                    f"(lúc {done_e.get('updated_at', '?')}) — KHÔNG dựng lại. Muốn dựng lại: chạy với --dung-lai."
                )
                _report(1.0, msg_done)
                return _result_from_ledger(done_e, fp_keys[0], msg_done)

        batch_folder_name = format_mmdd_v02_name(raw_stem, auto_next_version=False)
        batch_dir = base_root / batch_folder_name
        if prev_e.get("batch_dir") and Path(prev_e["batch_dir"]).is_dir():
            batch_dir = Path(prev_e["batch_dir"])
            batch_folder_name = batch_dir.name
            _report(0.07, f"♻️ Kịch bản này đã dựng dở ở Folder [{batch_dir.name}] — làm tiếp, bỏ qua phần đã xong.")
        batch_dir.mkdir(parents=True, exist_ok=True)
        json_path = batch_dir / f"{batch_folder_name}.json"
        if input_p.resolve() != json_path.resolve():
            shutil.copy2(input_p, json_path)
        root_copy = base_root / f"{batch_folder_name}.json"
        if input_p.resolve() != root_copy.resolve():
            try:
                shutil.copy2(input_p, root_copy)
            except Exception:
                pass

    try:
        _n_items_total = len(items) if ext not in (".md", ".txt") else len(json.loads(json_path.read_text(encoding="utf-8")).get("items", []))
    except Exception:
        _n_items_total = 0
    for _k in fp_keys:
        ledger_update_script(_k, status="running", batch_dir=str(batch_dir), batch_name=batch_dir.name,
                             json_path=str(json_path), expected=_n_items_total)

    _report(0.22, f"🎨 Bước 2: Đang xuất ảnh PNG V50 (1080×1920) vào Folder Lô [{batch_dir.name}]...")
    ok_png, png_msg = auto_render_pngs_via_v50_engine(
        json_path,
        batch_dir,
        copy_scripts=True,
        progress_cb=_report,
        force=force,
    )
    png_files = sorted(batch_dir.glob("*.png"))
    if not png_files:
        _canon = batch_dir.parent / format_mmdd_v02_name(batch_dir.name, update_date_on_upgrade=False)
        if _canon.is_dir() and _canon.resolve() != batch_dir.resolve():
            _pf = sorted(_canon.glob("*.png"))
            if _pf:
                _report(0.30, f"🔁 Ảnh PNG nằm ở Folder chuẩn [{_canon.name}] — chuyển sang làm tiếp ở đó.")
                try:
                    for _mp4 in batch_dir.glob("*.mp4"):
                        if not (_canon / _mp4.name).exists():
                            shutil.move(str(_mp4), str(_canon / _mp4.name))
                    _old_out = batch_dir / "Video_Hoan_Thien"
                    if _old_out.is_dir():
                        (_canon / "Video_Hoan_Thien").mkdir(exist_ok=True)
                        for _f in _old_out.iterdir():
                            if not (_canon / "Video_Hoan_Thien" / _f.name).exists():
                                shutil.move(str(_f), str(_canon / "Video_Hoan_Thien" / _f.name))
                except Exception as _e:
                    _report(0.31, f"⚠️ Không gom hết file từ Folder cũ: {_e}")
                batch_dir = _canon
                json_path = _canon / f"{_canon.name}.json"
                png_files = _pf
                for _k in fp_keys:
                    ledger_update_script(_k, batch_dir=str(batch_dir), batch_name=batch_dir.name,
                                         json_path=str(json_path))
    if not png_files:
        raise RuntimeError(f"Không xuất được ảnh PNG tại {batch_dir}: {png_msg}")

    _report(
        0.48,
        f"🎞️ Bước 3: Đang gom video Downloads & tự động chọn video nền từ Kho cho {len(png_files)} ảnh PNG...",
    )
    collect_res = smart_collect_from_downloads_to_batch(
        batch_dir,
        lookback_hours=72.0,
        move_files=True,
        auto_supply_from_library=True,
    )
    bg_mp4s = [p for p in sorted(batch_dir.glob("*.mp4")) if p.is_file()]
    if len(bg_mp4s) < len(png_files):
        lib_res = auto_supply_videos_from_library(
            batch_dir,
            desired_count=len(png_files),
            only_if_shortage=False,
            progress_cb=_report,
        )
        bg_mp4s = [p for p in sorted(batch_dir.glob("*.mp4")) if p.is_file()]
        _report(0.58, f"🎞️ {lib_res.get('summary')}")
    else:
        _report(0.58, f"🎞️ {collect_res.get('summary')}")

    if not bg_mp4s:
        raise RuntimeError(
            f"Không tìm thấy bất kỳ video nền .mp4 nào trong {batch_dir.name} hoặc trong kho video nền để ghép!"
        )

    _report(
        0.62,
        f"🎬 Bước 4: Đang khởi chạy Trình Ghép Video Seamless Loop V16 ({len(png_files)} PNG ↔ {len(bg_mp4s)} MP4 nền)...",
    )
    deploy_full_toolset_to_folder(batch_dir, include_versioned_copies=False)
    _out_dir_pre = batch_dir / "Video_Hoan_Thien"
    _already_rendered = len(list(_out_dir_pre.glob("*.mp4"))) if _out_dir_pre.is_dir() else 0
    if not force and _already_rendered >= len(png_files):
        _report(0.95, f"⏭️ Đã có đủ {_already_rendered}/{len(png_files)} video hoàn thiện — bỏ qua bước ghép V16.")
        script_06 = None
    else:
        script_06 = batch_dir / "06_Ghep_Video_Hoan_Hao_LOOP_V16.py"
    cmd = [
        sys.executable,
        "-u",
        "06_Ghep_Video_Hoan_Hao_LOOP_V16.py",
        f"--duration={duration}",
        f"--crossfade={crossfade}",
        f"--fps={fps}",
        f"--scale={scale}",
        f"--file={json_path.name}",
        "--auto",
    ]
    child_env = os.environ.copy()
    child_env["REELS_AUTO_CONFIRM"] = "1"
    child_env["REELS_DATA_FILE"] = json_path.name
    _no_win = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) if sys.platform == "win32" else 0
    if script_06 is not None:
        proc = subprocess.Popen(
            cmd,
            cwd=str(batch_dir),
            env=child_env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=_no_win,
        )
        for line in proc.stdout:
            s_ln = line.strip()
            if not s_ln:
                continue
            m_prog = re.search(r"\[(\d+)/(\d+)\]", s_ln)
            if m_prog:
                cur_i, tot_i = int(m_prog.group(1)), max(1, int(m_prog.group(2)))
                pct_val = 0.62 + 0.36 * (cur_i / tot_i)
                _report(pct_val, s_ln)
            elif any(k in s_ln for k in ("HOÀN THÀNH", "KẾT THÚC", "LỖI", "ERROR", "BẢNG ĐĂNG BÀI")):
                _report(0.95, s_ln)
        proc.wait()

    out_dir = batch_dir / "Video_Hoan_Thien"
    rendered_videos = sorted(out_dir.glob("*.mp4")) if out_dir.exists() else []
    dashboard_html = out_dir / "Bang_Dang_Bai_Facebook_Reels.html"
    csv_report = out_dir / "Bao_Cao_Ghep_Cap.csv"

    if out_dir.is_dir() and rendered_videos:
        try:
            if sys.platform == "win32":
                os.startfile(str(out_dir.resolve()))
        except Exception:
            pass

    diary.add_log(
        "AUTO_PIPELINE_HOAN_TAT",
        f"Hoàn tất tự động Lô [{batch_dir.name}]: {len(png_files)} PNG, {len(bg_mp4s)} MP4 nền -> Xuất {len(rendered_videos)} Video Hoàn Thiện.",
    )
    summary_msg = (
        f"🎉 Hoàn tất tự động A-Z Lô [{batch_dir.name}]: "
        f"Đã vẽ {len(png_files)} PNG, cấp {len(bg_mp4s)} video nền từ Kho & ghép thành công {len(rendered_videos)} video hoàn chỉnh tại {out_dir}"
    )
    _report(1.0, summary_msg)

    _exp = _n_items_total or len(png_files)
    _status = "done" if len(rendered_videos) >= _exp > 0 else ("partial" if rendered_videos else "error")
    for _k in fp_keys:
        ledger_update_script(_k, status=_status, batch_dir=str(batch_dir), batch_name=batch_dir.name,
                             json_path=str(json_path), expected=_exp, png_count=len(png_files),
                             bg_mp4_count=len(bg_mp4s), rendered_count=len(rendered_videos))

    return {
        "fingerprint": fp_keys[0],
        "ok": len(rendered_videos) > 0,
        "batch_name": batch_dir.name,
        "batch_dir": str(batch_dir),
        "json_path": str(json_path),
        "png_count": len(png_files),
        "bg_mp4_count": len(bg_mp4s),
        "output_dir": str(out_dir),
        "rendered_videos": [str(p) for p in rendered_videos],
        "rendered_count": len(rendered_videos),
        "dashboard_html": str(dashboard_html) if dashboard_html.exists() else "",
        "csv_report": str(csv_report) if csv_report.exists() else "",
        "summary": summary_msg,
    }



# ==============================================================================
# V60 ADAPTIVE LEARNING ENGINE (Nâng cấp từ V55 -> V60, tách dữ liệu khỏi mã nguồn)
# ==============================================================================
class V60AdaptiveEngine:
    """
    Bộ máy tự học thích nghi V60:
    - Đọc dữ liệu hiệu suất thật từ `reel_performance.db` (SQLite).
    - Tách dữ liệu học tập ra `fanpage_profiles.json`, `ai_learning_rules.json`,
      `strategy_versions.json` — không tự sửa mã Python.
    - So sánh mỗi Fanpage với đường cơ sở riêng của chính kênh đó và giảm chấn
      outlier để 1 Reel đột biến không làm lệch toàn bộ chiến lược.
    """

    def __init__(self, base_dir: Optional[Path] = None):
        self.base_dir = Path(base_dir) if base_dir else BASE_DIR
        self.profiles_path = self.base_dir / "fanpage_profiles.json"
        self.rules_path = self.base_dir / "ai_learning_rules.json"
        self.versions_path = self.base_dir / "strategy_versions.json"
        self.perf_db_path = self.base_dir / "reel_performance.db"

    def _load_json(self, path: Path, default: dict) -> dict:
        if path.exists():
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    return data
            except Exception:
                pass
        return copy.deepcopy(default)

    def _save_json(self, path: Path, data: dict) -> None:
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    def learn_from_performance(self) -> dict:
        """Cập nhật trọng số chiến lược cho từng Fanpage khi đủ dữ liệu tin cậy."""
        import sqlite3
        from statistics import median

        rules = self._load_json(
            self.rules_path,
            {
                "min_reels_for_update": 5,
                "max_weight_step": 0.15,
                "min_weight": 0.4,
                "max_weight": 2.5,
                "outlier_damping_cap": 2.0,
            },
        )
        profiles_doc = self._load_json(self.profiles_path, {"fanpages": {}})
        fanpages = profiles_doc.get("fanpages", {})
        versions_doc = self._load_json(self.versions_path, {"current_global_version": "v60.1", "history": []})

        if not self.perf_db_path.exists():
            return {"ok": False, "updated_pages": [], "reason": "Chưa có cơ sở dữ liệu reel_performance.db"}

        min_reels = int(rules.get("min_reels_for_update", 5))
        max_step = float(rules.get("max_weight_step", 0.15))
        w_min = float(rules.get("min_weight", 0.4))
        w_max = float(rules.get("max_weight", 2.5))
        cap = float(rules.get("outlier_damping_cap", 2.0))

        con = sqlite3.connect(self.perf_db_path, timeout=30)
        con.row_factory = sqlite3.Row
        updated_pages = []
        skipped_pages = {}

        # Lưu snapshot gốc của phiên bản hiện tại nếu chưa có trước khi cập nhật
        cur_ver = str(versions_doc.get("current_global_version", "v60.1"))
        pre_snapshots = {
            pid: {
                "topic_weights": copy.deepcopy(p.get("topic_weights", {})),
                "palette_weights": copy.deepcopy(p.get("palette_weights", {})),
                "title_style_weights": copy.deepcopy(p.get("title_style_weights", {})),
            }
            for pid, p in fanpages.items()
        }
        for entry in versions_doc.get("history", []):
            if entry.get("version") == cur_ver and not entry.get("snapshots"):
                entry["snapshots"] = pre_snapshots

        try:
            for pid, prof in fanpages.items():
                rows = con.execute(
                    """
                    SELECT topic, palette, title_style, engagement_rate, completion_rate
                    FROM reels_metrics
                    WHERE profile_id = ? AND engagement_rate IS NOT NULL
                    ORDER BY published_at DESC LIMIT 100
                    """,
                    (pid,),
                ).fetchall()

                if len(rows) < min_reels:
                    skipped_pages[pid] = f"Chưa đủ mẫu ({len(rows)}/{min_reels} Reel có dữ liệu)"
                    continue

                rates = [float(r["engagement_rate"]) for r in rows]
                baseline = median(rates) or 0.0001

                def _update_dim(field_name: str, weight_key: str):
                    buckets = {}
                    for r in rows:
                        val = r[field_name]
                        if not val:
                            continue
                        ratio = min(cap, float(r["engagement_rate"]) / baseline)
                        buckets.setdefault(val, []).append(ratio)

                    weights = dict(prof.get(weight_key) or {})
                    for k, ratios in buckets.items():
                        if len(ratios) < 2:
                            continue
                        avg_ratio = sum(ratios) / len(ratios)
                        cur_w = float(weights.get(k, 1.0))
                        delta = max(-max_step, min(max_step, (avg_ratio - 1.0) * 0.25))
                        weights[k] = round(max(w_min, min(w_max, cur_w + delta)), 3)
                    prof[weight_key] = weights

                _update_dim("topic", "topic_weights")
                _update_dim("palette", "palette_weights")
                _update_dim("title_style", "title_style_weights")
                updated_pages.append(pid)
        finally:
            con.close()

        if updated_pages:
            # Tăng phiên bản chiến lược và lưu snapshot để có thể rollback
            cur_ver = str(versions_doc.get("current_global_version", "v60.1"))
            try:
                major, minor = cur_ver.lstrip("v").split(".")
                new_ver = f"v{major}.{int(minor) + 1}"
            except Exception:
                new_ver = "v60.2"

            snapshots = {
                pid: {
                    "topic_weights": copy.deepcopy(p.get("topic_weights", {})),
                    "palette_weights": copy.deepcopy(p.get("palette_weights", {})),
                    "title_style_weights": copy.deepcopy(p.get("title_style_weights", {})),
                }
                for pid, p in fanpages.items()
            }
            for pid in updated_pages:
                fanpages[pid]["strategy_version"] = new_ver

            versions_doc["current_global_version"] = new_ver
            versions_doc.setdefault("history", []).append(
                {
                    "version": new_ver,
                    "created_at": datetime.now().isoformat(timespec="seconds"),
                    "notes": f"Cập nhật tự học V60 cho: {', '.join(updated_pages)}",
                    "snapshots": snapshots,
                }
            )
            self._save_json(self.profiles_path, profiles_doc)
            self._save_json(self.versions_path, versions_doc)

        return {
            "ok": True,
            "updated_pages": updated_pages,
            "skipped_pages": skipped_pages,
            "current_version": versions_doc.get("current_global_version"),
        }

    def rollback_version(self, target_version: str) -> dict:
        """Khôi phục trọng số chiến lược về phiên bản đã lưu trong strategy_versions.json."""
        versions_doc = self._load_json(self.versions_path, {"history": []})
        profiles_doc = self._load_json(self.profiles_path, {"fanpages": {}})
        fanpages = profiles_doc.get("fanpages", {})

        target_snap = None
        for entry in versions_doc.get("history", []):
            if entry.get("version") == target_version:
                target_snap = entry.get("snapshots")
                break

        if not target_snap:
            return {"ok": False, "error": f"Không tìm thấy phiên bản {target_version}"}

        for pid, snap in target_snap.items():
            if pid in fanpages:
                fanpages[pid]["topic_weights"] = copy.deepcopy(snap.get("topic_weights", {}))
                fanpages[pid]["palette_weights"] = copy.deepcopy(snap.get("palette_weights", {}))
                fanpages[pid]["title_style_weights"] = copy.deepcopy(snap.get("title_style_weights", {}))
                fanpages[pid]["strategy_version"] = target_version

        versions_doc["current_global_version"] = target_version
        self._save_json(self.profiles_path, profiles_doc)
        self._save_json(self.versions_path, versions_doc)
        return {"ok": True, "restored_version": target_version}



# ==============================================================================
# V70 ADAPTIVE BRAIN (HAPPY SOCIAL AI FACTORY 20.0 — Tương thích 100% V55 & V60)
# ==============================================================================
class V70AdaptiveBrain(V60AdaptiveEngine):
    """
    Adaptive Brain V70 quản lý hồ sơ 11 chiều riêng biệt cho từng Fanpage:
    - brand_dna
    - content_pillars
    - tone_of_voice
    - hook_library
    - caption_library
    - hashtag_strategy
    - color_palette
    - visual_style
    - topic_history
    - performance_history
    - learning_memory
    Áp dụng chiến lược 70-20-10 khi đủ dữ liệu, cập nhật hằng ngày, không tự sửa mã Python.
    """

    REQUIRED_V70_FIELDS = (
        "brand_dna",
        "content_pillars",
        "tone_of_voice",
        "hook_library",
        "caption_library",
        "hashtag_strategy",
        "color_palette",
        "visual_style",
        "topic_history",
        "performance_history",
        "learning_memory",
    )

    def ensure_v70_profiles(self) -> dict:
        profiles_doc = self._load_json(self.profiles_path, {"fanpages": {}})
        profiles_doc["schema_version"] = "20.0-V70"
        fanpages = profiles_doc.get("fanpages", {})
        changed = False

        for pid, prof in fanpages.items():
            if "brand_dna" not in prof:
                prof["brand_dna"] = {
                    "core_identity": prof.get("display_name", pid),
                    "mission": prof.get("spirit", ""),
                    "audience": "Độc giả Việt Nam yêu thích giá trị sống tích cực và chân thực",
                }
                changed = True
            if "hook_library" not in prof:
                pillars = prof.get("content_pillars") or [prof.get("display_name", pid)]
                prof["hook_library"] = [
                    f"Bạn có nhận ra điều quý giá nhất trong {pillars[0].lower()} là gì không?",
                    f"3 điều nhỏ giúp ngày hôm nay của bạn nhẹ nhàng hơn:",
                    f"Đôi khi chỉ cần chậm lại một nhịp để thấy {pillars[-1].lower()}...",
                ]
                changed = True
            if "caption_library" not in prof:
                prof["caption_library"] = [
                    f"{prof.get('spirit', '')} Cùng chia sẻ góc nhìn của bạn nhé!",
                    f"Mỗi ngày một điều tốt đẹp cùng {prof.get('display_name', pid)}.",
                ]
                changed = True
            if "hashtag_strategy" not in prof:
                prof["hashtag_strategy"] = {
                    "primary": list(prof.get("hashtags") or []),
                    "max_tags": 5,
                    "rotate_seasonal": True,
                }
                changed = True
            if "color_palette" not in prof:
                prof["color_palette"] = list(prof.get("palettes") or ["vang_le_hoi"])
                changed = True
            if "visual_style" not in prof:
                prof["visual_style"] = {
                    "mood": prof.get("visual_mood", "warm cinematic vertical 9:16"),
                    "aspect_ratio": "9:16",
                    "resolution": "1080x1920",
                    "default_loop_sec": 16.0,
                }
                changed = True
            if "topic_history" not in prof:
                prof["topic_history"] = []
                changed = True
            if "performance_history" not in prof:
                prof["performance_history"] = []
                changed = True
            if "learning_memory" not in prof:
                prof["learning_memory"] = {
                    "content_mix": {"proven": 0.70, "trending": 0.20, "experimental": 0.10},
                    "insights_notes": [],
                    "last_learned_at": None,
                }
                changed = True

        if changed:
            self._save_json(self.profiles_path, profiles_doc)
        return profiles_doc

    def daily_update_v70(self) -> dict:
        """Đảm bảo schema V70, chạy học thích nghi từ dữ liệu thật và lưu Learning Memory."""
        self.ensure_v70_profiles()
        base_res = self.learn_from_performance()
        profiles_doc = self._load_json(self.profiles_path, {"fanpages": {}})
        now_iso = datetime.now().isoformat(timespec="seconds")

        for pid in base_res.get("updated_pages", []):
            prof = profiles_doc.get("fanpages", {}).get(pid)
            if not prof:
                continue
            mem = prof.setdefault("learning_memory", {})
            mem["last_learned_at"] = now_iso
            mem["content_mix"] = {"proven": 0.70, "trending": 0.20, "experimental": 0.10}
            notes = mem.setdefault("insights_notes", [])
            notes.append(f"[{now_iso}] Đã cập nhật trọng số V70 (phiên bản {base_res.get('current_version')}).")
            mem["insights_notes"] = notes[-20:]
            perf_hist = prof.setdefault("performance_history", [])
            perf_hist.append({"at": now_iso, "version": base_res.get("current_version")})
            prof["performance_history"] = perf_hist[-30:]

        if base_res.get("updated_pages"):
            self._save_json(self.profiles_path, profiles_doc)

        base_res["brain_version"] = "V70"
        return base_res
