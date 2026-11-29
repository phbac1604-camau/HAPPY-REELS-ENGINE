# -*- coding: utf-8 -*-
"""
====================================================================================
🎬 REELS AI STUDIO PRO V51 — TRUNG TÂM SẢN XUẤT FACEBOOK REELS TỰ ĐỘNG TOÀN DIỆN V03
====================================================================================
Giao diện CustomTkinter Tích Hợp Trọn Bộ 5 Bước + AI Tự Săn Chủ Đề + Nhật Ký Học Tập:
  - Bước 1: AI (Gemini + DeepSeek + Kho Nội Tại) tự săn chủ đề & soạn JSON V03 (tùy chọn gõ số kênh tự do)
  - Bước 2: Xuất tự động ảnh PNG V50 (1080×1920) + tạo thư mục lô mới (chống vẽ lại 0s, zero freeze 85%)
  - Bước 3: Auto Google Flow V20 đẩy câu lệnh tạo video nền + Chọn Folder lọc MP4 theo Chủ đề & Số kênh
  - Bước 4: Ghép Video Hoàn Hảo LOOP 16s V16 + Tự động mở Folder Video Hoàn Thiện + Bảng Đăng Bài
  - Bước 5: Nhật Ký AI Tự Học Đa Kênh (Ghi nhận kênh tương tác tốt để tối ưu lô tiếp theo)

  SỐ LƯỢNG KÊNH (V52 — sửa 2026-11-17):
  - Số kênh KHÔNG còn fix cứng 42. Ô ComboBox ở Bước 1 là nguồn chọn duy nhất:
    chọn sẵn 1 / 5 / 10 / 21 / 42... hoặc gõ số bất kỳ 1-1000 rồi Enter.
  - Mọi bước sau đều lấy đúng số đó làm chuẩn: JSON chỉ chứa đúng N items,
    PNG chỉ vẽ đúng N ảnh, Flow/MP4 chỉ lấy đúng N video, ghép chỉ ra đúng N video.
  - Chốt chặn nằm ở Studio (file này), không trông chờ brain: payload AI trả thừa
    sẽ bị cắt còn đúng N trước khi ghi file; PNG/MP4/video hoàn thiện thừa từ lô cũ
    (vd: lô trước 42, lô này chọn 5) sẽ bị xóa trước khi chạy bước tiếp theo.
  - Nếu AI trả thiếu (vd: chỉ được 4/5), Studio KHÔNG tự chế thêm bài trùng để đủ
    số — chỉ làm đúng số bài thật có và báo rõ trong nhật ký.

  PRESET NHÓM KÊNH (V53 — thêm 2026-11-17):
  - ComboBox "🎭 Preset Nhóm Kênh" ở Bước 1: Điều May Mắn, Bứt Phá,
    Vững Tin Vượt Lên Chính Mình, Thiên Nhiên Tĩnh Lặng, Sống Thuận Nhịp,
    Điều Tuyệt Vời. Mỗi preset gắn 1 Fanpage (sửa bằng nút "✏️ Đổi tên
    Fanpage", lưu vào ai_studio_config.json), 1 tinh thần nội dung, 1 bảng
    màu ưu tiên (chỉ tên màu brain hiểu) và 1 bộ hashtag riêng.
  - AI nhận tinh thần/màu/hashtag qua topic gửi đi; Studio gán lại sau khi
    brain trả về (vì brain ghi đè palette và caption nào cũng gắn bộ hashtag
    chung #CoNhanDay...): palette từng bài xoay theo bảng màu ưu tiên,
    hashtag cuối caption thay bằng bộ riêng, cai_dat/nhom_kenh ghi Fanpage.
====================================================================================
"""

import os
import re
import sys
import csv
import json
import time
import shutil
import threading
import subprocess
import webbrowser
import unicodedata
from pathlib import Path
from datetime import datetime
import tkinter as tk
from tkinter import filedialog, messagebox

try:
    import customtkinter as ctk
    from PIL import Image
except ImportError as e:
    print("❌ LỖI: BẠN CHƯA CÀI ĐẶT ĐỦ THƯ VIỆN!")
    print(f"   Thieu thu vien: {getattr(e, 'name', None) or e}")
    print("👉 Hãy mở CMD và gõ lệnh sau rồi Enter:")
    print("   pip install customtkinter Pillow")
    try:
        input("\nNhấn Enter để thoát...")
    except EOFError:
        pass
    sys.exit(1)

import ai_reels_brain as brain

# Đảm bảo hiển thị tiếng Việt chuẩn UTF-8 trên Windows
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

# Thư viện điều khiển bàn phím/chuột cho Bước 3 (Google Flow V20)
try:
    import pyperclip
    import pyautogui
    import keyboard
    import uiautomation as auto
    pyautogui.FAILSAFE = True
    FLOW_LIBS_OK = True
except Exception:
    FLOW_LIBS_OK = False

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")

BASE_DIR = Path(__file__).resolve().parent


class ReelsAIStudioApp(ctk.CTk):
    # --- SỐ LƯỢNG KÊNH: nguồn sự thật duy nhất cho toàn bộ 5 bước ---
    # ComboBox ở Bước 1 cho chọn/gõ; mọi bước khác chỉ đọc qua get_num_channels()
    # hoặc get_effective_num_channels() (độ dài thật của JSON đang chọn).
    DEFAULT_NUM_CHANNELS = 42
    MIN_NUM_CHANNELS = 1
    MAX_NUM_CHANNELS = 1000
    CHANNEL_CHOICES = ["1", "5", "9", "10", "15", "21", "30", "42", "60", "84", "100"]

    # --- PRESET NHÓM KÊNH (V53 — thêm 2026-11-17) ---
    # Mỗi preset = 1 nhóm kênh gắn với 1 Fanpage thật của Pham, có tinh thần
    # nội dung + bảng màu ưu tiên + bộ hashtag RIÊNG (không preset nào trùng
    # hashtag với preset khác). Tên Fanpage thật KHÔNG có trong file/bộ nhớ
    # cũ nên `fanpage` ở đây mặc định là tên preset — Pham sửa 1 lần bằng nút
    # "✏️ Đổi tên Fanpage" ở Bước 1, tên đó được lưu vào ai_studio_config.json
    # (mục channel_preset_fanpages) và dùng cho mọi lô sau.
    # Bảng màu CHỈ dùng tên có trong brain.ALL_VALID_PALETTES (do_kinh_dien,
    # vang_ruc...), vì brain.strict_normalize_and_heal_v02 ghi đè palette và
    # engine V50 chỉ hiểu các tên đó.
    CHANNEL_PRESETS = [
        {
            "id": "dieu-may-man",
            "name": "Điều May Mắn",
            "fanpage": "Điều May Mắn",
            "spirit": "Cổ nhân dạy cách giữ lộc, giữ hòa khí trong nhà dịp cuối năm; giọng ấm, tin cậy, hướng về gia đạo bình an. (Nhóm tương tác cao nhất trong nhật ký: Cổ nhân dạy & Giữ lộc cuối năm, 96 điểm.)",
            "topic_hint": "Cổ nhân dạy giữ lộc cuối năm, nhà ấm êm đón may mắn",
            "palettes": ["vang_ruc", "do_kinh_dien", "vang_le_hoi", "ngoc_luc_bao", "vang_sampanh"],
            "hashtags": ["#DieuMayMan", "#GiuLocCuoiNam", "#PhucKhiDayNha", "#MayManBinhAn"],
            "visual_mood": "warm golden lantern light, festive lucky atmosphere",
        },
        {
            "id": "but-pha",
            "name": "Bứt Phá",
            "fanpage": "Bứt Phá",
            "spirit": "Thúc giục hành động ngay hôm nay, vượt qua trì hoãn và nỗi sợ; giọng mạnh mẽ, truyền lửa, mỗi bài kết bằng một việc nhỏ làm được ngay.",
            "topic_hint": "Bứt phá khỏi trì hoãn, hành động ngay hôm nay để đổi đời",
            "palettes": ["cam_lua", "xanh_neon", "cam_gach_sang", "vang_chanh", "do_ruou_vang"],
            "hashtags": ["#ButPha", "#ButPhaVuotLen", "#DamButPha", "#TienLenMoiNgay"],
            "visual_mood": "dynamic sunrise energy, bold forward motion",
        },
        {
            "id": "vung-tin-vuot-len-chinh-minh",
            "name": "Vững Tin Vượt Lên Chính Mình",
            "fanpage": "Vững Tin Vượt Lên Chính Mình",
            "spirit": "Niềm tin bền bỉ sau tuổi 40: ngã rồi đứng dậy, không so đo hơn thua; giọng điềm tĩnh, khích lệ, chạm vào nghị lực của người xem.",
            "topic_hint": "Vững tin vượt lên chính mình sau tuổi 40",
            "palettes": ["xanh_duong_dien", "trang_thep", "xanh_co_vit", "vang_sampanh", "bac_anh_tram"],
            "hashtags": ["#VungTin", "#VuotLenChinhMinh", "#NiemTinBenBi", "#DungBuocTiep"],
            "visual_mood": "steady mountain sunrise, calm determined atmosphere",
        },
        {
            "id": "thien-nhien-tinh-lang",
            "name": "Thiên Nhiên Tĩnh Lặng",
            "fanpage": "Thiên Nhiên Tĩnh Lặng",
            "spirit": "Tĩnh lặng giữa thiên nhiên — trà, mưa, sen, hoàng hôn; giọng chậm, nhẹ, giúp người xem thở chậm lại và tĩnh tâm.",
            "topic_hint": "Thiên nhiên tĩnh lặng: trà, mưa, sen và một tâm an",
            "palettes": ["xanh_reu_rung", "oai_huong", "ngoc_bich_neon", "xanh_dem_bien", "bac_ha_sang"],
            "hashtags": ["#ThienNhienTinhLang", "#AnNhien", "#TinhTam", "#SongCham"],
            "visual_mood": "still lotus pond, morning mist, serene nature",
        },
        {
            "id": "song-thuan-nhip",
            "name": "Sống Thuận Nhịp",
            "fanpage": "Sống Thuận Nhịp",
            "spirit": "Sống thuận theo nhịp tự nhiên của thân và tâm sau tuổi 40: ăn, ngủ, thở, dưỡng thân; giọng đời thường, thực tế, việc nào cũng làm được ngay.",
            "topic_hint": "Sống thuận nhịp: dưỡng thân, dưỡng tâm mỗi ngày sau tuổi 40",
            "palettes": ["xanh_la_may", "hoang_hon", "xanh_ngoc_neon", "hong_phan_dem", "vang_kem_sang"],
            "hashtags": ["#SongThuanNhip", "#SongChamRai", "#CanBang", "#SongKhoeSau40"],
            "visual_mood": "slow morning rhythm, warm tea steam, peaceful home",
        },
        {
            "id": "dieu-tuyet-voi",
            "name": "Điều Tuyệt Vời",
            "fanpage": "Điều Tuyệt Vời",
            "spirit": "Biết ơn những điều tuyệt vời giản dị quanh mình — bữa cơm, cha mẹ, bạn đời; giọng ấm áp, chạm cảm xúc gia đình, kết bằng lời nhắn gửi người thân.",
            "topic_hint": "Điều tuyệt vời giản dị quanh ta: biết ơn cha mẹ, gia đình",
            "palettes": ["hong_neon", "vang_le_hoi", "hong_dao", "lilac_sang", "phan_hong_sang"],
            "hashtags": ["#DieuTuyetVoi", "#BietOnMoiNgay", "#YeuThuong", "#HanhPhucGianDon"],
            "visual_mood": "warm family dinner light, golden heartfelt glow",
        },
    ]
    PRESET_NONE_LABEL = "— Không dùng preset (mặc định chung) —"

    # Bảng màu chủ đạo rực rỡ cho 5 Bước trên Sidebar
    STEP_COLORS = [
        ("#e67e22", "#d35400"),  # Bước 1: Cam Hổ Phách (AI Săn Chủ Đề & JSON)
        ("#00b894", "#00997a"),  # Bước 2: Xanh Ngọc Lục Bảo (Xuất 42 PNG V50)
        ("#6c5ce7", "#5849c4"),  # Bước 3: Tím Hoàng Gia (Auto Google Flow V20)
        ("#0984e3", "#0769b5"),  # Bước 4: Xanh Dương Điện Tử (Ghép Video Loop V16)
        ("#e84393", "#c2185b"),  # Bước 5: Hồng Ngọc (Nhật Ký AI & Cài Đặt API Key)
        ("#1877f2", "#0f5bb5"),  # Bước 6: Autopilot 10.0 (Điều hành 6 Fanpage)
    ]

    # Từ điển ánh xạ thị giác song ngữ Việt - Anh phục vụ lọc video theo Chủ đề & Kịch bản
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

    def __init__(self):
        super().__init__()
        self.title("🎬 REELS AI STUDIO PRO V51 — Hệ Thống Sản Xuất & Tự Học Tối Ưu Đa Kênh Reels (V03 SIÊU CẤP)")

        # Khởi tạo bộ não AI & Nhật ký học tập
        self.cfg = brain.AIConfigManager()
        # [BẢN VÁ LỖI AN TOÀN]: Ép kiểu dữ liệu để tránh lỗi 'str' object has no attribute 'get'
        if isinstance(self.cfg.data, str):
            try:
                self.cfg.data = json.loads(self.cfg.data)
            except Exception:
                self.cfg.data = {}
        if not isinstance(self.cfg.data, dict):
            self.cfg.data = {}

        self.ai_client = brain.MultiLayerAIClient(self.cfg)
        self.diary = brain.ReelsLearningDiary()

        # Số kênh đã lưu lần trước (ai_studio_config.json -> "num_channels").
        # Đọc trước khi dựng giao diện để ComboBox mở lên đúng số lần trước đã chọn.
        try:
            _saved_n = int(re.sub(r"[^\d]", "", str(self.cfg.data.get("num_channels", self.DEFAULT_NUM_CHANNELS))))
        except Exception:
            _saved_n = self.DEFAULT_NUM_CHANNELS
        self.saved_num_channels = max(self.MIN_NUM_CHANNELS, min(self.MAX_NUM_CHANNELS, _saved_n or self.DEFAULT_NUM_CHANNELS))
        # Số kênh thật sự đang làm việc (sau khi cắt đúng N ở Bước 1). Khởi đầu = số đã lưu.
        self.effective_num_channels = self.saved_num_channels

        # Preset nhóm kênh đã chọn lần trước ("" = không dùng preset, giữ hành
        # vi cũ) + tên Fanpage thật Pham đã sửa cho từng preset (nếu có).
        self.saved_preset_id = str(self.cfg.data.get("channel_preset", "") or "")
        if self.saved_preset_id not in {p["id"] for p in self.CHANNEL_PRESETS}:
            self.saved_preset_id = ""
        _saved_pages = self.cfg.data.get("channel_preset_fanpages", {})
        if isinstance(_saved_pages, dict):
            for _p in self.CHANNEL_PRESETS:
                _v = str(_saved_pages.get(_p["id"], "") or "").strip()
                if _v:
                    _p["fanpage"] = _v

        # Áp dụng kích thước giao diện & độ phóng đại cỡ chữ đã lưu
        saved_scale = self.cfg.data.get("ui_scale", "100% (Rõ đẹp)")
        self._apply_ui_scale_str(saved_scale, save=False)

        saved_geom = self.cfg.data.get("window_size_preset", "1520×900 (Rộng rãi)")
        self.minsize(1120, 680)
        self.resizable(True, True)


        # Trạng thái hiện tại của quy trình
        self.current_json_path = self._find_latest_json()
        self.current_batch_dir = self._find_default_batch_dir()
        try:
            brain.deploy_full_toolset_to_folder(BASE_DIR, include_versioned_copies=False)
            if self.current_batch_dir.exists():
                brain.deploy_full_toolset_to_folder(self.current_batch_dir, include_versioned_copies=False)
        except Exception:
            pass
        self.discovered_topics = []
        self.flow_running = False
        self.flow_stop_event = threading.Event()
        self.preview_ctk_image = None
        self.show_api_keys = False
        self.step_log_expanded = True

        self._build_layout()
        self._apply_window_size_preset(saved_geom, save=False)
        # Đồng bộ ComboBox theo JSON đang mở lúc khởi động (nếu có), rồi cập
        # nhật toàn bộ nhãn "42" theo số kênh thật sự.
        try:
            if self._count_json_items(self.current_json_path) > 0:
                self._sync_num_channels_from_json(self.current_json_path, log_it=False)
            else:
                self._apply_num_channels_to_ui()
        except Exception:
            pass
        self._refresh_global_status()
        self._load_json_into_step1_preview(self.current_json_path)
        self._refresh_step2_info()
        self._refresh_step3_prompts()
        self._refresh_step4_folder_stats()
        self._refresh_step5_diary_ui()
        self._append_step_log("🚀 Khởi động REELS AI STUDIO PRO V51 (V03 SIÊU CẤP) thành công! Sẵn sàng thực thi 5 bước.", "ok")

    def _find_latest_json(self) -> Path:
        mmdd_jsons = sorted(BASE_DIR.glob("[0-1][0-9][0-3][0-9]_*_V[0-9][0-9]*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
        if mmdd_jsons:
            return mmdd_jsons[0]
        auto_in = BASE_DIR / "input_kịch_bản_tự_động.json"
        if auto_in.exists():
            return auto_in
        v3 = BASE_DIR / "reels_42_kenh_cuoi_nam_2026_v3_SieuHook.json"
        if v3.exists():
            return v3
        skip_names = {
            "ai_reels_learning_diary.json",
            "ai_nhat_ky_hoc_tap.json",
            "ai_studio_config.json",
            "ai_kho_video_nen_index.json",
            "token.json",
            "credentials.json",
            "auto_pipeline_result.json",
        }
        jsons = sorted(BASE_DIR.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
        jsons = [j for j in jsons if j.name.lower() not in skip_names]
        return jsons[0] if jsons else v3

    def _find_default_batch_dir(self) -> Path:
        exact_dir = BASE_DIR / self.current_json_path.stem
        if exact_dir.exists() and exact_dir.is_dir():
            return exact_dir
        unified_name = brain.format_mmdd_v02_name(self.current_json_path.stem, update_date_on_upgrade=False)
        cand = BASE_DIR / unified_name
        if cand.exists():
            return cand
        mmdd_dirs = sorted(
            [d for d in BASE_DIR.iterdir() if d.is_dir() and re.match(r"^(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])_.*_V\d+$", d.name, re.I)],
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        if mmdd_dirs:
            return mmdd_dirs[0]
        return cand

    # =========================================================================
    # SỐ LƯỢNG KÊNH — NGUỒN SỰ THẬT DUY NHẤT (V52)
    # Nguyên tắc: ComboBox Bước 1 chọn N -> JSON đúng N -> PNG đúng N -> MP4 đúng N
    # -> ghép đúng N. Không bước nào được tự ý dùng 42, và không bước nào được
    # tạo thừa. Mọi chỗ trước đây parse cmb_num_channels thủ công đều gọi về đây.
    # =========================================================================
    def get_num_channels(self) -> int:
        """Đọc số kênh người dùng chọn/gõ ở ComboBox Bước 1 (1-1000, mặc định 42).

        Chấp nhận cả gõ tự do ("5", " 10 kênh ", "21") lẫn chọn sẵn. Giá trị sai /
        trống / ngoài khoảng sẽ bị kẹp về 1-1000, không bao giờ crash giao diện.
        """
        try:
            raw = str(self.cmb_num_channels.get()) if hasattr(self, "cmb_num_channels") else ""
            digits = re.sub(r"[^\d]", "", raw)
            n = int(digits) if digits else self.DEFAULT_NUM_CHANNELS
        except Exception:
            n = getattr(self, "saved_num_channels", self.DEFAULT_NUM_CHANNELS)
        # Kẹp 1-1000 (gõ 0 -> 1, gõ 2000 -> 1000); không dùng `or` ở đây vì 0 là falsy.
        return max(self.MIN_NUM_CHANNELS, min(self.MAX_NUM_CHANNELS, int(n)))

    def _count_json_items(self, json_path) -> int:
        """Đếm số items thật trong 1 file JSON kịch bản (0 nếu không đọc được)."""
        try:
            p = Path(json_path)
            if not p.exists():
                return 0
            raw = json.loads(p.read_text(encoding="utf-8"))
            items = raw.get("items", raw) if isinstance(raw, dict) else raw
            return len(items) if isinstance(items, list) else 0
        except Exception:
            return 0

    def get_effective_num_channels(self) -> int:
        """Số kênh thật sự phải làm ở các bước sau Bước 1.

        Ưu tiên độ dài thật của JSON đang chọn (vì JSON mới là thứ PNG/Flow/ghép
        đọc vào). Chỉ khi chưa có JSON hợp lệ mới dùng số trên ComboBox.
        Nhờ vậy, dù ComboBox đang để 5 mà JSON đang chọn vẫn là lô cũ 42 bài,
        Bước 2/3/4 cũng không âm thầm làm 42 — Bước 2 sẽ bị chặn và báo rõ
        khi số trên ComboBox lệch với JSON (sửa 18/11 — trước đây nút vẽ hiển
        thị số ComboBox nhưng engine vẽ theo JSON nên người dùng tưởng đã
        chọn 21 mà vẫn ra 42); các bước tạo mới (Bước 1, liên hoàn) thì
        cắt/đồng bộ về đúng số đã chọn.
        """
        n_json = self._count_json_items(self.current_json_path) if getattr(self, "current_json_path", None) else 0
        if n_json > 0:
            return n_json
        return self.get_num_channels()

    @staticmethod
    def _step2_mismatch_message(n_combo: int, n_json: int):
        """Thông báo chặn Bước 2 khi số kênh trên ComboBox lệch với JSON đang mở.

        Trả về None nếu khớp (hoặc chưa có JSON hợp lệ) — Bước 2 chạy bình thường.
        Trả về chuỗi cảnh báo nếu lệch — Bước 2 phải dừng, không vẽ theo JSON cũ.
        """
        try:
            n_combo = int(n_combo)
            n_json = int(n_json)
        except Exception:
            return None
        if n_json <= 0 or n_combo == n_json:
            return None
        return (
            f"ComboBox đang chọn {n_combo} kênh nhưng file JSON đang mở có {n_json} bài.\n\n"
            f"Bước 2 luôn vẽ theo JSON ({n_json} ảnh PNG), không theo số trên ComboBox.\n"
            f"Muốn làm đúng {n_combo} kênh thì chạy lại Bước 1 (AI Soạn Trọn Bộ JSON hoặc "
            f"AI Soạn Từ JSON Có Sẵn) để tạo JSON {n_combo} bài trước, rồi mới bấm vẽ PNG."
        )
        n_json = self._count_json_items(self.current_json_path) if getattr(self, "current_json_path", None) else 0
        if n_json > 0:
            return n_json
        return self.get_num_channels()

    @staticmethod
    def _enforce_exact_items(payload, n_ch: int):
        """Cắt payload AI về ĐÚNG n_ch items, không bao giờ thêm bài.

        Trả về (payload_da_cat, so_bai_thuc, so_bai_bi_cat, thieu_bao_nhieu).
        - Thừa: cắt bỏ phần đuôi (giữ 01..N, vì items đã đánh số theo thứ tự).
        - Thiếu: giữ nguyên số bài thật có, KHÔNG tự chế thêm bài trùng để đủ số.
        - Ghi lại cai_dat.so_kenh (nếu có) để file JSON tự khai đúng số lượng.
        """
        n_ch = max(1, int(n_ch))
        if isinstance(payload, dict):
            items = payload.get("items", [])
            if not isinstance(items, list):
                return payload, 0, 0, n_ch
            total = len(items)
            removed = max(0, total - n_ch)
            if removed:
                payload["items"] = items[:n_ch]
            if isinstance(payload.get("cai_dat"), dict):
                payload["cai_dat"]["so_kenh"] = len(payload["items"])
            return payload, len(payload["items"]), removed, max(0, n_ch - len(payload["items"]))
        if isinstance(payload, list):
            total = len(payload)
            removed = max(0, total - n_ch)
            return payload[:n_ch], len(payload[:n_ch]), removed, max(0, n_ch - len(payload[:n_ch]))
        return payload, 0, 0, n_ch

    def _expected_png_names(self, batch_dir=None):
        """Tên PNG phải có cho đúng N bài của JSON đang chọn (vd: {'01.png', ...})."""
        names = set()
        try:
            raw = json.loads(self.current_json_path.read_text(encoding="utf-8"))
            items = raw.get("items", raw) if isinstance(raw, dict) else raw
            for it in items if isinstance(items, list) else []:
                if isinstance(it, dict):
                    fn = str(it.get("out") or "").strip()
                    if fn:
                        names.add(fn if fn.lower().endswith(".png") else fn + ".png")
        except Exception:
            pass
        return names

    @staticmethod
    def _index_prefix(name: str):
        """Số thứ tự đầu tên file (01_..., 01.png, 01-...) hoặc None."""
        m = re.match(r"^(\d+)[_\-\.\s]", name)
        return int(m.group(1)) if m else None

    def _cleanup_stale_batch_files(self, batch_dir, n_ch: int, *, clean_png=True, clean_mp4=True, clean_output=True):
        """Xóa file thừa của lô cũ trong thư mục lô để bước sau không làm thừa.

        Ví dụ lô trước 42 bài, lô này chọn 5: PNG 06.png-42.png, MP4 06_*.mp4
        và video hoàn thiện 06_*.mp4 còn sót sẽ bị xóa (đã ghi nhật ký tên file).
        Chỉ xóa file có số thứ tự > N hoặc PNG không nằm trong danh sách `out`
        của JSON hiện tại; không bao giờ xóa file không đánh số.
        Trả về danh sách tên file đã xóa.
        """
        removed = []
        try:
            d = Path(batch_dir)
            if not d.is_dir():
                return removed
            expected_pngs = self._expected_png_names(d)
            if clean_png:
                for p in sorted(d.glob("*.png")):
                    idx = self._index_prefix(p.name)
                    if (idx is not None and idx > n_ch) or (expected_pngs and p.name not in expected_pngs and idx is not None and idx > len(expected_pngs)):
                        try:
                            p.unlink(missing_ok=True)
                            removed.append(p.name)
                        except Exception:
                            pass
            if clean_mp4:
                for p in sorted(d.glob("*.mp4")):
                    idx = self._index_prefix(p.name)
                    if idx is not None and idx > n_ch:
                        try:
                            p.unlink(missing_ok=True)
                            removed.append(p.name)
                        except Exception:
                            pass
            if clean_output:
                out_dir = d / "Video_Hoan_Thien"
                if out_dir.is_dir():
                    for p in sorted(out_dir.glob("*.mp4")):
                        idx = self._index_prefix(p.name)
                        if idx is not None and idx > n_ch:
                            try:
                                p.unlink(missing_ok=True)
                                removed.append(f"Video_Hoan_Thien/{p.name}")
                            except Exception:
                                pass
        except Exception:
            pass
        return removed

    def _sync_num_channels_from_json(self, json_path, *, log_it=True):
        """Đồng bộ ComboBox theo độ dài thật của JSON vừa chọn/mở (nguồn sự thật là JSON).

        Dùng khi mở JSON có sẵn / chuyển lô: tránh trường hợp ComboBox để 5
        mà JSON đang chọn là 42 bài rồi Bước 2 vẽ đủ 42. Không dùng trong
        _load_json_into_step1_preview (chỉ xem trước) để khỏi đổi số đang chọn
        mỗi lần preview lại.
        """
        n = self._count_json_items(json_path)
        if n <= 0:
            return 0
        self.effective_num_channels = n
        if hasattr(self, "cmb_num_channels"):
            try:
                self.cmb_num_channels.set(str(n))
            except Exception:
                pass
        try:
            self.cfg.data["num_channels"] = n
            self.cfg.save()
        except Exception:
            pass
        self._apply_num_channels_to_ui()
        if log_it:
            self._append_step_log(f"📊 Đã đồng bộ số kênh theo JSON {Path(json_path).name}: đúng {n} kênh.", "info")
        return n

    def _on_num_channels_changed(self, _event=None):
        """Người dùng chọn/gõ số kênh mới ở Bước 1: kiểm chuẩn, lưu, cập nhật toàn UI."""
        n = self.get_num_channels()
        # Chuẩn hóa lại ô nhập (vd: gõ " 10 kênh " -> "10", gõ 0 -> "1", gõ 2000 -> "1000")
        if hasattr(self, "cmb_num_channels"):
            try:
                self.cmb_num_channels.set(str(n))
            except Exception:
                pass
        self.saved_num_channels = n
        self.effective_num_channels = n
        try:
            self.cfg.data["num_channels"] = n
            self.cfg.save()
        except Exception:
            pass
        self._apply_num_channels_to_ui()
        self._append_step_log(
            f"📊 Đã chọn số kênh: {n} — từ giờ AI chỉ tạo đúng {n} JSON / {n} PNG / {n} video, không tạo thừa.",
            "info",
        )
        # Cập nhật ngay cảnh báo lệch ở Bước 2 (nếu JSON đang mở khác số vừa chọn).
        try:
            self._refresh_step2_info()
        except Exception:
            pass

    def _apply_num_channels_to_ui(self):
        """Cập nhật mọi nhãn/nút đang ghi cứng '42' theo số kênh hiện tại.

        An toàn khi gọi sớm (widget chưa dựng xong): mỗi widget đều kiểm tra
        hasattr trước khi cập nhật.
        """
        try:
            n = self.get_num_channels()
        except Exception:
            n = getattr(self, "saved_num_channels", self.DEFAULT_NUM_CHANNELS)
        # Ghi chú ngay cạnh ComboBox Bước 1
        if hasattr(self, "lbl_num_channels_note"):
            try:
                self.lbl_num_channels_note.configure(text=f"→ Chỉ tạo đúng {n} kênh / {n} PNG / {n} video.")
            except Exception:
                pass
        # Nút liên hoàn ở Sidebar
        if hasattr(self, "btn_oneclick_12"):
            try:
                self.btn_oneclick_12.configure(text=f"⚡ CHẠY LIÊN HOÀN: AI SOẠN JSON\n+ XUẤT {n} ẢNH PNG VÀO LÔ MỚI")
            except Exception:
                pass
        # Nút xuất PNG Bước 2 (chỉ đổi khi đang không chạy)
        if hasattr(self, "btn_auto_png"):
            try:
                if str(self.btn_auto_png.cget("state")) == "normal":
                    self.btn_auto_png.configure(text=f"🚀 BẤM 1 CLICK: TỰ ĐỘNG VẼ {n} ẢNH PNG V50 + TẠO FOLDER LÔ MỚI (NGẦM 100%)")
            except Exception:
                pass
        # Tiêu đề + mô tả Bước 2
        if hasattr(self, "lbl_step2_title"):
            try:
                self.lbl_step2_title.configure(text=f"🎨 BƯỚC 2: XUẤT TỰ ĐỘNG {n} ẢNH CHỮ PNG V50 (1080×1920) & ĐÓNG GÓI THƯ MỤC LÔ MỚI")
            except Exception:
                pass
        if hasattr(self, "lbl_step2_sub"):
            try:
                self.lbl_step2_sub.configure(text=f"Không cần copy/dán JSON, không cần bấm tải {n} lần! Bấm 1 nút bên dưới để Engine V50 tự vẽ {n} ảnh PNG + lưu HTML + JSON vào thẳng thư mục lô mới.")
            except Exception:
                pass
        # Tiêu đề Bước 1
        if hasattr(self, "lbl_step1_sub"):
            try:
                self.lbl_step1_sub.configure(text=f"Kết nối Gemini API + DeepSeek + Nhật Ký để tìm chủ đề chưa từng trùng lặp, tự phân bổ bảng màu & kiểm định 0 lỗi — đúng {n} kênh đã chọn.")
            except Exception:
                pass
        # Ô dải câu Bước 3: mặc định là 1..N
        if hasattr(self, "ent_flow_range"):
            try:
                self.ent_flow_range.configure(placeholder_text=f"1-{n} (Tất cả)")
            except Exception:
                pass
        # Thẻ chủ đề gợi ý (vẽ lại với đúng số kênh)
        if hasattr(self, "topics_scroll") and getattr(self, "discovered_topics", None) is not None:
            try:
                self._render_topic_cards(self.discovered_topics or brain.FALLBACK_TOPIC_BANK)
            except Exception:
                pass

    # =========================================================================
    # PRESET NHÓM KÊNH — TINH THẦN + BẢNG MÀU + HASHTAG THEO FANPAGE (V53)
    # Hai tầng bắt buộc, vì brain tự ghi đè ở strict_normalize_and_heal_v02:
    #  (1) Đưa tinh thần/màu/hashtag vào prompt gửi AI (qua topic) để AI viết
    #      đúng giọng của nhóm kênh ngay từ đầu.
    #  (2) Gán lại sau khi brain trả về (chốt chặn ở Studio): palette từng bài
    #      xoay theo bảng màu ưu tiên, hashtag cuối caption thay bằng bộ riêng
    #      của preset, và cai_dat + nhom_kenh trong JSON ghi rõ Fanpage.
    # Nếu không chọn preset nào, mọi hàm dưới đây trả về rỗng/nguyên vẹn và
    # hành vi cũ (4 hashtag chung #CoNhanDay...) được giữ nguyên.
    # =========================================================================
    def get_channel_preset(self):
        """Preset đang chọn (dict trong CHANNEL_PRESETS) hoặc None."""
        pid = getattr(self, "saved_preset_id", "") or ""
        for p in self.CHANNEL_PRESETS:
            if p["id"] == pid:
                return p
        return None

    @staticmethod
    def _preset_by_name(name: str):
        for p in ReelsAIStudioApp.CHANNEL_PRESETS:
            if p["name"] == (name or "").strip():
                return p
        return None

    def _preset_prompt_suffix(self, preset=None) -> str:
        """Đoạn hướng dẫn nhét vào topic gửi AI (tinh thần + màu + hashtag)."""
        preset = preset or self.get_channel_preset()
        if not preset:
            return ""
        pals = ", ".join(preset["palettes"])
        tags = " ".join(preset["hashtags"])
        return (
            f"[NHÓM KÊNH: {preset['name']} — Fanpage: {preset['fanpage']}] "
            f"Tinh thần nội dung bắt buộc: {preset['spirit']} "
            f"Bảng màu ưu tiên cho ảnh chữ: {pals}. "
            f"Khung cảnh video nền: {preset['visual_mood']}. "
            f"Cuối mỗi caption BẮT BUỘC chỉ dùng đúng bộ hashtag này: {tags}."
        )

    def _preset_topic(self, base_topic: str, preset=None) -> str:
        """Chủ đề gửi AI = chủ đề gốc + hướng dẫn của preset (nếu có)."""
        preset = preset or self.get_channel_preset()
        suffix = self._preset_prompt_suffix(preset)
        base = (base_topic or "").strip()
        if not suffix:
            return base
        if not base:
            base = preset["topic_hint"]
        return f"{base} | {suffix}"

    def _preset_palette_sequence(self, preset, n: int):
        """Xoay N bảng màu ưu tiên của preset, không để 2 bài liền kề trùng
        tên màu hay trùng họ màu (dùng họ màu trong brain.ALL_VALID_PALETTES)."""
        pals = list(preset["palettes"]) or ["vang_ruc"]
        fam = {}
        try:
            fam = dict(getattr(brain, "ALL_VALID_PALETTES", {}) or {})
        except Exception:
            fam = {}
        seq, last_name, last_fam = [], None, None
        i = 0
        while len(seq) < max(0, n):
            progressed = False
            for _ in range(len(pals)):
                cand = pals[i % len(pals)]
                i += 1
                if cand != last_name and fam.get(cand, cand) != last_fam:
                    seq.append(cand)
                    last_name, last_fam = cand, fam.get(cand, cand)
                    progressed = True
                    break
            if not progressed:  # Bảng màu quá ít / cùng họ: chấp nhận lặp tên khác họ gần nhất
                cand = pals[len(seq) % len(pals)]
                seq.append(cand)
                last_name, last_fam = cand, fam.get(cand, cand)
        return seq

    @staticmethod
    def _replace_caption_hashtags(caption: str, hashtags: list) -> str:
        """Thay dòng hashtag cuối caption bằng bộ hashtag của preset.

        Caption do brain tạo luôn kết bằng dòng '#CoNhanDay #TrietLyCuocSong
        #GiaDinhBinhAn #SongAnNhien' — thay đúng dòng đó. Caption khác (mở
        JSON cũ, caption tự viết) thì thay dòng cuối nếu nó toàn hashtag,
        còn không thì gắn thêm bộ hashtag ở cuối.
        """
        tags = " ".join(hashtags)
        cap = (caption or "").rstrip()
        if not cap:
            return tags
        lines = cap.split("\n")
        # Tìm dòng hashtag cuối cùng (toàn các từ bắt đầu bằng #)
        for idx in range(len(lines) - 1, -1, -1):
            s = lines[idx].strip()
            if not s:
                continue
            if s.startswith("#") and all(w.startswith("#") for w in s.split()):
                lines[idx] = tags
                return "\n".join(lines).rstrip()
            break
        return f"{cap}\n\n{tags}"

    def _apply_preset_to_payload(self, payload, preset=None):
        """Gán preset vào payload JSON đã tạo (sau _enforce_exact_items).

        - cai_dat: nhom_kenh/fanpage/tinh_than/bang_mau_uu_tien/hashtags.
        - Top-level: nhom_kenh {id, ten, fanpage} để tra cứu nhanh.
        - Từng item: palette xoay theo bảng màu ưu tiên, caption đổi hashtag.
        Không chọn preset -> trả payload nguyên vẹn. Trả (payload, so_bai_da_gan).
        """
        preset = preset or self.get_channel_preset()
        if not preset:
            return payload, 0
        if isinstance(payload, list):
            payload = {"cai_dat": {}, "items": payload}
        if not isinstance(payload, dict):
            return payload, 0
        items = payload.get("items", [])
        if not isinstance(items, list):
            items = []
        meta = {
            "id": preset["id"],
            "ten": preset["name"],
            "fanpage": preset["fanpage"],
            "tinh_than": preset["spirit"],
            "bang_mau_uu_tien": list(preset["palettes"]),
            "hashtags": list(preset["hashtags"]),
        }
        cai_dat = payload.get("cai_dat")
        if not isinstance(cai_dat, dict):
            cai_dat = {}
            payload["cai_dat"] = cai_dat
        cai_dat["nhom_kenh"] = preset["name"]
        cai_dat["fanpage"] = preset["fanpage"]
        cai_dat["tinh_than_noi_dung"] = preset["spirit"]
        cai_dat["bang_mau_uu_tien"] = list(preset["palettes"])
        cai_dat["hashtags"] = list(preset["hashtags"])
        payload["nhom_kenh"] = meta
        pal_seq = self._preset_palette_sequence(preset, len(items))
        for idx, it in enumerate(items):
            if not isinstance(it, dict):
                continue
            it["palette"] = pal_seq[idx]
            it["caption"] = self._replace_caption_hashtags(it.get("caption", ""), preset["hashtags"])
        return payload, len(items)

    def _apply_preset_to_json_file(self, json_path, preset=None):
        """Gán preset vào 1 file JSON có sẵn (không cần soạn lại): đọc -> gán
        palette/hashtag/cai_dat -> ghi đè. Dùng cho nút 'Áp Preset', A-Z và
        sau bước kiểm định/chữa. Trả số bài đã gán (0 nếu không có preset)."""
        preset = preset or self.get_channel_preset()
        if not preset:
            return 0
        p = Path(json_path)
        if not p.exists():
            return 0
        try:
            raw = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            return 0
        payload, n = self._apply_preset_to_payload(raw, preset)
        if n:
            p.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            # Đồng bộ bản copy trong thư mục lô (nếu có) để PNG/ghép đọc đúng bản đã gán.
            try:
                batch_copy = self.current_batch_dir / p.name
                if self.current_batch_dir.exists() and batch_copy.resolve() != p.resolve():
                    batch_copy.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            except Exception:
                pass
        return n

    def _on_preset_changed(self, selected_name: str = None):
        """Người dùng chọn preset mới: lưu config, cập nhật thẻ chi tiết."""
        preset = self._preset_by_name(selected_name) if selected_name else None
        self.saved_preset_id = preset["id"] if preset else ""
        try:
            self.cfg.data["channel_preset"] = self.saved_preset_id
            self.cfg.save()
        except Exception:
            pass
        # Gợi ý chủ đề của preset khi ô chủ đề còn trống (không ghi đè chủ đề đã gõ).
        if preset and hasattr(self, "ent_topic"):
            try:
                if not self.ent_topic.get().strip():
                    self.ent_topic.insert(0, preset["topic_hint"])
            except Exception:
                pass
        self._refresh_preset_detail()
        self._refresh_global_status()
        if preset:
            self._append_step_log(
                f"🎭 Đã chọn Preset Nhóm Kênh: {preset['name']} (Fanpage: {preset['fanpage']}) — AI sẽ viết theo tinh thần này, gán bảng màu {', '.join(preset['palettes'])} và hashtag {' '.join(preset['hashtags'])} vào JSON.",
                "info",
            )
        else:
            self._append_step_log("🎭 Đã tắt Preset Nhóm Kênh — quay về mặc định chung (hashtag #CoNhanDay...).", "info")

    def _on_edit_preset_fanpage(self):
        """Đổi tên Fanpage thật của preset đang chọn (lưu vào config, dùng cho mọi lô sau)."""
        preset = self.get_channel_preset()
        if not preset:
            messagebox.showwarning("Chưa chọn Preset", "Hãy chọn 1 Preset Nhóm Kênh trước rồi mới đổi tên Fanpage.")
            return
        dlg = ctk.CTkInputDialog(
            text=f"Nhập tên Fanpage thật cho nhóm kênh '{preset['name']}':\n(Tên này sẽ được ghi vào file JSON của mọi lô dùng preset này.)",
            title="✏️ Đổi tên Fanpage",
        )
        new_name = dlg.get_input()
        if new_name is None:
            return
        new_name = new_name.strip()
        if not new_name:
            return
        preset["fanpage"] = new_name
        try:
            pages = self.cfg.data.get("channel_preset_fanpages", {})
            if not isinstance(pages, dict):
                pages = {}
            pages[preset["id"]] = new_name
            self.cfg.data["channel_preset_fanpages"] = pages
            self.cfg.save()
        except Exception:
            pass
        self._refresh_preset_detail()
        self._refresh_global_status()
        self._append_step_log(f"📄 Đã gán Fanpage '{new_name}' cho Preset '{preset['name']}'.", "info")

    def _refresh_preset_detail(self):
        """Vẽ lại thẻ chi tiết preset (Fanpage / tinh thần / màu / hashtag)."""
        if not hasattr(self, "lbl_preset_detail"):
            return
        preset = self.get_channel_preset()
        if not preset:
            self.lbl_preset_detail.configure(
                text="Chưa chọn preset — AI viết theo mặc định chung (hashtag #CoNhanDay #TrietLyCuocSong #GiaDinhBinhAn #SongAnNhien, bảng màu cân bằng 42 màu)."
            )
            return
        self.lbl_preset_detail.configure(
            text=(
                f"📄 Fanpage: {preset['fanpage']}\n"
                f"🧭 Tinh thần: {preset['spirit']}\n"
                f"🎨 Bảng màu ưu tiên: {', '.join(preset['palettes'])}\n"
                f"#️⃣ Hashtag riêng: {' '.join(preset['hashtags'])}"
            )
        )

    def _on_apply_preset_to_current_json(self):
        """Áp preset đang chọn vào JSON đang mở (không cần soạn lại): gán bảng
        màu + hashtag + cai_dat/nhom_kenh cho đúng số bài trong file đó."""
        preset = self.get_channel_preset()
        if not preset:
            messagebox.showwarning("Chưa chọn Preset", "Hãy chọn 1 Preset Nhóm Kênh trước.")
            return
        if not self.current_json_path.exists():
            messagebox.showwarning("Chưa có JSON", "Vui lòng chọn hoặc tạo file JSON trước.")
            return
        n = self._apply_preset_to_json_file(self.current_json_path, preset)
        if not n:
            messagebox.showwarning("Không áp được Preset", "File JSON không có danh sách kênh hợp lệ.")
            return
        self._load_json_into_step1_preview(self.current_json_path)
        self._refresh_step2_info()
        self._refresh_step3_prompts()
        self._set_status(1.0, f"🎭 Đã áp Preset '{preset['name']}' (Fanpage: {preset['fanpage']}) vào {self.current_json_path.name}: đúng {n} bài — bảng màu + hashtag đã gán.")

    # =========================================================================
    # QUẢN LÝ KÍCH THƯỚC GIAO DIỆN, ĐỘ PHÓNG ĐẠI CHỮ & MÀU SẮC LOG
    # =========================================================================
    def _apply_ui_scale_str(self, label: str, save: bool = True):
        m = re.search(r"(\d+)%", str(label))
        pct = int(m.group(1)) if m else 105
        scale = max(0.85, min(1.35, pct / 100.0))
        try:
            ctk.set_widget_scaling(scale)
        except Exception:
            pass
        if save:
            self.cfg.data["ui_scale"] = label
            self.cfg.save()
            self._append_step_log(f"🔍 Đã đổi cỡ chữ & độ phóng đại giao diện sang: {label}", "info")

    def _apply_window_size_preset(self, preset: str, save: bool = True):
        try:
            if "Toàn màn hình" in preset or "Maximized" in preset:
                self.state("zoomed")
            elif "Tự động vừa màn hình" in preset:
                sw = self.winfo_screenwidth()
                sh = self.winfo_screenheight()
                w = max(1220, int(sw * 0.92))
                h = max(760, int(sh * 0.88))
                x = max(0, (sw - w) // 2)
                y = max(0, (sh - h) // 3)
                self.state("normal")
                self.geometry(f"{w}x{h}+{x}+{y}")
            else:
                m = re.search(r"(\d+)\s*[x×]\s*(\d+)", preset)
                if m:
                    w, h = int(m.group(1)), int(m.group(2))
                    sw = self.winfo_screenwidth()
                    sh = self.winfo_screenheight()
                    x = max(0, (sw - w) // 2)
                    y = max(0, (sh - h) // 3)
                    self.state("normal")
                    self.geometry(f"{w}x{h}+{x}+{y}")
        except Exception:
            self.geometry("1480x880")
        if save:
            self.cfg.data["window_size_preset"] = preset
            self.cfg.save()
            self._append_step_log(f"📐 Đã đổi kích thước cửa sổ giao diện sang: {preset}", "info")

    def _setup_colored_textbox_tags(self, textbox: ctk.CTkTextbox, font_size: int = 14):
        """Thiết lập bảng màu nổi bật, cỡ chữ lớn và biểu tượng cảm xúc rõ ràng cho khung nhật ký."""
        tb = getattr(textbox, "_textbox", None)
        if not tb:
            return
        tb.tag_config("running", foreground="#ffd166", font=("Consolas", font_size, "bold"))   # ⏳ Đang xử lý (Vàng hổ phách)
        tb.tag_config("ok", foreground="#06d6a0", font=("Consolas", font_size, "bold"))        # ✅ Hoàn thành (Xanh lục bảo)
        tb.tag_config("warn", foreground="#ff9f1c", font=("Consolas", font_size, "bold"))      # ⚠️ Cảnh báo (Cam sáng)
        tb.tag_config("err", foreground="#ff4d6d", font=("Consolas", font_size, "bold"))       # ❌ Lỗi (Đỏ hồng rực)
        tb.tag_config("header", foreground="#48cae4", font=("Consolas", font_size, "bold"))    # 🎯 Tiêu đề bảng (Xanh cyan sáng)
        tb.tag_config("cutmove", foreground="#c77dff", font=("Consolas", font_size, "bold"))   # ✂️ Cut/Move (Tím neon)
        tb.tag_config("table_row", foreground="#a8dadc", font=("Consolas", font_size - 1))     # #01..#46 Dòng bảng khớp
        tb.tag_config("detail", foreground="#dbe7f5", font=("Consolas", font_size - 1))        # ↳ Chi tiết thông số Loop/Audio
        tb.tag_config("info", foreground="#90e0ef", font=("Consolas", font_size - 1))

    def _detect_log_tag(self, line: str) -> str:
        s = line.strip()
        if any(k in s for k in ("❌", "[LỖI", "Lỗi ", "ERROR", "Thất bại")):
            return "err"
        if any(k in s for k in ("⚠️", "Cảnh báo", "Chưa có video khớp", "BỎ QUA")):
            return "warn"
        if any(k in s for k in ("⏳", "ĐANG ", "Đang ", "Khởi động", "Bắt đầu")):
            return "running"
        if any(k in s for k in ("✅", "🎉", "HOÀN THÀNH", "KẾT THÚC", "SẠCH 0 LỖI", "🔊 Có tiếng")):
            return "ok"
        if any(k in s for k in ("✂️", "CUT & MOVE", "Đã CUT & MOVE", "📥", "📂")):
            return "cutmove"
        if any(k in s for k in ("🎯", "===", "---", "BẢNG GHÉP CẶP", "BẢNG ĐỐI CHIẾU", "BẢNG PHÂN BỔ")):
            return "header"
        if s.startswith("#") or s.startswith("Kênh "):
            return "table_row"
        if s.startswith("↳") or s.startswith("↻"):
            return "detail"
        return "info"

    def _insert_colored_log(self, textbox: ctk.CTkTextbox, text: str, force_tag: str = None, auto_scroll: bool = True):
        tb = getattr(textbox, "_textbox", None)
        if not tb:
            textbox.insert("end", text)
            if auto_scroll:
                textbox.see("end")
            return
        for raw_line in text.splitlines(True):
            tag = force_tag or self._detect_log_tag(raw_line)
            tb.insert("end", raw_line, tag)
        if auto_scroll:
            tb.see("end")

    def _append_step_log(self, msg: str, level: str = "info"):
        """Ghi nhật ký từng bước có mốc thời gian + biểu tượng cảm xúc rõ ràng vào bảng Nhật ký dưới đáy."""
        now_str = datetime.now().strftime("%H:%M:%S")
        icon_map = {
            "running": "⏳ [ĐANG XỬ LÝ]",
            "ok": "✅ [HOÀN THÀNH]",
            "warn": "⚠️ [CẢNH BÁO]",
            "err": "❌ [LỖI]",
            "cutmove": "✂️ [LỌC & GOM VIDEO]",
            "info": "💠 [THÔNG TIN]",
        }
        tag = level if level in icon_map else self._detect_log_tag(msg)
        prefix = icon_map.get(tag, "💠 [BƯỚC]")
        line = f"[{now_str}] {prefix} {msg.strip()}\n"

        def _write():
            if hasattr(self, "txt_live_step_log"):
                self._insert_colored_log(self.txt_live_step_log, line, force_tag=tag, auto_scroll=True)

        self.after(0, _write)

    # =========================================================================
    # XÂY DỰNG GIAO DIỆN CHÍNH (SIDEBAR ĐA SẮC + TOP BAR + 5 TAB + NHẬT KÝ LIVE)
    # =========================================================================
    def _build_layout(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # --- SIDEBAR BÊN TRÁI ---
        self.sidebar = ctk.CTkFrame(self, width=300, corner_radius=0, fg_color="#0f1523")
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_propagate(False)

        logo_lbl = ctk.CTkLabel(
            self.sidebar,
            text="🎬 REELS AI STUDIO V51",
            font=ctk.CTkFont(size=22, weight="bold"),
            text_color="#00f5d4",
        )
        logo_lbl.pack(padx=16, pady=(16, 2), anchor="w")

        sub_lbl = ctk.CTkLabel(
            self.sidebar,
            text="✨ V03 • V50 • Flow V20 • Seamless Loop V16",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#ffd166",
        )
        sub_lbl.pack(padx=16, pady=(0, 10), anchor="w")

        # Nút nổi bật Cài đặt API Key ngay trên Sidebar
        self.btn_sidebar_api = ctk.CTkButton(
            self.sidebar,
            text="🔑 CÀI ĐẶT API KEY (GEMINI & DEEPSEEK)",
            height=40,
            corner_radius=8,
            fg_color="#f39c12",
            hover_color="#d68910",
            text_color="#0b101a",
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._open_api_key_dialog,
        )
        self.btn_sidebar_api.pack(fill="x", padx=14, pady=(0, 10))

        # Khung thống kê Nhật ký AI
        self.stat_card = ctk.CTkFrame(self.sidebar, fg_color="#182238", corner_radius=10, border_width=1, border_color="#2b3d63")
        self.stat_card.pack(fill="x", padx=14, pady=(0, 10))

        self.lbl_stat_summary = ctk.CTkLabel(
            self.stat_card,
            text="🧠 Nhật ký AI: Đang tải...",
            font=ctk.CTkFont(size=13, weight="bold"),
            justify="left",
            text_color="#06d6a0",
        )
        self.lbl_stat_summary.pack(padx=12, pady=8, anchor="w")

        # Các nút chuyển bước trên Sidebar (Mỗi bước 1 màu sắc nổi bật riêng)
        self.nav_buttons = []
        steps_meta = [
            ("🔥 Bước 1: AI Săn Chủ Đề & JSON", 0),
            ("🎨 Bước 2: Xuất PNG & Tạo Lô", 1),
            ("🤖 Bước 3: Auto Google Flow V20", 2),
            ("🎬 Bước 4: Ghép Video Loop V16", 3),
            ("📓 Bước 5: Nhật Ký AI & Cài Đặt API", 4),
            ("🚀 Autopilot 10.0 (6 Fanpage)", 5),
        ]
        for text, idx in steps_meta:
            base_c, hover_c = self.STEP_COLORS[idx]
            btn = ctk.CTkButton(
                self.sidebar,
                text=text,
                anchor="w",
                height=44,
                corner_radius=8,
                font=ctk.CTkFont(size=14, weight="bold"),
                fg_color="#1d2840",
                hover_color=hover_c,
                border_width=2,
                border_color=base_c,
                command=lambda i=idx: self.select_tab(i),
            )
            btn.pack(fill="x", padx=14, pady=4)
            self.nav_buttons.append(btn)

        # Khung hiển thị File & Thư mục Lô đang làm
        active_box = ctk.CTkFrame(self.sidebar, fg_color="#162035", corner_radius=10, border_width=1, border_color="#3a506b")
        active_box.pack(fill="x", padx=14, pady=(10, 6))

        ctk.CTkLabel(
            active_box,
            text="📌 LÔ SẢN XUẤT ĐANG CHỌN:",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#ffd166",
        ).pack(padx=10, pady=(8, 2), anchor="w")

        self.lbl_active_json = ctk.CTkLabel(
            active_box,
            text="",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#48cae4",
            wraplength=260,
            justify="left",
        )
        self.lbl_active_json.pack(padx=10, pady=2, anchor="w")

        self.lbl_active_dir = ctk.CTkLabel(
            active_box,
            text="",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#06d6a0",
            wraplength=260,
            justify="left",
        )
        self.lbl_active_dir.pack(padx=10, pady=(2, 8), anchor="w")

        # Nút chạy nhanh Liên Hoàn Bước 1 -> Bước 2 (số PNG theo ComboBox Bước 1)
        self.btn_oneclick_12 = ctk.CTkButton(
            self.sidebar,
            text=f"⚡ CHẠY LIÊN HOÀN: AI SOẠN JSON\n+ XUẤT {getattr(self, 'saved_num_channels', self.DEFAULT_NUM_CHANNELS)} ẢNH PNG VÀO LÔ MỚI",
            height=46,
            corner_radius=10,
            fg_color="#00b4d8",
            hover_color="#0077b6",
            text_color="#ffffff",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._run_combo_step1_and_step2,
        )
        self.btn_oneclick_12.pack(fill="x", padx=14, pady=(6, 4))

        # Nút chạy tự động toàn trình A-Z (PNG + Tự chọn Video Nền từ Kho + Ghép V16)
        self.btn_oneclick_full_az = ctk.CTkButton(
            self.sidebar,
            text="🚀 DỰNG TỰ ĐỘNG A-Z (1-CLICK):\nPNG + KHO VIDEO NỀN + GHÉP V16",
            height=48,
            corner_radius=10,
            fg_color="#10b981",
            hover_color="#059669",
            text_color="#ffffff",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=lambda: self.start_auto_pipeline_from_file(self.current_json_path, auto_close=False),
        )
        self.btn_oneclick_full_az.pack(fill="x", padx=14, pady=(2, 4))

        btn_open_root = ctk.CTkButton(
            self.sidebar,
            text="📂 Mở Thư Mục Gốc Dự Án",
            height=36,
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color="#2b3954",
            hover_color="#3b4d70",
            command=lambda: os.startfile(str(BASE_DIR)),
        )
        btn_open_root.pack(fill="x", padx=14, pady=4)

        # Thanh tiến trình toàn cục dưới đáy Sidebar
        self.global_progress = ctk.CTkProgressBar(self.sidebar, height=12, progress_color="#06d6a0")
        self.global_progress.pack(fill="x", padx=14, pady=(10, 4), side="bottom")
        self.global_progress.set(0)

        self.lbl_global_status = ctk.CTkLabel(
            self.sidebar,
            text="✅ Sẵn sàng thực thi",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#06d6a0",
            wraplength=265,
            justify="left",
        )
        self.lbl_global_status.pack(padx=14, pady=(0, 4), side="bottom", anchor="w")

        # --- KHUNG CHÍNH BÊN PHẢI (TOP BAR + 5 TAB + LIVE STEP LOG PANEL) ---
        self.main_container = ctk.CTkFrame(self, corner_radius=0, fg_color="#0b0f19")
        self.main_container.grid(row=0, column=1, sticky="nsew")
        self.main_container.grid_rowconfigure(1, weight=1)
        self.main_container.grid_rowconfigure(2, weight=0)
        self.main_container.grid_columnconfigure(0, weight=1)

        # 1. THANH CÔNG CỤ TRÊN CÙNG (TUỲ CHỌN KÍCH THƯỚC GIAO DIỆN, CỠ CHỮ, CÀI ĐẶT API KEY & TRẠNG THÁI)
        self.top_bar = ctk.CTkFrame(self.main_container, fg_color="#131c2e", corner_radius=10, border_width=1, border_color="#2a3b5c")
        self.top_bar.grid(row=0, column=0, sticky="ew", padx=14, pady=(10, 4))

        # Badge trạng thái lớn có màu sắc & emoji
        self.lbl_top_badge = ctk.CTkLabel(
            self.top_bar,
            text="✅ TRẠNG THÁI: SẴN SÀNG",
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="#065f46",
            text_color="#ffffff",
            corner_radius=6,
            padx=12,
            pady=4,
        )
        self.lbl_top_badge.pack(side="left", padx=(10, 10), pady=8)

        # Nút mở nhanh Cài đặt API Key ngay trên Top Bar
        self.btn_top_api = ctk.CTkButton(
            self.top_bar,
            text="🔑 API Key",
            width=95,
            height=32,
            fg_color="#f39c12",
            hover_color="#d68910",
            text_color="#0b101a",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._open_api_key_dialog,
        )
        self.btn_top_api.pack(side="left", padx=4, pady=8)

        # Nút tạo Folder theo Ngày & Version có sẵn toàn bộ công cụ
        self.btn_top_deploy_pkg = ctk.CTkButton(
            self.top_bar,
            text="📦 Tạo Folder Ngày/Version Đủ Công Cụ",
            width=235,
            height=32,
            fg_color="#10b981",
            hover_color="#059669",
            text_color="#ffffff",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._on_deploy_date_version_folders,
        )
        self.btn_top_deploy_pkg.pack(side="left", padx=4, pady=8)

        # Bộ chọn nhanh Phiên bản Lô / JSON (MMDD_Tên_File_V02, V03, V04...)
        ctk.CTkLabel(
            self.top_bar,
            text="🗂️ Lô/Version:",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#a78bfa",
        ).pack(side="left", padx=(6, 2), pady=8)
        self.cmb_batch_version = ctk.CTkComboBox(
            self.top_bar,
            width=260,
            height=32,
            font=ctk.CTkFont(size=12, weight="bold"),
            values=self._list_available_batch_versions(),
            command=self._on_select_batch_version_combo,
        )
        self.cmb_batch_version.set(self.current_batch_dir.name)
        self.cmb_batch_version.pack(side="left", padx=4, pady=8)

        # Tuỳ chọn Cỡ chữ / Zoom giao diện
        self.cmb_ui_scale = ctk.CTkComboBox(
            self.top_bar,
            width=145,
            height=32,
            font=ctk.CTkFont(size=12, weight="bold"),
            values=[
                "95% (Gọn)",
                "100% (Chuẩn)",
                "105% (Rõ đẹp)",
                "115% (Chữ Lớn)",
                "125% (Siêu Rõ)",
            ],
            command=lambda val: self._apply_ui_scale_str(val, save=True),
        )
        self.cmb_ui_scale.set(self.cfg.data.get("ui_scale", "105% (Rõ đẹp)"))
        self.cmb_ui_scale.pack(side="right", padx=(4, 10), pady=8)
        ctk.CTkLabel(
            self.top_bar,
            text="🔍 Cỡ chữ:",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#ffd166",
        ).pack(side="right", padx=(8, 2), pady=8)

        # Tuỳ chọn Kích thước cửa sổ
        self.cmb_win_size = ctk.CTkComboBox(
            self.top_bar,
            width=205,
            height=32,
            font=ctk.CTkFont(size=12, weight="bold"),
            values=[
                "Tự động vừa màn hình",
                "1360×820 (Laptop 14\")",
                "1520×900 (Rộng rãi)",
                "1680×980 (Màn hình lớn)",
                "1880×1040 (Full HD rộng)",
                "Toàn màn hình (Maximized)",
            ],
            command=lambda val: self._apply_window_size_preset(val, save=True),
        )
        self.cmb_win_size.set(self.cfg.data.get("window_size_preset", "1520×900 (Rộng rãi)"))
        self.cmb_win_size.pack(side="right", padx=4, pady=8)
        ctk.CTkLabel(
            self.top_bar,
            text="📐 Kích thước:",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#48cae4",
        ).pack(side="right", padx=(8, 2), pady=8)

        # 2. VÙNG CHỨA 6 TAB CHÍNH
        self.frames = [
            ctk.CTkFrame(self.main_container, fg_color="transparent"),
            ctk.CTkFrame(self.main_container, fg_color="transparent"),
            ctk.CTkFrame(self.main_container, fg_color="transparent"),
            ctk.CTkFrame(self.main_container, fg_color="transparent"),
            ctk.CTkFrame(self.main_container, fg_color="transparent"),
            ctk.CTkFrame(self.main_container, fg_color="transparent"),
        ]
        self._build_tab1_ai_json(self.frames[0])
        self._build_tab2_v50_png(self.frames[1])
        self._build_tab3_google_flow(self.frames[2])
        self._build_tab4_merge_v16(self.frames[3])
        self._build_tab5_learning_diary(self.frames[4])
        try:
            import autopilot_dashboard_ui
            autopilot_dashboard_ui.build_autopilot_dashboard_tab(self.frames[5], self)
        except Exception as e:
            ctk.CTkLabel(self.frames[5], text=f"Lỗi tải Autopilot 10.0 Dashboard: {e}").pack(padx=20, pady=20)

        # 3. KHUNG NHẬT KÝ HOẠT ĐỘNG TỪNG BƯỚC (LUÔN HIỂN THỊ ĐỂ NGƯỜI DÙNG QUAN SÁT)
        self.step_log_dock = ctk.CTkFrame(
            self.main_container,
            fg_color="#111827",
            corner_radius=10,
            border_width=1,
            border_color="#2563eb",
        )
        self.step_log_dock.grid(row=2, column=0, sticky="ew", padx=14, pady=(2, 10))
        self.step_log_dock.grid_columnconfigure(0, weight=1)

        dock_hdr = ctk.CTkFrame(self.step_log_dock, fg_color="transparent")
        dock_hdr.grid(row=0, column=0, sticky="ew", padx=10, pady=(6, 2))

        ctk.CTkLabel(
            dock_hdr,
            text="📟 NHẬT KÝ GHI TỪNG BƯỚC THỜI GIAN THỰC (⏳ Đang xử lý  |  ✅ Hoàn thành  |  ✂️ Lọc & Gom  |  ⚠️ Cảnh báo  |  ❌ Lỗi):",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#38bdf8",
        ).pack(side="left")

        ctk.CTkButton(
            dock_hdr,
            text="🗑️ Xóa nhật ký",
            width=110,
            height=26,
            fg_color="#374151",
            hover_color="#4b5563",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=lambda: self.txt_live_step_log.delete("1.0", "end"),
        ).pack(side="right", padx=4)

        self.btn_toggle_dock = ctk.CTkButton(
            dock_hdr,
            text="🔽 Thu gọn / Mở rộng",
            width=140,
            height=26,
            fg_color="#1d4ed8",
            hover_color="#1e40af",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._toggle_step_log_dock,
        )
        self.btn_toggle_dock.pack(side="right", padx=4)

        self.txt_live_step_log = ctk.CTkTextbox(
            self.step_log_dock,
            height=125,
            font=ctk.CTkFont(family="Consolas", size=14, weight="bold"),
            fg_color="#070b12",
        )
        self.txt_live_step_log.grid(row=1, column=0, sticky="ew", padx=10, pady=(2, 8))
        self._setup_colored_textbox_tags(self.txt_live_step_log, font_size=14)

        self.select_tab(0)

    def _toggle_step_log_dock(self):
        if self.step_log_expanded:
            self.txt_live_step_log.grid_remove()
            self.step_log_expanded = False
            self.btn_toggle_dock.configure(text="🔼 Mở rộng Nhật ký")
        else:
            self.txt_live_step_log.grid(row=1, column=0, sticky="ew", padx=10, pady=(2, 8))
            self.step_log_expanded = True
            self.btn_toggle_dock.configure(text="🔽 Thu gọn Nhật ký")

    def select_tab(self, idx: int):
        for i, frame in enumerate(self.frames):
            base_c, _ = self.STEP_COLORS[i]
            if i == idx:
                frame.grid(row=1, column=0, sticky="nsew", padx=14, pady=4)
                self.nav_buttons[i].configure(fg_color=base_c, text_color="#ffffff")
            else:
                frame.grid_remove()
                self.nav_buttons[i].configure(fg_color="#1d2840", text_color="#e2e8f0")

    def _set_status(self, pct: float, msg: str):
        tag = self._detect_log_tag(msg)
        self._append_step_log(msg, level=tag)

        def _upd():
            self.global_progress.set(max(0.0, min(1.0, pct)))
            self.lbl_global_status.configure(text=msg)
            if tag == "err":
                self.lbl_global_status.configure(text_color="#ff4d6d")
                self.lbl_top_badge.configure(text=f"❌ LỖI: {msg[:58]}", fg_color="#991b1b")
            elif tag == "warn":
                self.lbl_global_status.configure(text_color="#ff9f1c")
                self.lbl_top_badge.configure(text=f"⚠️ CẢNH BÁO: {msg[:55]}", fg_color="#b45309")
            elif tag == "running" or (0.0 < pct < 1.0):
                self.lbl_global_status.configure(text_color="#ffd166")
                self.lbl_top_badge.configure(text=f"⏳ ĐANG XỬ LÝ ({int(pct*100)}%): {msg[:52]}", fg_color="#d97706")
            else:
                self.lbl_global_status.configure(text_color="#06d6a0")
                self.lbl_top_badge.configure(text=f"✅ HOÀN THÀNH: {msg[:55]}", fg_color="#065f46")

        self.after(0, _upd)

    def _refresh_global_status(self):
        st = self.diary.data.get("thong_ke_chung", {})
        try:
            _n_sel = self.get_num_channels()
        except Exception:
            _n_sel = getattr(self, "saved_num_channels", self.DEFAULT_NUM_CHANNELS)
        self.lbl_stat_summary.configure(
            text=(
                f"🧠 NHẬT KÝ AI TỰ HỌC\n"
                f"• Đã học: {st.get('tong_so_lo', 0)} lô ({st.get('tong_so_bai_da_hoc', 0)} kịch bản)\n"
                f"• Điểm Hook TB: {st.get('diem_hook_trung_binh', 9.4)}/10\n"
                f"• Chuẩn Loop V16: {st.get('ty_le_loop_muot_v16', '100%')}\n"
                f"• 📊 Đang chọn: {_n_sel} kênh / lô (JSON-PNG-video đều đúng {_n_sel})"
            )
        )
        _preset_now = self.get_channel_preset()
        if _preset_now:
            try:
                self.lbl_stat_summary.configure(
                    text=self.lbl_stat_summary.cget("text")
                    + f"\n• 🎭 Preset: {_preset_now['name']} (Fanpage: {_preset_now['fanpage']})"
                )
            except Exception:
                pass
        self.lbl_active_json.configure(text=f"📄 JSON: {self.current_json_path.name}")
        self.lbl_active_dir.configure(text=f"📁 Folder: {self.current_batch_dir.name}")
        if hasattr(self, "cmb_batch_version"):
            vals = self._list_available_batch_versions()
            self.cmb_batch_version.configure(values=vals)
            self.cmb_batch_version.set(self.current_batch_dir.name)

    def _list_available_batch_versions(self) -> list:
        """Quét tất cả các thư mục Lô và file JSON theo chuẩn MMDD_Tên_File_V02, V03... để người dùng tuỳ chọn."""
        names = set()
        if hasattr(self, "current_batch_dir") and self.current_batch_dir:
            names.add(self.current_batch_dir.name)
        for p in BASE_DIR.iterdir():
            if p.is_dir() and not p.name.startswith((".", "__")) and p.name != "Video_Hoan_Thien":
                if re.match(r"^\d{4}_.+_V\d+$", p.name, flags=re.IGNORECASE) or (p / "Video_Hoan_Thien").exists() or list(p.glob("*.png")):
                    names.add(p.name)
            elif p.is_file() and p.suffix.lower() == ".json" and re.match(r"^\d{4}_.+_V\d+\.json$", p.name, flags=re.IGNORECASE):
                names.add(p.stem)
        return sorted(names, reverse=True) or ["1026_Reels_Vo_Chong_Thau_Hieu_Nhau_V02"]

    def _on_select_batch_version_combo(self, selected_name: str):
        selected_name = (selected_name or "").strip()
        if not selected_name:
            return
        cand_dir = BASE_DIR / selected_name
        cand_json = BASE_DIR / f"{selected_name}.json"
        if not cand_json.exists() and cand_dir.exists():
            inner_jsons = sorted(cand_dir.glob("*.json"), reverse=True)
            if inner_jsons:
                cand_json = inner_jsons[0]
        self.current_batch_dir = cand_dir
        if cand_json.exists():
            self.current_json_path = cand_json
            self._sync_num_channels_from_json(cand_json)
            ok_v, msg_v = brain.validate_json_file(cand_json)
            self._load_json_into_step1_preview(cand_json, msg_v)
        self._refresh_global_status()
        self._refresh_step2_info()
        self._refresh_step3_prompts()
        self._refresh_step4_folder_stats()
        self._set_status(1.0, f"🗂️ Đã chuyển sang Lô / Phiên bản: {selected_name}")

    # =========================================================================
    # CỬA SỔ POPUP TUỲ CHỈNH NHANH API KEY (GEMINI & DEEPSEEK) MỌI LÚC
    # =========================================================================
    def _open_api_key_dialog(self):
        dlg = ctk.CTkToplevel(self)
        dlg.title("🔑 Cài Đặt & Tuỳ Chỉnh API Key (Google Gemini & DeepSeek)")
        dlg.geometry("760x360")
        dlg.resizable(False, False)
        dlg.transient(self)
        dlg.grab_set()
        dlg.configure(fg_color="#111827")

        ctk.CTkLabel(
            dlg,
            text="🔑 TUỲ CHỈNH KẾT NỐI AI (GOOGLE GEMINI API & DEEPSEEK API)",
            font=ctk.CTkFont(size=17, weight="bold"),
            text_color="#ffd166",
        ).pack(padx=20, pady=(16, 4), anchor="w")

        ctk.CTkLabel(
            dlg,
            text="Nhập hoặc dán API Key của bạn vào bên dưới. Hệ thống hỗ trợ Hiện/Ẩn Key, kiểm tra kết nối trực tiếp và lưu tự động.",
            font=ctk.CTkFont(size=13),
            text_color="#9ca3af",
        ).pack(padx=20, pady=(0, 12), anchor="w")

        form = ctk.CTkFrame(dlg, fg_color="#1f2937", corner_radius=10)
        form.pack(fill="x", padx=20, pady=6)
        form.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(form, text="🌟 Gemini API Key:", font=ctk.CTkFont(size=14, weight="bold"), text_color="#38bdf8").grid(
            row=0, column=0, padx=14, pady=14, sticky="w"
        )
        ent_gem = ctk.CTkEntry(form, height=38, font=ctk.CTkFont(family="Consolas", size=14), show="")
        ent_gem.insert(0, self.cfg.data.get("gemini_api_key", ""))
        ent_gem.grid(row=0, column=1, padx=8, pady=14, sticky="ew")

        ctk.CTkLabel(form, text="🚀 DeepSeek API Key:", font=ctk.CTkFont(size=14, weight="bold"), text_color="#a78bfa").grid(
            row=1, column=0, padx=14, pady=(0, 14), sticky="w"
        )
        ent_ds = ctk.CTkEntry(form, height=38, font=ctk.CTkFont(family="Consolas", size=14), show="")
        ent_ds.insert(0, self.cfg.data.get("deepseek_api_key", ""))
        ent_ds.grid(row=1, column=1, padx=8, pady=(0, 14), sticky="ew")

        lbl_res = ctk.CTkLabel(
            dlg,
            text="💡 Mẹo: Bạn đang ở chế độ HIỆN KEY rõ chữ để dễ kiểm tra và chỉnh sửa.",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#06d6a0",
        )
        lbl_res.pack(padx=20, pady=8, anchor="w")

        btn_row = ctk.CTkFrame(dlg, fg_color="transparent")
        btn_row.pack(fill="x", padx=20, pady=10)

        def _toggle_mask():
            cur = ent_gem.cget("show")
            new_show = "*" if cur == "" else ""
            ent_gem.configure(show=new_show)
            ent_ds.configure(show=new_show)

        def _save_and_test():
            g_val = ent_gem.get().strip()
            d_val = ent_ds.get().strip()
            self._sync_api_keys_Across_ui(g_val, d_val)
            lbl_res.configure(text="⏳ Đang lưu và kiểm tra kết nối tới Google Gemini & DeepSeek...", text_color="#ffd166")

            def _wk():
                res = self.ai_client.test_connections()
                msg = f"✅ Gemini: {res['gemini']}   |   DeepSeek: {res['deepseek']}"
                self.diary.add_log("CAP_NHAT_API_KEY", msg)
                self.after(0, lambda: lbl_res.configure(text=msg, text_color="#06d6a0"))
                self._set_status(1.0, f"🔑 Đã lưu & kiểm tra API Key: {msg}")

            threading.Thread(target=_wk, daemon=True).start()

        ctk.CTkButton(
            btn_row,
            text="👁️ Hiện / Ẩn Ký Tự Key",
            height=40,
            fg_color="#374151",
            hover_color="#4b5563",
            font=ctk.CTkFont(size=13, weight="bold"),
            command=_toggle_mask,
        ).pack(side="left", padx=(0, 10))

        ctk.CTkButton(
            btn_row,
            text="🔌 LƯU & KIỂM TRA KẾT NỐI API NGAY",
            height=40,
            fg_color="#00b894",
            hover_color="#00997a",
            font=ctk.CTkFont(size=14, weight="bold"),
            command=_save_and_test,
        ).pack(side="left", padx=6)

        ctk.CTkButton(
            btn_row,
            text="✖ Đóng",
            height=40,
            width=100,
            fg_color="#ef4444",
            hover_color="#dc2626",
            font=ctk.CTkFont(size=13, weight="bold"),
            command=dlg.destroy,
        ).pack(side="right")

    def _sync_api_keys_Across_ui(self, gemini_key: str = None, deepseek_key: str = None):
        """Đồng bộ khóa API trên toàn bộ các ô nhập liệu của giao diện (an toàn với cả tham số mặc định)."""
        if gemini_key is None:
            gemini_key = self.cfg.data.get("gemini_api_key", "")
        if deepseek_key is None:
            deepseek_key = self.cfg.data.get("deepseek_api_key", "")

        self.cfg.data["gemini_api_key"] = gemini_key
        self.cfg.data["deepseek_api_key"] = deepseek_key
        self.cfg.save()
        for ent, val in (
            (getattr(self, "ent_gemini_key", None), gemini_key),
            (getattr(self, "ent_deepseek_key", None), deepseek_key),
            (getattr(self, "ent_step1_gemini", None), gemini_key),
            (getattr(self, "ent_step1_deepseek", None), deepseek_key),
        ):
            if ent is not None:
                ent.delete(0, "end")
                ent.insert(0, val)

    # Bí danh tương thích ngược để tránh lỗi chữ hoa/thường
    _sync_api_keys_across_ui = _sync_api_keys_Across_ui

    # =========================================================================
    # TAB 1: AI SĂN CHỦ ĐỀ TRIỆU VIEW & SOẠN JSON CHUẨN V02 (BƯỚC 1)
    # =========================================================================
    def _build_tab1_ai_json(self, parent):
        parent.grid_columnconfigure(0, weight=1)
        parent.grid_rowconfigure(2, weight=1)

        # Header
        hdr = ctk.CTkFrame(parent, fg_color="#161f30", corner_radius=10)
        hdr.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        ctk.CTkLabel(
            hdr,
            text="🔥 BƯỚC 1: AI TỰ SĂN CHỦ ĐỀ TRIỆU VIEW & SOẠN TRỌN BỘ JSON V02 (TỰ CHỮA LỖI 100%)",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color="#ffd200",
        ).pack(padx=14, pady=(10, 2), anchor="w")
        self.lbl_step1_sub = ctk.CTkLabel(
            hdr,
            text="Kết nối Gemini API + DeepSeek + Nhật Ký để tìm chủ đề chưa từng trùng lặp, tự phân bổ bảng màu & kiểm định 0 lỗi — đúng số kênh đã chọn.",
            font=ctk.CTkFont(size=12),
            text_color="#9fb3c8",
        )
        self.lbl_step1_sub.pack(padx=14, pady=(0, 10), anchor="w")

        # Khung điều khiển săn chủ đề & tạo JSON
        ctrl = ctk.CTkFrame(parent, fg_color="#141c2b", corner_radius=10)
        ctrl.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        ctrl.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(ctrl, text="🎯 Chủ đề / Ý tưởng:", font=ctk.CTkFont(size=13, weight="bold")).grid(
            row=0, column=0, padx=12, pady=10, sticky="w"
        )
        self.ent_topic = ctk.CTkEntry(
            ctrl,
            placeholder_text="Để trống nếu muốn AI tự săn hot trend theo Nhật ký học tập, hoặc nhập chủ đề (VD: Cổ nhân dạy giữ phúc cuối năm)...",
            height=36,
        )
        self.ent_topic.grid(row=0, column=1, columnspan=2, padx=6, pady=10, sticky="ew")

        self.btn_hunt_topics = ctk.CTkButton(
            ctrl,
            text="🔍 AI Tự Săn 6 Chủ Đề Mới",
            height=36,
            fg_color="#6c5ce7",
            hover_color="#5849c4",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._on_hunt_topics,
        )
        self.btn_hunt_topics.grid(row=0, column=3, padx=10, pady=10)

        # Dòng cấu hình số kênh + tên file JSON + nút Tạo
        ctk.CTkLabel(ctrl, text="📊 Số kênh:", font=ctk.CTkFont(size=13, weight="bold")).grid(
            row=1, column=0, padx=12, pady=(0, 10), sticky="w"
        )
        sub_row = ctk.CTkFrame(ctrl, fg_color="transparent")
        sub_row.grid(row=1, column=1, columnspan=3, padx=6, pady=(0, 10), sticky="ew")

        # ComboBox số kênh (V52): chọn sẵn hoặc GÕ SỐ BẤT KỲ 1-1000 rồi Enter.
        # CTkComboBox cho phép gõ tự do; mỗi lần chọn/gõ xong đều qua
        # _on_num_channels_changed để chuẩn hóa (kẹp 1-1000), lưu config và
        # cập nhật toàn bộ nhãn/nút ở các bước sau theo đúng số đó.
        self.cmb_num_channels = ctk.CTkComboBox(
            sub_row,
            values=self.CHANNEL_CHOICES,
            width=110,
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._on_num_channels_changed,
        )
        self.cmb_num_channels.set(str(getattr(self, "saved_num_channels", self.DEFAULT_NUM_CHANNELS)))
        self.cmb_num_channels.pack(side="left", padx=(0, 4))
        # Gõ tay rồi Enter / rời ô cũng áp dụng ngay (không chỉ khi bấm chọn sẵn).
        self.cmb_num_channels.bind("<Return>", self._on_num_channels_changed)
        self.cmb_num_channels.bind("<FocusOut>", self._on_num_channels_changed)
        self.lbl_num_channels_note = ctk.CTkLabel(
            sub_row,
            text=f"→ Chỉ tạo đúng {getattr(self, 'saved_num_channels', self.DEFAULT_NUM_CHANNELS)} kênh / PNG / video.",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#06d6a0",
        )
        self.lbl_num_channels_note.pack(side="left", padx=(0, 8))

        ctk.CTkLabel(sub_row, text="Tên chuẩn (MMDD_Tên_File_Vxx):", font=ctk.CTkFont(size=12, weight="bold"), text_color="#ffd166").pack(
            side="left", padx=(0, 6)
        )
        default_new_name = brain.format_mmdd_v02_name("Reels_Vo_Chong_Thau_Hieu_Nhau", auto_next_version=True) + ".json"
        self.ent_json_outname = ctk.CTkEntry(sub_row, width=250, font=ctk.CTkFont(size=12, weight="bold"))
        self.ent_json_outname.insert(0, default_new_name)
        self.ent_json_outname.pack(side="left", padx=(0, 4))

        ctk.CTkButton(
            sub_row,
            text="➕ V tiếp",
            width=68,
            height=36,
            fg_color="#d97706",
            hover_color="#b45309",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._on_bump_step1_version,
        ).pack(side="left", padx=(0, 4))

        self.btn_gen_json = ctk.CTkButton(
            sub_row,
            text="✨ AI Soạn JSON Mới",
            height=36,
            fg_color="#00b894",
            hover_color="#00997a",
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._on_generate_json_batch,
        )
        self.btn_gen_json.pack(side="left", padx=3)

        self.btn_gen_from_existing = ctk.CTkButton(
            sub_row,
            text="🔄 AI Soạn Từ JSON Có Sẵn (Đúng Số Kênh)",
            height=36,
            fg_color="#6c5ce7",
            hover_color="#5641e5",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._on_generate_json_from_existing,
        )
        self.btn_gen_from_existing.pack(side="left", padx=3)

        self.btn_pick_json = ctk.CTkButton(
            sub_row,
            text="📂 Mở JSON",
            height=36,
            fg_color="#2d3c56",
            hover_color="#3d5173",
            command=self._on_pick_existing_json,
        )
        self.btn_pick_json.pack(side="left", padx=3)

        self.btn_merge_jsons_step1 = ctk.CTkButton(
            sub_row,
            text="📚 Ghép Nhiều JSON Thành 1 Lô Lớn",
            height=36,
            fg_color="#e056fd",
            hover_color="#be2edd",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._on_merge_multiple_jsons_dialog,
        )
        self.btn_merge_jsons_step1.pack(side="left", padx=3)

        self.btn_dedup_prompts_step1 = ctk.CTkButton(
            sub_row,
            text="🔍 Khử Trùng Câu Lệnh Video",
            height=36,
            fg_color="#00a8ff",
            hover_color="#0097e6",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._on_audit_deduplicate_prompts,
        )
        self.btn_dedup_prompts_step1.pack(side="left", padx=3)

        self.btn_validate_json = ctk.CTkButton(
            sub_row,
            text="🛡️ Kiểm Định & Tự Chữa",
            height=36,
            fg_color="#e17055",
            hover_color="#c95d44",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._on_validate_and_heal_current_json,
        )
        self.btn_validate_json.pack(side="left", padx=3)

        self.btn_save_html_step1 = ctk.CTkButton(
            sub_row,
            text="💾 Tải .HTML",
            height=36,
            fg_color="#0984e3",
            hover_color="#0769b5",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._on_save_html_like_old_version,
        )
        self.btn_save_html_step1.pack(side="left", padx=3)

        # Dòng 2: Khung tuỳ chỉnh nhanh API Key ngay tại Bước 1 (thuận tiện tối đa cho người dùng)
        api_quick = ctk.CTkFrame(ctrl, fg_color="#1b263b", corner_radius=8, border_width=1, border_color="#f39c12")
        api_quick.grid(row=2, column=0, columnspan=4, padx=12, pady=(0, 10), sticky="ew")
        api_quick.grid_columnconfigure(1, weight=1)
        api_quick.grid_columnconfigure(3, weight=1)

        ctk.CTkLabel(
            api_quick,
            text="🔑 Gemini Key:",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#ffd166",
        ).grid(row=0, column=0, padx=(10, 4), pady=6, sticky="w")
        self.ent_step1_gemini = ctk.CTkEntry(api_quick, height=30, show="*", font=ctk.CTkFont(family="Consolas", size=12))
        self.ent_step1_gemini.insert(0, self.cfg.data.get("gemini_api_key", ""))
        self.ent_step1_gemini.grid(row=0, column=1, padx=4, pady=6, sticky="ew")

        ctk.CTkLabel(
            api_quick,
            text="🚀 DeepSeek Key:",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#a78bfa",
        ).grid(row=0, column=2, padx=(10, 4), pady=6, sticky="w")
        self.ent_step1_deepseek = ctk.CTkEntry(api_quick, height=30, show="*", font=ctk.CTkFont(family="Consolas", size=12))
        self.ent_step1_deepseek.insert(0, self.cfg.data.get("deepseek_api_key", ""))
        self.ent_step1_deepseek.grid(row=0, column=3, padx=4, pady=6, sticky="ew")

        def _toggle_step1_keys():
            cur = self.ent_step1_gemini.cget("show")
            ns = "" if cur == "*" else "*"
            self.ent_step1_gemini.configure(show=ns)
            self.ent_step1_deepseek.configure(show=ns)

        def _save_step1_keys():
            g = self.ent_step1_gemini.get().strip()
            d = self.ent_step1_deepseek.get().strip()
            self._sync_api_keys_Across_ui(g, d)
            self._on_save_and_test_api()

        ctk.CTkButton(
            api_quick,
            text="👁️ Hiện/Ẩn",
            width=85,
            height=30,
            fg_color="#374151",
            hover_color="#4b5563",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=_toggle_step1_keys,
        ).grid(row=0, column=4, padx=4, pady=6)

        ctk.CTkButton(
            api_quick,
            text="💾 Lưu & Test API",
            width=125,
            height=30,
            fg_color="#f39c12",
            hover_color="#d68910",
            text_color="#0b101a",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=_save_step1_keys,
        ).grid(row=0, column=5, padx=(4, 10), pady=6)

        # Dòng 3 (V53): PRESET NHÓM KÊNH — chọn 1 nhóm là AI viết đúng tinh thần,
        # gán bảng màu ưu tiên + hashtag riêng của Fanpage đó vào JSON.
        preset_box = ctk.CTkFrame(ctrl, fg_color="#1b263b", corner_radius=8, border_width=1, border_color="#e84393")
        preset_box.grid(row=3, column=0, columnspan=4, padx=12, pady=(0, 10), sticky="ew")
        preset_box.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            preset_box,
            text="🎭 Preset Nhóm Kênh:",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#f8a5d2",
        ).grid(row=0, column=0, padx=(10, 4), pady=8, sticky="w")

        _preset_names = [self.PRESET_NONE_LABEL] + [p["name"] for p in self.CHANNEL_PRESETS]
        _cur_preset = self.get_channel_preset()
        self.cmb_preset = ctk.CTkComboBox(
            preset_box,
            width=280,
            height=34,
            font=ctk.CTkFont(size=13, weight="bold"),
            values=_preset_names,
            command=self._on_preset_changed,
        )
        self.cmb_preset.set(_cur_preset["name"] if _cur_preset else self.PRESET_NONE_LABEL)
        self.cmb_preset.grid(row=0, column=1, padx=4, pady=8, sticky="w")

        ctk.CTkButton(
            preset_box,
            text="✏️ Đổi tên Fanpage",
            width=150,
            height=34,
            fg_color="#e84393",
            hover_color="#c2185b",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._on_edit_preset_fanpage,
        ).grid(row=0, column=2, padx=4, pady=8)

        ctk.CTkButton(
            preset_box,
            text="🎭 Áp Preset vào JSON đang chọn",
            width=230,
            height=34,
            fg_color="#6c5ce7",
            hover_color="#5849c4",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._on_apply_preset_to_current_json,
        ).grid(row=0, column=3, padx=(4, 10), pady=8)

        self.lbl_preset_detail = ctk.CTkLabel(
            preset_box,
            text="",
            font=ctk.CTkFont(size=12),
            text_color="#c6d4e8",
            wraplength=1100,
            justify="left",
            anchor="w",
        )
        self.lbl_preset_detail.grid(row=1, column=0, columnspan=4, padx=12, pady=(0, 8), sticky="w")
        self._refresh_preset_detail()

        # Vùng chia 2 cột bên dưới: Trái = 6 Chủ đề AI gợi ý | Phải = Xem trước các kịch bản trong JSON
        body = ctk.CTkFrame(parent, fg_color="transparent")
        body.grid(row=2, column=0, sticky="nsew")
        body.grid_columnconfigure(0, weight=2)
        body.grid_columnconfigure(1, weight=3)
        body.grid_rowconfigure(0, weight=1)

        # Cột trái: Danh sách chủ đề gợi ý
        left_panel = ctk.CTkFrame(body, fg_color="#141c2b", corner_radius=10)
        left_panel.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        left_panel.grid_rowconfigure(1, weight=1)
        left_panel.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            left_panel,
            text="💡 6 CHỦ ĐỀ TRIỆU VIEW DO AI ĐỀ XUẤT (Bấm 'Chọn' để nạp):",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#7fe0a0",
        ).grid(row=0, column=0, padx=12, pady=8, sticky="w")

        self.topics_scroll = ctk.CTkScrollableFrame(left_panel, fg_color="#0f1522")
        self.topics_scroll.grid(row=1, column=0, sticky="nsew", padx=8, pady=(0, 8))
        self.topics_scroll.grid_columnconfigure(0, weight=1)

        # Hiển thị sẵn 6 chủ đề gợi ý ban đầu
        self._render_topic_cards(brain.FALLBACK_TOPIC_BANK)

        # Cột phải: Nội dung & kết quả kiểm định file JSON đang chọn
        right_panel = ctk.CTkFrame(body, fg_color="#141c2b", corner_radius=10)
        right_panel.grid(row=0, column=1, sticky="nsew")
        right_panel.grid_rowconfigure(1, weight=1)
        right_panel.grid_columnconfigure(0, weight=1)

        self.lbl_json_preview_title = ctk.CTkLabel(
            right_panel,
            text="📋 XEM TRƯỚC KỊCH BẢN TRONG FILE JSON ĐANG CHỌN:",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#48d2ff",
        )
        self.lbl_json_preview_title.grid(row=0, column=0, padx=12, pady=8, sticky="w")

        self.txt_json_preview = ctk.CTkTextbox(
            right_panel, font=ctk.CTkFont(family="Consolas", size=13), fg_color="#070b12"
        )
        self.txt_json_preview.grid(row=1, column=0, sticky="nsew", padx=10, pady=(0, 10))
        self._setup_colored_textbox_tags(self.txt_json_preview, font_size=13)

    def _render_topic_cards(self, topics: list):
        for w in self.topics_scroll.winfo_children():
            w.destroy()
        for idx, t in enumerate(topics, 1):
            card = ctk.CTkFrame(self.topics_scroll, fg_color="#192338", corner_radius=8)
            card.pack(fill="x", padx=4, pady=5)
            title_txt = f"{idx}. [{t.get('diem_du_bao', 95)}đ] {t.get('tieu_de_mau', '')}"
            ctk.CTkLabel(
                card,
                text=title_txt,
                font=ctk.CTkFont(size=12, weight="bold"),
                text_color="#ffd200",
                anchor="w",
            ).pack(fill="x", padx=10, pady=(6, 2))
            ctk.CTkLabel(
                card,
                text=f"📌 Chủ đề: {t.get('chu_de', '')}\n🧭 Góc nhìn: {t.get('goc_nhin', '')} — {t.get('ly_do_hot', '')}",
                font=ctk.CTkFont(size=11),
                text_color="#c6d4e8",
                wraplength=360,
                justify="left",
                anchor="w",
            ).pack(fill="x", padx=10, pady=2)
            btn_use = ctk.CTkButton(
                card,
                text=f"🎯 Chọn Chủ Đề Này Để Soạn {self.get_num_channels()} Kênh",
                height=28,
                fg_color="#0984e3",
                hover_color="#0769b5",
                font=ctk.CTkFont(size=11, weight="bold"),
                command=lambda ch=t.get("chu_de", ""): self._use_topic(ch),
            )
            btn_use.pack(padx=10, pady=(4, 8), anchor="e")

    def _use_topic(self, topic_text: str):
        self.ent_topic.delete(0, "end")
        self.ent_topic.insert(0, topic_text)
        v02_name = brain.format_mmdd_v02_name(topic_text, auto_next_version=True)
        self.ent_json_outname.delete(0, "end")
        self.ent_json_outname.insert(0, f"{v02_name}.json")
        self._append_step_log(f"🎯 Đã chọn chủ đề & đặt tên chuẩn Version mới: {v02_name}.json", "step")

    def _on_bump_step1_version(self):
        cur_name = self.ent_json_outname.get().strip() or self.ent_topic.get().strip() or "Reels_Vo_Chong_Thau_Hieu_Nhau"
        bumped = brain.bump_version_name(cur_name, delta=1)
        self.ent_json_outname.delete(0, "end")
        self.ent_json_outname.insert(0, f"{bumped}.json")
        self._set_status(1.0, f"🔢 Đã cập nhật thời gian MMDD & nâng sang phiên bản tiếp theo: {bumped}.json (Giữ nguyên các phiên bản trước)")

    def _on_hunt_topics(self):
        # Săn chủ đề theo đúng tinh thần của preset đang chọn (nếu có).
        hint = self._preset_topic(self.ent_topic.get().strip())
        self.btn_hunt_topics.configure(state="disabled", text="⏳ Đang săn chủ đề...")
        self._set_status(0.3, "🔍 AI đang phân tích Nhật ký học tập & săn 6 chủ đề triệu view...")

        def _worker():
            topics, prov = brain.discover_topics_with_ai(self.ai_client, self.diary, hint)

            def _done():
                # Lưu lại để đổi số kênh sau đó vẽ lại thẻ mà không mất chủ đề đã săn.
                self.discovered_topics = topics
                self._render_topic_cards(topics)
                self.btn_hunt_topics.configure(state="normal", text="🔍 AI Tự Săn 6 Chủ Đề Mới")
                self._set_status(1.0, f"✅ Đã săn 6 chủ đề mới từ: {prov}")
                self._refresh_global_status()
                self._refresh_step5_diary_ui()

            self.after(0, _done)

        threading.Thread(target=_worker, daemon=True).start()

    def _on_generate_json_batch(self):
        topic = self.ent_topic.get().strip() or "Cổ nhân dạy giữ phúc khí, bình an gia đạo và sức khỏe cuối năm"
        # Preset (V53): AI nhận tinh thần/màu/hashtag của nhóm kênh qua topic.
        topic = self._preset_topic(topic)
        n_ch = self.get_num_channels()  # Số kênh duy nhất lấy từ ComboBox Bước 1
        raw_name = self.ent_json_outname.get().strip() or topic
        unified_v02 = brain.format_mmdd_v02_name(raw_name, auto_next_version=True)
        self.ent_json_outname.delete(0, "end")
        self.ent_json_outname.insert(0, f"{unified_v02}.json")
        out_path = BASE_DIR / f"{unified_v02}.json"
        batch_dir = BASE_DIR / unified_v02

        self.btn_gen_json.configure(state="disabled", text="⏳ AI Đang Soạn...")

        def _worker():
            try:
                payload, prov = brain.generate_full_v02_batch(
                    self.ai_client,
                    self.diary,
                    topic=topic,
                    num_channels=n_ch,
                    progress_cb=self._set_status,
                )
                # BÁO RÕ KHI AI KHÔNG TRẢ LỜI (sửa 18/11): prov vẫn là kho nội
                # tại nghĩa toàn bộ lô dựng từ kho mẫu cũ, nội dung sẽ lặp lại.
                if "Kho Tri Thức Nội Tại" in str(prov):
                    self._append_step_log(
                        f"⚠️ AI trực tuyến không trả lời ({prov}) — lô này dựng từ kho nội tại nên nội dung có thể lặp lại bài cũ. Kiểm tra DeepSeek/Gemini rồi chạy lại để có bài mới.",
                        "warn",
                    )
                # CHỐT CHẶN ĐÚNG N (V52): brain đã cắt [:n_ch], nhưng nếu AI/brain
                # trả thừa thì cắt lại ở đây TRƯỚC KHI ghi file — không bao giờ
                # để JSON chứa thừa. Thiếu thì giữ nguyên, không tự chế thêm.
                payload, actual_n, removed_n, short_n = self._enforce_exact_items(payload, n_ch)
                if removed_n:
                    self._append_step_log(f"✂️ AI trả thừa {removed_n} bài — đã cắt về đúng {actual_n} kênh đã chọn, không tạo thừa.", "warn")
                if short_n:
                    self._append_step_log(f"⚠️ AI chỉ trả được {actual_n}/{n_ch} kênh — giữ đúng {actual_n} bài thật, không tự chế thêm bài trùng.", "warn")
                self.effective_num_channels = actual_n
                # Preset (V53): gán lại bảng màu + hashtag + Fanpage vào JSON.
                # Bắt buộc làm ở Studio vì brain.strict_normalize ghi đè palette
                # và caption nào cũng gắn bộ hashtag chung #CoNhanDay...
                payload, _preset_n = self._apply_preset_to_payload(payload)
                json_str = json.dumps(payload, ensure_ascii=False, indent=2)
                out_path.write_text(json_str, encoding="utf-8")
                batch_dir.mkdir(parents=True, exist_ok=True)
                (batch_dir / f"{unified_v02}.json").write_text(json_str, encoding="utf-8")
                ok, val_msg = brain.validate_json_file(out_path)
                # Tạo luôn file HTML nhúng sẵn theo đúng tên chuẩn MMDD_Tên_V02.html ở cả thư mục gốc và thư mục Lô
                html_ready = BASE_DIR / f"{unified_v02}.html"
                brain.build_embedded_html_v50(
                    brain.HTML_TEMPLATE_FILE,
                    json_str,
                    html_ready,
                    folder_v02_name=unified_v02,
                )
                shutil.copy2(html_ready, batch_dir / f"{unified_v02}.html")
                self.diary.sync_existing_json_batches()
                self.diary.add_log(
                    "TAO_LO_JSON_MOI",
                    f"Tạo {out_path.name} (đúng {actual_n}/{n_ch} kênh đã chọn) qua {prov} — Kiểm định: {'SẠCH 0 LỖI' if ok else 'Đã chuẩn hóa'}",
                )

                def _done():
                    self.current_json_path = out_path
                    self.current_batch_dir = batch_dir
                    self.btn_gen_json.configure(state="normal", text="✨ AI Soạn Trọn Bộ JSON V02 (0 Lỗi)")
                    self._load_json_into_step1_preview(out_path, val_msg)
                    self._refresh_global_status()
                    self._refresh_step2_info()
                    self._refresh_step3_prompts()
                    self._refresh_step4_folder_stats()
                    self._refresh_step5_diary_ui()
                    self._set_status(1.0, f"✅ Đã tạo xong {out_path.name} & Folder [{unified_v02}] — đúng {actual_n} kênh (0 lỗi ❌)")

                self.after(0, _done)
            except Exception as e:
                import traceback
                traceback.print_exc()
                err_msg = str(e)

                def _on_err(msg=err_msg):
                    self.btn_gen_json.configure(state="normal", text="✨ AI Soạn Trọn Bộ JSON V02 (0 Lỗi)")
                    self._set_status(0, f"❌ Lỗi tạo JSON: {msg}")
                    self._append_step_log(f"❌ Lỗi tạo JSON: {msg}", "err")

                self.after(0, _on_err)

        threading.Thread(target=_worker, daemon=True).start()

    def _on_generate_json_from_existing(self):
        """[V51 / V03] Soạn bộ JSON đúng số lượng kênh yêu cầu từ 1 JSON có sẵn."""
        src_path = self.current_json_path
        if not src_path or not src_path.exists():
            fp = filedialog.askopenfilename(
                initialdir=str(BASE_DIR),
                title="Chọn file JSON nguồn để AI soạn đúng số lượng kênh",
                filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
            )
            if not fp:
                return
            src_path = Path(fp)
            self.current_json_path = src_path

        n_ch = self.get_num_channels()  # Số kênh duy nhất lấy từ ComboBox Bước 1

        # Tạo tên phiên bản mới MMDD_Tên_Vxx
        unified_v02 = brain.format_mmdd_v02_name(src_path.stem, auto_next_version=True)
        self.ent_json_outname.delete(0, "end")
        self.ent_json_outname.insert(0, f"{unified_v02}.json")
        out_path = BASE_DIR / f"{unified_v02}.json"
        batch_dir = BASE_DIR / unified_v02

        if hasattr(self, "btn_gen_from_existing"):
            self.btn_gen_from_existing.configure(state="disabled", text=f"⏳ AI Đang Soạn {n_ch} Kênh...")

        def _worker():
            try:
                # Preset (V53): brain có tham số custom_topic — đưa tinh thần
                # của preset vào đó để AI bổ sung bài mới đúng giọng nhóm kênh.
                _base_topic = self.ent_topic.get().strip() if hasattr(self, "ent_topic") else ""
                payload, prov = brain.generate_batch_from_existing_json(
                    self.ai_client,
                    self.diary,
                    source_json_path_or_data=src_path,
                    target_num_channels=n_ch,
                    custom_topic=self._preset_topic(_base_topic),
                    progress_cb=self._set_status,
                )
                # BÁO RÕ NỘI DUNG KẾ THỪA (sửa 18/11): JSON nguồn có >= số kênh
                # đã chọn thì brain chỉ lấy lại nguyên N bài đầu của JSON nguồn,
                # KHÔNG viết bài mới — tránh tưởng AI đã soạn nội dung mới.
                _src_n = self._count_json_items(src_path)
                if _src_n >= n_ch:
                    self._append_step_log(
                        f"ℹ️ JSON nguồn có {_src_n} bài ≥ {n_ch} kênh đã chọn — JSON mới lấy lại nguyên {n_ch} bài đầu của JSON nguồn, KHÔNG viết bài mới. Muốn nội dung mới thì dùng nút 'AI Soạn Trọn Bộ JSON' ở Bước 1.",
                        "warn",
                    )
                elif "Kế Thừa" in str(prov):
                    self._append_step_log(
                        f"⚠️ AI trực tuyến không trả lời ({prov}) — phần bổ sung dựng từ kho nội tại nên có thể lặp lại bài cũ. Kiểm tra DeepSeek/Gemini rồi chạy lại để có bài mới.",
                        "warn",
                    )
                # CHỐT CHẶN ĐÚNG N (V52): cắt thừa trước khi ghi file, thiếu thì giữ nguyên.
                payload, actual_n, removed_n, short_n = self._enforce_exact_items(payload, n_ch)
                if removed_n:
                    self._append_step_log(f"✂️ AI trả thừa {removed_n} bài — đã cắt về đúng {actual_n} kênh đã chọn, không tạo thừa.", "warn")
                if short_n:
                    self._append_step_log(f"⚠️ AI chỉ trả được {actual_n}/{n_ch} kênh — giữ đúng {actual_n} bài thật, không tự chế thêm bài trùng.", "warn")
                self.effective_num_channels = actual_n
                # Preset (V53): gán lại bảng màu + hashtag + Fanpage vào JSON.
                payload, _preset_n = self._apply_preset_to_payload(payload)
                json_str = json.dumps(payload, ensure_ascii=False, indent=2)
                out_path.write_text(json_str, encoding="utf-8")
                batch_dir.mkdir(parents=True, exist_ok=True)
                (batch_dir / f"{unified_v02}.json").write_text(json_str, encoding="utf-8")
                ok, val_msg = brain.validate_json_file(out_path)

                html_ready = BASE_DIR / f"{unified_v02}.html"
                brain.build_embedded_html_v50(
                    brain.HTML_TEMPLATE_FILE,
                    json_str,
                    html_ready,
                    folder_v02_name=unified_v02,
                )
                shutil.copy2(html_ready, batch_dir / f"{unified_v02}.html")
                self.diary.sync_existing_json_batches()
                self.diary.add_log(
                    "TAO_JSON_TU_NGUON_CO_SAN",
                    f"Từ {src_path.name} -> Tạo {out_path.name} (đúng {actual_n}/{n_ch} kênh đã chọn) qua {prov} — Kiểm định: {'SẠCH 0 LỖI' if ok else 'Đã chuẩn hóa'}",
                )

                def _done():
                    self.current_json_path = out_path
                    self.current_batch_dir = batch_dir
                    if hasattr(self, "btn_gen_from_existing"):
                        self.btn_gen_from_existing.configure(state="normal", text="🔄 AI Soạn Từ JSON Có Sẵn (Đúng Số Kênh)")
                    self._load_json_into_step1_preview(out_path, val_msg)
                    self._refresh_global_status()
                    self._refresh_step2_info()
                    self._refresh_step3_prompts()
                    self._refresh_step4_folder_stats()
                    self._refresh_step5_diary_ui()
                    self._set_status(1.0, f"✅ Đã soạn xong đúng {actual_n} kênh từ {src_path.name} -> {out_path.name} (0 lỗi ❌)")

                self.after(0, _done)
            except Exception as e:
                import traceback
                traceback.print_exc()
                err_msg = str(e)

                def _on_err(msg=err_msg):
                    if hasattr(self, "btn_gen_from_existing"):
                        self.btn_gen_from_existing.configure(state="normal", text="🔄 AI Soạn Từ JSON Có Sẵn (Đúng Số Kênh)")
                    self._set_status(0, f"❌ Lỗi soạn từ JSON cũ: {msg}")
                    self._append_step_log(f"❌ Lỗi soạn từ JSON cũ: {msg}", "err")

                self.after(0, _on_err)

        threading.Thread(target=_worker, daemon=True).start()

    def _on_pick_existing_json(self):
        fp = filedialog.askopenfilename(
            initialdir=str(BASE_DIR),
            title="Chọn file JSON kịch bản Reels",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
        )
        if fp:
            self.current_json_path = Path(fp)
            exact_dir = BASE_DIR / self.current_json_path.stem
            if exact_dir.exists() and exact_dir.is_dir():
                self.current_batch_dir = exact_dir
            else:
                unified_v02 = brain.format_mmdd_v02_name(self.current_json_path.stem, update_date_on_upgrade=False)
                self.current_batch_dir = BASE_DIR / unified_v02
            next_v_name = brain.format_mmdd_v02_name(self.current_json_path.stem, auto_next_version=True)
            self.ent_json_outname.delete(0, "end")
            self.ent_json_outname.insert(0, f"{next_v_name}.json")
            # Mở JSON có sẵn = đồng bộ ComboBox theo đúng số bài trong file đó.
            self._sync_num_channels_from_json(self.current_json_path)
            self._load_json_into_step1_preview(self.current_json_path)
            self._refresh_global_status()
            self._refresh_step2_info()
            self._refresh_step3_prompts()
            self._refresh_step4_folder_stats()

    def _on_validate_and_heal_current_json(self):
        if not self.current_json_path.exists():
            return
        ok, val_msg = brain.validate_json_file(self.current_json_path)
        if not ok:
            # Lưu trữ phiên bản trước rồi mới tạo phiên bản nâng cấp tiếp theo (V02 -> V03...)
            raw = json.loads(self.current_json_path.read_text(encoding="utf-8"))
            items = raw.get("items", raw) if isinstance(raw, dict) else raw
            healed = brain.strict_normalize_and_heal_v02(items, diary=self.diary)
            next_name = brain.format_mmdd_v02_name(self.current_json_path.stem, auto_next_version=True)
            new_path = BASE_DIR / f"{next_name}.json"
            new_path.write_text(
                json.dumps(healed, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            self.current_json_path = new_path
            ok, val_msg = brain.validate_json_file(self.current_json_path)
            self.diary.add_log("TU_CHUA_LOI_JSON", f"Đã lưu trữ bản cũ & nâng cấp sang {self.current_json_path.name} -> Sạch 100%")
            self._sync_num_channels_from_json(self.current_json_path, log_it=False)
            # Preset (V53): bước chữa của brain viết lại caption/palette về
            # mặc định chung nên phải gán lại preset cho file mới chữa xong.
            self._apply_preset_to_json_file(self.current_json_path)
        self._load_json_into_step1_preview(self.current_json_path, val_msg)
        self._set_status(1.0, f"🛡️ Kiểm định {self.current_json_path.name}: {'Đạt chuẩn 0 lỗi ❌' if ok else 'Đã kiểm tra'}")

    def _load_json_into_step1_preview(self, json_path: Path, val_report: str = ""):
        self.txt_json_preview.delete("1.0", "end")
        if not json_path.exists():
            self.txt_json_preview.insert("end", f"⚠️ Không tìm thấy file: {json_path}")
            return
        try:
            raw = json.loads(json_path.read_text(encoding="utf-8"))
            items = raw.get("items", raw) if isinstance(raw, dict) else raw
            if not val_report:
                _, val_report = brain.validate_json_file(json_path)
            self.lbl_json_preview_title.configure(
                text=f"📋 ĐANG CHỌN: {json_path.name} ({len(items)} kênh)"
            )
            lines_out = [
                f"==========================================================================",
                f"📄 FILE JSON: {json_path.name}",
                f"🛡️ KẾT QUẢ KIỂM ĐỊNH V02/V50: {val_report}",
                f"==========================================================================\n",
            ]
            for idx, it in enumerate(items, 1):
                t = " / ".join(it.get("title", []))
                pal = it.get("palette", "")
                n_l = len(it.get("lines", []))
                lines_out.append(
                    f"[{idx:02d}] {it.get('out', '')} | Màu: {pal} | {n_l} dòng\n"
                    f"     🎯 Tiêu đề : {t}\n"
                    f"     💡 Thân bài: {'  ||  '.join(it.get('lines', [])[:3])} ...\n"
                    f"     🌸 Câu chốt: {it.get('outro', '')}   |   CTA: {it.get('sig', '')}\n"
                    f"--------------------------------------------------------------------------"
                )
            self.txt_json_preview.insert("end", "\n".join(lines_out))
        except Exception as e:
            self.txt_json_preview.insert("end", f"❌ Lỗi đọc file JSON: {e}")

    # =========================================================================
    # TAB 2: XUẤT TỰ ĐỘNG ẢNH PNG V50 & TẠO THƯ MỤC LÔ MỚI (BƯỚC 2) — số ảnh theo ComboBox Bước 1
    # =========================================================================
    def _build_tab2_v50_png(self, parent):
        parent.grid_columnconfigure(0, weight=3)
        parent.grid_columnconfigure(1, weight=2)
        parent.grid_rowconfigure(1, weight=1)

        hdr = ctk.CTkFrame(parent, fg_color="#161f30", corner_radius=10)
        hdr.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        self.lbl_step2_title = ctk.CTkLabel(
            hdr,
            text=f"🎨 BƯỚC 2: XUẤT TỰ ĐỘNG {getattr(self, 'saved_num_channels', self.DEFAULT_NUM_CHANNELS)} ẢNH CHỮ PNG V50 (1080×1920) & ĐÓNG GÓI THƯ MỤC LÔ MỚI",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color="#ffd200",
        )
        self.lbl_step2_title.pack(padx=14, pady=(10, 2), anchor="w")
        self.lbl_step2_sub = ctk.CTkLabel(
            hdr,
            text="Không cần copy/dán JSON! Bấm 1 nút bên dưới để Engine V50 tự vẽ đúng số ảnh PNG đã chọn + lưu HTML + JSON vào thẳng thư mục lô mới.",
            font=ctk.CTkFont(size=12),
            text_color="#9fb3c8",
        )
        self.lbl_step2_sub.pack(padx=14, pady=(0, 10), anchor="w")

        # Cột trái: Điều khiển xuất PNG & danh sách file đã xuất
        left_box = ctk.CTkFrame(parent, fg_color="#141c2b", corner_radius=10)
        left_box.grid(row=1, column=0, sticky="nsew", padx=(0, 8))
        left_box.grid_rowconfigure(3, weight=1)
        left_box.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(left_box, text="📁 Thư mục Lô xuất ra:", font=ctk.CTkFont(size=13, weight="bold")).grid(
            row=0, column=0, padx=12, pady=12, sticky="w"
        )
        self.ent_batch_dir = ctk.CTkEntry(left_box, height=36)
        self.ent_batch_dir.grid(row=0, column=1, padx=6, pady=12, sticky="ew")

        btn_choose_dir = ctk.CTkButton(
            left_box,
            text="📂 Đổi Thư Mục",
            width=120,
            height=36,
            fg_color="#2d3c56",
            command=self._on_pick_batch_dir,
        )
        btn_choose_dir.grid(row=0, column=2, padx=10, pady=12)

        # Nút lớn 1-Click Xuất Tự Động PNG (số ảnh theo ComboBox Bước 1 / JSON đang chọn)
        self.btn_auto_png = ctk.CTkButton(
            left_box,
            text=f"🚀 BẤM 1 CLICK: TỰ ĐỘNG VẼ {getattr(self, 'saved_num_channels', self.DEFAULT_NUM_CHANNELS)} ẢNH PNG V50 + TẠO FOLDER LÔ MỚI (NGẦM 100%)",
            height=52,
            corner_radius=10,
            fg_color="#00b894",
            hover_color="#00997a",
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self._on_run_step2_auto_png,
        )
        self.btn_auto_png.grid(row=1, column=0, columnspan=3, padx=12, pady=(2, 8), sticky="ew")

        # Hàng nút phụ: Mở trình duyệt V50 chỉnh tay / Mở folder
        action_row = ctk.CTkFrame(left_box, fg_color="transparent")
        action_row.grid(row=2, column=0, columnspan=3, padx=12, pady=(0, 8), sticky="ew")

        ctk.CTkButton(
            action_row,
            text="🌐 Mở Giao Diện Chữ V50 Trên Trình Duyệt (Đã Nhúng Sẵn JSON)",
            height=36,
            fg_color="#0984e3",
            command=self._on_open_embedded_html_in_browser,
        ).pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            action_row,
            text="💾 Tải Về File .HTML Kèm Dữ Liệu (Giống Bản Cũ)",
            height=36,
            fg_color="#f59e0b",
            hover_color="#d97706",
            text_color="#0b101a",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._on_save_html_like_old_version,
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            action_row,
            text="📚 Ghép Nhiều JSON (Hàng Trăm PNG)",
            height=36,
            fg_color="#e056fd",
            hover_color="#be2edd",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._on_merge_multiple_jsons_dialog,
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            action_row,
            text="📂 Mở Thư Mục Lô Này",
            height=36,
            fg_color="#2d3c56",
            command=self._on_open_current_batch_dir,
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            action_row,
            text="➕ Tăng Version (V02→V03→V04)",
            height=36,
            fg_color="#e17055",
            hover_color="#c95d44",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._on_bump_batch_version,
        ).pack(side="left", padx=6)

        self.txt_step2_log = ctk.CTkTextbox(
            left_box, font=ctk.CTkFont(family="Consolas", size=13), fg_color="#070b12"
        )
        self.txt_step2_log.grid(row=3, column=0, columnspan=3, sticky="nsew", padx=12, pady=(0, 12))
        self._setup_colored_textbox_tags(self.txt_step2_log, font_size=13)

        # Cột phải: Xem trước trực tiếp ảnh PNG trên giao diện
        right_box = ctk.CTkFrame(parent, fg_color="#141c2b", corner_radius=10)
        right_box.grid(row=1, column=1, sticky="nsew")
        right_box.grid_rowconfigure(1, weight=1)
        right_box.grid_columnconfigure(0, weight=1)

        top_pv = ctk.CTkFrame(right_box, fg_color="transparent")
        top_pv.grid(row=0, column=0, sticky="ew", padx=10, pady=8)

        ctk.CTkLabel(
            top_pv,
            text="👁️ XEM TRƯỚC ẢNH PNG V50:",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#48d2ff",
        ).pack(side="left")

        self.cmb_png_preview = ctk.CTkComboBox(
            top_pv, width=220, values=["Chưa có ảnh PNG"], command=self._on_select_png_preview
        )
        self.cmb_png_preview.pack(side="right")

        self.lbl_png_canvas = ctk.CTkLabel(
            right_box,
            text="Ảnh PNG Overlay (1080×1920)\nsẽ hiển thị xem trước tại đây",
            fg_color="#0b101a",
            corner_radius=8,
        )
        self.lbl_png_canvas.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 12))

    def _refresh_step2_info(self):
        self.ent_batch_dir.delete(0, "end")
        self.ent_batch_dir.insert(0, str(self.current_batch_dir))
        self.txt_step2_log.delete("1.0", "end")
        pngs = sorted(self.current_batch_dir.glob("*.png")) if self.current_batch_dir.exists() else []
        self.txt_step2_log.insert(
            "end",
            f"📌 File JSON nguồn : {self.current_json_path}\n"
            f"📁 Thư mục Lô đích : {self.current_batch_dir}\n"
            f"🖼️ Số ảnh PNG hiện có trong thư mục Lô: {len(pngs)} ảnh\n"
            f"------------------------------------------------------------\n",
        )
        # Hiện rõ số bài của JSON + cảnh báo lệch với ComboBox (sửa 18/11).
        try:
            _n_combo = self.get_num_channels()
            _n_json = self._count_json_items(self.current_json_path) if getattr(self, "current_json_path", None) else 0
        except Exception:
            _n_combo, _n_json = 0, 0
        self.txt_step2_log.insert("end", f"📄 Số bài trong JSON nguồn: {_n_json} bài\n")
        if _n_json > 0 and _n_combo != _n_json:
            self.txt_step2_log.insert(
                "end",
                f"⚠️ ComboBox đang chọn {_n_combo} kênh nhưng JSON có {_n_json} bài — nút vẽ PNG sẽ bị chặn, chạy lại Bước 1 để soạn JSON đúng {_n_combo} kênh trước.\n",
            )
        if pngs:
            for p in pngs:
                self.txt_step2_log.insert("end", f"  ✅ {p.name} ({p.stat().st_size // 1024} KB)\n")
            names = [p.name for p in pngs]
            self.cmb_png_preview.configure(values=names)
            self.cmb_png_preview.set(names[0])
            self._on_select_png_preview(names[0])
        else:
            self.cmb_png_preview.configure(values=["Chưa có ảnh PNG"])
            self.cmb_png_preview.set("Chưa có ảnh PNG")

    def _on_select_png_preview(self, filename: str):
        p = self.current_batch_dir / filename
        if not p.exists():
            return
        try:
            pil_img = Image.open(p)
            self.preview_ctk_image = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=(290, 515))
            self.lbl_png_canvas.configure(image=self.preview_ctk_image, text="")
        except Exception:
            pass

    def _on_pick_batch_dir(self):
        d = filedialog.askdirectory(initialdir=str(BASE_DIR), title="Chọn thư mục chứa Lô sản xuất")
        if d:
            self.current_batch_dir = Path(d)
            self._refresh_global_status()
            self._refresh_step2_info()
            self._refresh_step3_prompts()
            self._refresh_step4_folder_stats()

    def _on_run_step2_auto_png(self):
        # CHẶN LỆCH SỐ KÊNH (sửa 18/11): nút vẽ hiển thị số trên ComboBox,
        # nhưng engine vẽ theo độ dài thật của JSON đang mở. Nếu hai số lệch
        # nhau thì DỪNG và báo rõ, không âm thầm vẽ theo JSON cũ.
        n_combo = self.get_num_channels()
        n_json = self._count_json_items(self.current_json_path) if getattr(self, "current_json_path", None) else 0
        msg_block = self._step2_mismatch_message(n_combo, n_json)
        if msg_block:
            try:
                messagebox.showwarning("Số kênh chưa khớp JSON", msg_block)
            except Exception:
                pass
            self._append_step_log(
                f"⛔ Bước 2 bị chặn: ComboBox {n_combo} kênh ≠ JSON {n_json} bài — chạy lại Bước 1 để soạn JSON đúng {n_combo} kênh trước.",
                "err",
            )
            self._set_status(0, f"⛔ Bước 2 bị chặn: JSON đang mở có {n_json} bài, khác số {n_combo} kênh đã chọn.")
            try:
                self._refresh_step2_info()
            except Exception:
                pass
            return
        raw_dir_str = self.ent_batch_dir.get().strip() or str(self.current_batch_dir)
        raw_path = Path(raw_dir_str)
        unified_v02_name = brain.format_mmdd_v02_name(raw_path.name or self.current_json_path.stem)
        target_dir = (raw_path.parent if raw_path.parent != Path("") else BASE_DIR) / unified_v02_name
        self.current_batch_dir = target_dir
        self.ent_batch_dir.delete(0, "end")
        self.ent_batch_dir.insert(0, str(target_dir))
        # Số PNG phải vẽ = độ dài thật của JSON đang chọn (đã cắt đúng N ở Bước 1).
        n_png = self.get_effective_num_channels()
        self.effective_num_channels = n_png
        # Dọn PNG thừa của lô cũ TRƯỚC khi vẽ: engine V50 chỉ kiểm tra "đủ PNG
        # theo JSON" rồi bỏ qua vẽ lại, nó không xóa PNG thừa — nếu không dọn,
        # lô 5 bài chạy trên folder cũ 42 PNG sẽ còn 37 ảnh thừa để Bước 4 ghép.
        stale = self._cleanup_stale_batch_files(target_dir, n_png, clean_png=True, clean_mp4=False, clean_output=False)
        if stale:
            self._append_step_log(f"🧹 Bước 2: đã xóa {len(stale)} ảnh PNG thừa của lô cũ (chỉ giữ đúng {n_png}): {', '.join(stale[:8])}{'...' if len(stale) > 8 else ''}", "warn")
        self.btn_auto_png.configure(state="disabled", text=f"⏳ Đang vẽ {n_png} ảnh PNG từ Engine V50...")

        def _worker():
            ok, msg = brain.auto_render_pngs_via_v50_engine(
                self.current_json_path,
                target_dir,
                copy_scripts=True,
                progress_cb=self._set_status,
            )
            # Kiểm chứng sau khi vẽ: đếm lại, thừa thì xóa, thiếu thì báo rõ.
            pngs_after = sorted(target_dir.glob("*.png")) if target_dir.exists() else []
            stale_after = self._cleanup_stale_batch_files(target_dir, n_png, clean_png=True, clean_mp4=False, clean_output=False)
            pngs_after = sorted(target_dir.glob("*.png")) if target_dir.exists() else []
            if stale_after:
                self._append_step_log(f"🧹 Bước 2: sau khi vẽ còn thừa {len(stale_after)} PNG — đã xóa, chỉ giữ đúng {n_png}.", "warn")
            if len(pngs_after) != n_png:
                ok = False
                msg = f"⚠️ Bước 2 vẽ được {len(pngs_after)}/{n_png} ảnh PNG (thiếu {n_png - len(pngs_after)} — kiểm tra lại JSON/Engine, không tự vẽ thêm)."
            else:
                msg = f"✅ Bước 2 đã vẽ đúng {n_png}/{n_png} ảnh PNG."
            self.diary.add_log("XUAT_PNG_V50", msg)

            def _done(n_png=n_png, ok=ok, msg=msg):
                self.btn_auto_png.configure(
                    state="normal",
                    text=f"🚀 BẤM 1 CLICK: TỰ ĐỘNG VẼ {n_png} ẢNH PNG V50 + TẠO FOLDER LÔ MỚI (NGẦM 100%)",
                )
                self._refresh_global_status()
                self._refresh_step2_info()
                self._refresh_step3_prompts()
                self._refresh_step4_folder_stats()
                self._refresh_step5_diary_ui()
                self._set_status(1.0 if ok else 0.0, f"{'✅' if ok else '⚠️'} {msg}")

            self.after(0, _done)

        threading.Thread(target=_worker, daemon=True).start()

    # Bí danh tương thích ngược cho hộp thoại ghép nhiều JSON
    _on_auto_render_v50_pngs = _on_run_step2_auto_png

    def _on_open_embedded_html_in_browser(self):
        unified_v02 = brain.format_mmdd_v02_name(self.current_batch_dir.name or self.current_json_path.stem)
        out_html = self.current_batch_dir / f"{unified_v02}.html"
        if not out_html.exists():
            out_html = BASE_DIR / f"{unified_v02}.html"
        if self.current_json_path.exists():
            self.current_batch_dir.mkdir(parents=True, exist_ok=True)
            out_html = self.current_batch_dir / f"{unified_v02}.html"
            brain.build_embedded_html_v50(
                brain.HTML_TEMPLATE_FILE,
                self.current_json_path.read_text(encoding="utf-8"),
                out_html,
                folder_v02_name=unified_v02,
            )
            shutil.copy2(out_html, BASE_DIR / f"{unified_v02}.html")
        if out_html.exists():
            os.startfile(str(out_html))
            self._set_status(1.0, f"🌐 Đã mở file HTML kèm dữ liệu (Giống bản cũ): {out_html.name}")

    def _on_save_html_like_old_version(self):
        """Cho phép người dùng tải/lưu file .html kèm dữ liệu xuống máy tính giống hệt phiên bản cũ."""
        if not self.current_json_path or not self.current_json_path.exists():
            messagebox.showwarning("Chưa có dữ liệu JSON", "Vui lòng chọn hoặc tạo file JSON trước khi tải về file .HTML!")
            return
        unified_v02 = brain.format_mmdd_v02_name(
            self.current_batch_dir.name or self.current_json_path.stem,
            update_date_on_upgrade=False,
        )
        default_filename = f"{unified_v02}.html"
        save_fp = filedialog.asksaveasfilename(
            initialdir=str(self.current_batch_dir if self.current_batch_dir.exists() else BASE_DIR),
            initialfile=default_filename,
            defaultextension=".html",
            filetypes=[("HTML Files (Kèm dữ liệu V50)", "*.html"), ("All Files", "*.*")],
            title="Lưu / Tải về file .HTML kèm dữ liệu (Giống phiên bản cũ)",
        )
        if not save_fp:
            return
        target_html = Path(save_fp)
        json_str = self.current_json_path.read_text(encoding="utf-8")
        ok = brain.build_embedded_html_v50(
            brain.HTML_TEMPLATE_FILE,
            json_str,
            target_html,
            folder_v02_name=target_html.stem,
        )
        if ok:
            # Đồng bộ thêm 1 bản vào thư mục Lô để Auto Flow V20 và Ghép V16 luôn đọc được
            try:
                self.current_batch_dir.mkdir(parents=True, exist_ok=True)
                batch_html = self.current_batch_dir / target_html.name
                if batch_html.resolve() != target_html.resolve():
                    shutil.copy2(target_html, batch_html)
            except Exception:
                pass
            self._set_status(1.0, f"💾 Đã lưu file .HTML kèm dữ liệu (Giống bản cũ): {target_html.name}")
            if messagebox.askyesno(
                "Đã Tải Về File .HTML Thành Công",
                f"Đã lưu file .HTML kèm sẵn toàn bộ dữ liệu tại:\n{target_html}\n\n"
                "Bạn có muốn mở ngay file .HTML này trên trình duyệt giống phiên bản cũ không?",
            ):
                os.startfile(str(target_html))

    def _on_open_current_batch_dir(self):
        self.current_batch_dir.mkdir(parents=True, exist_ok=True)
        os.startfile(str(self.current_batch_dir))

    def _on_bump_batch_version(self):
        """Tăng số thứ tự phiên bản Version tiếp theo: V02 -> V03 -> V04..."""
        cur_name = self.ent_batch_dir.get().strip() or self.current_batch_dir.name or self.current_json_path.stem
        next_v_name = brain.bump_version_name(Path(cur_name).name, delta=1)
        self.current_batch_dir = BASE_DIR / next_v_name
        self.ent_batch_dir.delete(0, "end")
        self.ent_batch_dir.insert(0, str(self.current_batch_dir))
        self.ent_json_outname.delete(0, "end")
        self.ent_json_outname.insert(0, f"{next_v_name}.json")
        self._refresh_global_status()
        self._refresh_step2_info()
        self._refresh_step4_folder_stats()
        self._set_status(1.0, f"🔢 Đã chuyển sang phiên bản tiếp theo: {next_v_name}")

    # =========================================================================
    # TAB 3: AUTO GOOGLE FLOW V20 + CHỌN FOLDER LỌC VIDEO THEO CHỦ ĐỀ (BƯỚC 3)
    # =========================================================================
    def _build_tab3_google_flow(self, parent):
        parent.grid_columnconfigure(0, weight=1)
        parent.grid_rowconfigure(2, weight=1)

        hdr = ctk.CTkFrame(parent, fg_color="#161f30", corner_radius=10)
        hdr.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        ctk.CTkLabel(
            hdr,
            text="🤖 BƯỚC 3: AUTO GOOGLE FLOW V20 (TỰ ĐỘNG DÁN CÂU LỆNH & CHỌN FOLDER LỌC VIDEO THEO CHỦ ĐỀ + SỐ KÊNH)",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color="#ffd200",
        ).pack(padx=14, pady=(10, 2), anchor="w")
        ctk.CTkLabel(
            hdr,
            text="1. Bấm 'Bắt đầu Chế độ Dán SPACE' -> 2. Click vào ô nhập Google Flow rồi nhấn SPACE -> 3. Bấm 'Chọn Folder & Lọc Video .MP4 Theo Chủ Đề + Số Kênh'.",
            font=ctk.CTkFont(size=12),
            text_color="#9fb3c8",
        ).pack(padx=14, pady=(0, 10), anchor="w")

        ctrl = ctk.CTkFrame(parent, fg_color="#141c2b", corner_radius=10)
        ctrl.grid(row=1, column=0, sticky="ew", pady=(0, 10))

        row1 = ctk.CTkFrame(ctrl, fg_color="transparent")
        row1.pack(fill="x", padx=12, pady=(10, 6))

        ctk.CTkLabel(row1, text="🎯 Dải câu cần chạy (Trống = Tất cả 1→N đã chọn, hoặc VD: 1-5, 3):", font=ctk.CTkFont(size=12, weight="bold")).pack(
            side="left", padx=(0, 8)
        )
        self.ent_flow_range = ctk.CTkEntry(row1, width=180, placeholder_text=f"1-{getattr(self, 'saved_num_channels', self.DEFAULT_NUM_CHANNELS)} (Tất cả)")
        self.ent_flow_range.pack(side="left", padx=(0, 14))

        ctk.CTkLabel(row1, text="⏱️ Nghỉ giữa 2 câu (giây):", font=ctk.CTkFont(size=12)).pack(
            side="left", padx=(0, 6)
        )
        self.ent_flow_gap = ctk.CTkEntry(row1, width=65)
        self.ent_flow_gap.insert(0, "1.5")
        self.ent_flow_gap.pack(side="left", padx=(0, 14))

        self.chk_focus_guard = ctk.CTkCheckBox(
            row1, text="Chỉ dán khi con trỏ ở trong ô nhập (An toàn)", onvalue=True, offvalue=False
        )
        self.chk_focus_guard.select()
        self.chk_focus_guard.pack(side="left")

        row2 = ctk.CTkFrame(ctrl, fg_color="transparent")
        row2.pack(fill="x", padx=12, pady=(4, 10))

        self.btn_flow_start = ctk.CTkButton(
            row2,
            text="▶️ BẮT ĐẦU CHỜ PHÍM SPACE ĐỂ DÁN LIÊN TỤC VÀO GOOGLE FLOW",
            height=42,
            fg_color="#00b894",
            hover_color="#00997a",
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._on_start_flow_auto,
        )
        self.btn_flow_start.pack(side="left", padx=(0, 8))

        self.btn_flow_stop = ctk.CTkButton(
            row2,
            text="⏹️ DỪNG (ESC)",
            height=42,
            width=120,
            fg_color="#d63031",
            hover_color="#b71c1c",
            state="disabled",
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._on_stop_flow_auto,
        )
        self.btn_flow_stop.pack(side="left", padx=4)

        ctk.CTkButton(
            row2,
            text="🌐 Mở Google Flow (Labs)",
            height=42,
            fg_color="#0984e3",
            command=lambda: webbrowser.open("https://labs.google/fx/vi/tools/flow"),
        ).pack(side="left", padx=6)

        ctk.CTkButton(
            row2,
            text="📂 Chọn Folder & Lọc Video .MP4 Theo Chủ Đề + Số Kênh",
            height=42,
            fg_color="#8b5cf6",
            hover_color="#7c3aed",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._on_collect_mp4_from_downloads,
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            row2,
            text="🎞️ Tự Chọn & Copy Video Nền Từ Kho (1026 & 00-Video)",
            height=42,
            fg_color="#10b981",
            hover_color="#059669",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._on_supply_videos_from_library,
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            row2,
            text="🔍 Đổi Mới & Chống Trùng Video Prompt",
            height=42,
            fg_color="#00a8ff",
            hover_color="#0097e6",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._on_audit_deduplicate_prompts,
        ).pack(side="left", padx=4)

        # Khung hiển thị danh sách câu lệnh & nhật ký đẩy lệnh
        body = ctk.CTkFrame(parent, fg_color="#141c2b", corner_radius=10)
        body.grid(row=2, column=0, sticky="nsew")
        body.grid_rowconfigure(1, weight=1)
        body.grid_columnconfigure(0, weight=1)

        self.lbl_flow_status = ctk.CTkLabel(
            body,
            text="📋 DANH SÁCH CÂU LỆNH VIDEO PROMPT (Chuẩn Seamless Loop V16):",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color="#48d2ff",
        )
        self.lbl_flow_status.grid(row=0, column=0, padx=12, pady=8, sticky="w")

        self.txt_flow_prompts = ctk.CTkTextbox(
            body, font=ctk.CTkFont(family="Consolas", size=13), fg_color="#070b12"
        )
        self.txt_flow_prompts.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 12))

    def _load_prompts_dict(self) -> dict:
        prompts = {}
        if not self.current_json_path.exists():
            return prompts
        try:
            raw = json.loads(self.current_json_path.read_text(encoding="utf-8"))
            items = raw.get("items", raw) if isinstance(raw, dict) else raw
            for idx, it in enumerate(items, 1):
                out_name = it.get("out") or f"{idx:02d}.png"
                vp = (it.get("video_prompt") or "").strip()
                if vp:
                    if not vp.startswith(f"[{out_name}]"):
                        vp = f"[{out_name}] {vp}"
                    prompts[idx] = vp
        except Exception:
            pass
        return prompts

    def _refresh_step3_prompts(self):
        prompts = self._load_prompts_dict()
        self.txt_flow_prompts.delete("1.0", "end")
        self.lbl_flow_status.configure(
            text=f"📋 ĐÃ NẠP {len(prompts)} CÂU LỆNH VIDEO TỪ: {self.current_json_path.name}"
        )
        for idx, p in prompts.items():
            one_line = p.replace("\n", "  ")
            self.txt_flow_prompts.insert("end", f"Câu {idx:02d}: {one_line}\n\n")

    def _on_start_flow_auto(self):
        if not FLOW_LIBS_OK:
            messagebox.showerror("Thiếu thư viện", "Cần cài đặt pyautogui, pyperclip, keyboard, uiautomation.")
            return
        prompts = self._load_prompts_dict()
        if not prompts:
            return
        rng_str = self.ent_flow_range.get().strip()
        total = len(prompts)
        if not rng_str:
            valid_indices = list(range(1, total + 1))
        else:
            valid_indices = []
            for part in rng_str.split(","):
                part = part.strip()
                if "-" in part:
                    s, e = part.split("-", 1)
                    valid_indices.extend(range(int(s), int(e) + 1))
                elif part.isdigit():
                    valid_indices.append(int(part))
            valid_indices = [i for i in sorted(set(valid_indices)) if 1 <= i <= total]

        if not valid_indices:
            messagebox.showwarning("Sai dải số", "Dải câu nhập vào không hợp lệ.")
            return

        try:
            gap = max(0.3, float(self.ent_flow_gap.get().strip()))
        except ValueError:
            gap = 1.5
        require_focus = bool(self.chk_focus_guard.get())

        self.flow_running = True
        self.flow_stop_event.clear()
        self.btn_flow_start.configure(state="disabled", text="⏳ ĐANG CHỜ BẤM SPACE TRONG Ô NHẬP GOOGLE FLOW...")
        self.btn_flow_stop.configure(state="normal")

        def _flow_worker():
            idx_ptr = 0
            pushed = 0
            while idx_ptr < len(valid_indices) and not self.flow_stop_event.is_set():
                cur_no = valid_indices[idx_ptr]
                self._set_status(
                    idx_ptr / len(valid_indices),
                    f"⏳ Click vào ô nhập Google Flow rồi bấm SPACE để dán câu {cur_no} (ESC để dừng)...",
                )
                # Chờ phím SPACE hoặc ESC
                wait_ev = threading.Event()
                key_pressed = {"k": None}

                def _on_sp():
                    key_pressed["k"] = "space"
                    wait_ev.set()

                def _on_es():
                    key_pressed["k"] = "esc"
                    wait_ev.set()

                h1 = keyboard.add_hotkey("space", _on_sp, suppress=True)
                h2 = keyboard.add_hotkey("esc", _on_es, suppress=True)
                while not wait_ev.wait(0.1):
                    if self.flow_stop_event.is_set():
                        key_pressed["k"] = "esc"
                        break
                for h in (h1, h2):
                    try:
                        keyboard.remove_hotkey(h)
                    except Exception:
                        pass

                if key_pressed["k"] == "esc" or self.flow_stop_event.is_set():
                    break

                # Bắt đầu đẩy liên tục cho đến khi người dùng bấm ESC
                paused = threading.Event()
                h_esc = keyboard.add_hotkey("esc", paused.set, suppress=True)
                try:
                    while idx_ptr < len(valid_indices) and not paused.is_set() and not self.flow_stop_event.is_set():
                        c_idx = valid_indices[idx_ptr]
                        if require_focus:
                            # Kiểm tra focus
                            focused_ok = False
                            for _ in range(10):
                                try:
                                    c = auto.GetFocusedControl()
                                    if c and c.ControlType == auto.ControlType.EditControl:
                                        focused_ok = True
                                        break
                                    if c:
                                        lp = c.GetLegacyIAccessiblePattern()
                                        if lp and lp.Role == 0x2A:
                                            focused_ok = True
                                            break
                                except Exception:
                                    pass
                                time.sleep(0.25)
                            if not focused_ok:
                                self._set_status(
                                    idx_ptr / len(valid_indices),
                                    f"⏸️ Tạm dừng ở câu {c_idx}: Con trỏ rời khỏi ô nhập. Click lại ô nhập & bấm SPACE.",
                                )
                                break

                        pyperclip.copy(prompts[c_idx])
                        time.sleep(0.1)
                        pyautogui.hotkey("ctrl", "v")
                        time.sleep(0.45)
                        pyautogui.press("enter")
                        pushed += 1
                        idx_ptr += 1
                        self._set_status(
                            idx_ptr / len(valid_indices),
                            f"🚀 Đã dán câu {c_idx}/{valid_indices[-1]} vào Google Flow (Đã đẩy: {pushed} câu)",
                        )
                        end_t = time.time() + gap
                        while time.time() < end_t and not paused.is_set() and not self.flow_stop_event.is_set():
                            time.sleep(0.05)
                finally:
                    try:
                        keyboard.remove_hotkey(h_esc)
                    except Exception:
                        pass

            def _reset_btn():
                self.flow_running = False
                self.btn_flow_start.configure(
                    state="normal",
                    text="▶️ BẮT ĐẦU CHỜ PHÍM SPACE ĐỂ DÁN LIÊN TỤC VÀO GOOGLE FLOW",
                )
                self.btn_flow_stop.configure(state="disabled")
                self._set_status(1.0, f"🎉 Kết thúc đợt chạy Google Flow! Đã đẩy thành công {pushed} câu lệnh.")

            self.after(0, _reset_btn)

        threading.Thread(target=_flow_worker, daemon=True).start()

    def _on_stop_flow_auto(self):
        self.flow_stop_event.set()

    # =========================================================================
    # BỘ MÁY CHỌN THƯ MỤC & TỰ ĐỘNG LỌC VIDEO THEO CHỦ ĐỀ + SỐ KÊNH (NÂNG CẤP V51)
    # =========================================================================
    @staticmethod
    def _normalize_vn_text(text: str) -> str:
        """Khử dấu tiếng Việt và đưa về chữ thường để so khớp từ khóa chính xác 100%."""
        if not text:
            return ""
        s = str(text).lower().replace("đ", "d")
        s = unicodedata.normalize("NFD", s)
        s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
        return re.sub(r"[^a-z0-9\s]", " ", s)

    def _build_channel_search_tokens(self, global_topic: str, item_dict: dict) -> set:
        """Tạo tập hợp từ khóa (cả tiếng Việt không dấu + tiếng Anh tương đương) cho từng kênh."""
        raw_parts = [
            global_topic or "",
            item_dict.get("video_prompt", ""),
            " ".join(item_dict.get("title", [])) if isinstance(item_dict.get("title"), list) else str(item_dict.get("title", "")),
            " ".join(item_dict.get("lines", [])[:3]) if isinstance(item_dict.get("lines"), list) else "",
            item_dict.get("outro", ""),
            item_dict.get("palette", ""),
        ]
        norm_str = self._normalize_vn_text(" ".join(raw_parts))
        stop_words = {
            "cua", "nhung", "trong", "khong", "duoc", "nguoi", "chuan", "video",
            "vertical", "9x16", "loop", "seamless", "shot", "with", "and", "the", "for",
        }
        tokens = {w for w in norm_str.split() if len(w) >= 3 and w not in stop_words}

        # Mở rộng sang từ khóa tiếng Anh theo chủ đề
        for vi_phrase, en_list in self.VI_EN_VISUAL_MAP.items():
            if vi_phrase in norm_str:
                tokens.update(en_list)
        return tokens

    def _on_collect_mp4_from_downloads(self):
        """
        [NÂNG CẤP V51 PRO]: Cho phép người dùng chọn bất kỳ thư mục chứa video nào,
        tự động phân tích Chủ đề + Kịch bản và lấy về đúng Số Kênh cần thiết.
        """
        # 1. Xác định thư mục khởi đầu để gợi ý cho người dùng
        last_dir = self.cfg.data.get("last_selected_video_pick_dir", "")
        if not last_dir or not Path(last_dir).is_dir():
            if hasattr(self, "ent_video_source_dir") and self.ent_video_source_dir.get().strip():
                cand = Path(self.ent_video_source_dir.get().strip())
                if cand.is_dir():
                    last_dir = str(cand)
        if not last_dir or not Path(last_dir).is_dir():
            last_dir = str(Path.home() / "Downloads")

        # 2. Mở hộp thoại cho phép người dùng chọn Thư mục chứa video
        picked_dir_str = filedialog.askdirectory(
            initialdir=last_dir,
            title="📂 Chọn thư mục chứa Video .MP4 (Hệ thống sẽ tự lọc theo Chủ Đề & Số Kênh)",
        )
        if not picked_dir_str:
            return

        source_dir = Path(picked_dir_str).resolve()
        self.cfg.data["last_selected_video_pick_dir"] = str(source_dir)
        self.cfg.save()
        if hasattr(self, "ent_video_source_dir"):
            self.ent_video_source_dir.delete(0, "end")
            self.ent_video_source_dir.insert(0, str(source_dir))

        # 3. Chuẩn bị thư mục Lô đích và đọc kịch bản JSON hiện tại
        unified_v02 = brain.format_mmdd_v02_name(self.current_batch_dir.name or self.current_json_path.stem)
        if self.current_batch_dir.name.lower() != unified_v02.lower():
            self.current_batch_dir = BASE_DIR / unified_v02
        self.current_batch_dir.mkdir(parents=True, exist_ok=True)

        target_json = self.current_batch_dir / f"{unified_v02}.json"
        if not target_json.exists() and self.current_json_path.exists():
            try:
                shutil.copy2(self.current_json_path, target_json)
            except Exception:
                pass

        # 4. Xác định Chủ đề (Topic) và Số lượng kênh cần lấy video (Target Count)
        items = []
        json_topic = ""
        active_json = self.current_json_path if self.current_json_path.exists() else target_json
        if active_json.exists():
            try:
                raw_data = json.loads(active_json.read_text(encoding="utf-8"))
                if isinstance(raw_data, dict):
                    items = raw_data.get("items", [])
                    json_topic = raw_data.get("topic", "")
                elif isinstance(raw_data, list):
                    items = raw_data
            except Exception:
                items = []

        ui_topic = self.ent_topic.get().strip() if hasattr(self, "ent_topic") else ""
        global_topic = ui_topic or json_topic or self.current_batch_dir.name.replace("_", " ")

        # Xác định số kênh cần lấy: Ưu tiên số lượng kênh trong JSON / PNG hoặc số kênh chọn trên Combobox
        ui_num_ch = self.get_num_channels()

        existing_pngs = sorted(self.current_batch_dir.glob("*.png"))
        if items:
            target_channels_count = len(items)
        elif existing_pngs:
            target_channels_count = len(existing_pngs)
        else:
            target_channels_count = max(1, ui_num_ch)
        self.effective_num_channels = target_channels_count
        # Dọn MP4 thừa của lô cũ trong thư mục lô (vd: lô trước 42, lô này 5)
        # trước khi tuyển chọn, để Bước 4 không ghép thừa.
        _stale_mp4 = self._cleanup_stale_batch_files(self.current_batch_dir, target_channels_count, clean_png=False, clean_mp4=True, clean_output=False)
        if _stale_mp4:
            self._append_step_log(f"🧹 Bước 3: đã xóa {len(_stale_mp4)} video nền thừa của lô cũ (chỉ giữ đúng {target_channels_count}).", "warn")

        # Kiểm tra chế độ Copy hay Cut & Move (An toàn: Nếu chọn ngoài Downloads thì mặc định Copy để bảo vệ Kho gốc)
        is_downloads_folder = "downloads" in source_dir.name.lower()
        use_cut_move = bool(self.chk_cut_move.get()) if (hasattr(self, "chk_cut_move") and is_downloads_folder) else False
        action_label = "CUT & MOVE (Di chuyển)" if use_cut_move else "COPY (Sao chép an toàn)"

        self._set_status(
            0.2,
            f"🔍 Đang quét '{source_dir.name}' để chọn {target_channels_count} video hợp chủ đề [{global_topic[:35]}]...",
        )

        def _worker():
            # 5. Quét toàn bộ file .mp4 trong thư mục đã chọn (bao gồm cả thư mục con, trừ thư mục Lô đích)
            all_mp4s = []
            batch_resolved = self.current_batch_dir.resolve()
            scan_iter = source_dir.rglob("*.mp4")
            if hasattr(self, "chk_recursive_subfolders") and not bool(self.chk_recursive_subfolders.get()):
                scan_iter = source_dir.glob("*.mp4")

            for p in scan_iter:
                if not p.is_file():
                    continue
                try:
                    p_res = p.resolve()
                    # Bỏ qua các video đang nằm sẵn trong chính thư mục Lô đích hoặc Video_Hoan_Thien
                    if batch_resolved in p_res.parents or p_res.parent == batch_resolved:
                        continue
                    if "video_hoan_thien" in p_res.parent.name.lower():
                        continue
                    if p.stat().st_size < 50 * 1024:  # Bỏ qua file lỗi nhỏ hơn 50KB
                        continue
                    all_mp4s.append(p)
                except Exception:
                    continue

            if not all_mp4s:
                self.after(
                    0,
                    lambda: messagebox.showwarning(
                        "Không tìm thấy Video .MP4",
                        f"Thư mục bạn chọn không có file video .mp4 hợp lệ:\n{source_dir}",
                    ),
                )
                self._set_status(0.0, f"⚠️ Không tìm thấy video .mp4 nào trong {source_dir.name}")
                return

            # Chuẩn bị bộ dữ liệu từ khóa của tất cả các video ứng viên
            video_candidates = []
            for vp in all_mp4s:
                rel_folder = vp.parent.name if vp.parent != source_dir else ""
                v_norm = self._normalize_vn_text(f"{rel_folder} {vp.stem}")
                v_tokens = set(v_norm.split())
                mtime = vp.stat().st_mtime
                size_mb = vp.stat().st_size / (1024 * 1024)
                # Kiểm tra xem tên file có gắn sẵn số thứ tự kiểu [01.png] hoặc 01_ không
                m_idx = re.search(r"(?:\[(\d{1,3})(?:\.png)?\]|^(\d{1,3})[_\-\s\.])", vp.name, re.I)
                explicit_idx = int(m_idx.group(1) or m_idx.group(2)) if m_idx else None
                video_candidates.append({
                    "path": vp,
                    "subfolder": rel_folder,
                    "norm_text": v_norm,
                    "tokens": v_tokens,
                    "mtime": mtime,
                    "size_mb": size_mb,
                    "explicit_idx": explicit_idx,
                })

            # 6. Chấm điểm và tuyển chọn video phù hợp nhất cho từng kênh (1 -> target_channels_count)
            used_paths = set()
            selected_results = []

            for ch_idx in range(1, target_channels_count + 1):
                item_data = items[ch_idx - 1] if (ch_idx - 1) < len(items) else {}
                out_png_name = item_data.get("out") or f"{ch_idx:02d}.png"
                ch_tokens = self._build_channel_search_tokens(global_topic, item_data)
                topic_tokens = set(self._normalize_vn_text(global_topic).split())

                best_cand = None
                best_score = -1.0
                best_matched_kws = []

                for cand in video_candidates:
                    if cand["path"] in used_paths and len(video_candidates) >= target_channels_count:
                        continue

                    score = 0.0
                    matched_kws = []

                    # Ưu tiên 1: Khớp số thứ tự kênh ghi trực tiếp trên tên file (VD: [01.png] hoặc 01_...)
                    if cand["explicit_idx"] == ch_idx:
                        score += 500.0
                        matched_kws.append(f"Mã kênh #{ch_idx:02d}")

                    # Ưu tiên 2: Khớp từ khóa Chủ đề chung (Topic) trên tên thư mục con hoặc tên file
                    for tk_w in topic_tokens:
                        if len(tk_w) >= 3 and tk_w in cand["norm_text"]:
                            score += 25.0
                            matched_kws.append(tk_w)

                    # Ưu tiên 3: Khớp từ khóa chi tiết của Kênh (video_prompt, title, lines, từ điển Việt-Anh)
                    common_tokens = ch_tokens.intersection(cand["tokens"])
                    for cw in common_tokens:
                        score += 15.0
                        if cw not in matched_kws:
                            matched_kws.append(cw)

                    # Điểm thưởng nhẹ cho video chất lượng tốt và mới hơn (giúp phân loại khi các file trùng điểm)
                    score += min(5.0, cand["size_mb"] * 0.2)

                    if (
                        best_cand is None
                        or score > best_score
                        or (score == best_score and cand["mtime"] > best_cand["mtime"])
                    ):
                        best_cand = cand
                        best_score = score
                        best_matched_kws = matched_kws

                if best_cand:
                    used_paths.add(best_cand["path"])
                    src_p = best_cand["path"]
                    # Đặt tên file đích chuẩn có tiền tố số kênh (VD: 01_ten_file.mp4) để Bước 4 khớp 100%
                    clean_stem = re.sub(r"^(?:\[\d+(?:\.png)?\]\s*|\d{1,3}[_\-\s]+)", "", src_p.stem).strip()
                    clean_stem = clean_stem or f"video_kenh_{ch_idx:02d}"
                    dest_name = f"{ch_idx:02d}_{clean_stem[:55]}.mp4"
                    dest_p = self.current_batch_dir / dest_name

                    try:
                        # Xóa video cũ cùng số thứ tự trong Lô (nếu có) để tránh trùng lặp
                        for old_mp4 in self.current_batch_dir.glob(f"{ch_idx:02d}_*.mp4"):
                            if old_mp4.resolve() != src_p.resolve():
                                old_mp4.unlink(missing_ok=True)

                        if use_cut_move:
                            shutil.move(str(src_p), str(dest_p))
                        else:
                            shutil.copy2(str(src_p), str(dest_p))

                        selected_results.append({
                            "index": ch_idx,
                            "png": out_png_name,
                            "video": dest_name,
                            "subfolder": best_cand["subfolder"],
                            "score": int(round(best_score)),
                            "matched_keywords": best_matched_kws[:6] or ["Theo chủ đề/Mới nhất"],
                        })
                    except Exception as e:
                        selected_results.append({
                            "index": ch_idx,
                            "png": out_png_name,
                            "video": f"(Lỗi copy: {e})",
                            "subfolder": "",
                            "score": 0,
                            "matched_keywords": [],
                        })

            # 7. Cập nhật giao diện & hiển thị bảng kết quả chi tiết
            def _done():
                self._refresh_global_status()
                self._refresh_step2_info()
                self._refresh_step4_folder_stats()
                self.select_tab(3)

                self.txt_merge_log.delete("1.0", "end")
                header_txt = (
                    f"📂 KẾT QUẢ CHỌN FOLDER & TỰ LỌC VIDEO THEO CHỦ ĐỀ + SỐ KÊNH ({action_label})\n"
                    f"==================================================================================================\n"
                    f"• Thư mục nguồn đã chọn : {source_dir} (Tìm thấy tổng cộng {len(all_mp4s)} video .mp4)\n"
                    f"• Chủ đề ưu tiên lọc    : {global_topic}\n"
                    f"• Số kênh yêu cầu lấy   : Đã tuyển chọn {len(selected_results)}/{target_channels_count} video về Lô [{self.current_batch_dir.name}]\n\n"
                    f"🎯 BẢNG PHÂN BỔ VIDEO THEO TỪNG KÊNH (01 ➜ {target_channels_count:02d}):\n"
                    f"--------------------------------------------------------------------------------------------------\n"
                )
                self._insert_colored_log(self.txt_merge_log, header_txt, force_tag="header")

                for r in selected_results:
                    kw_str = ", ".join(r["matched_keywords"])
                    sub_str = f" [{r['subfolder']}]" if r["subfolder"] else ""
                    row_line = (
                        f"#{r['index']:02d} | {r['png']:<10} ↔ {r['video']:<42} | "
                        f"Điểm: {r['score']:>3}{sub_str} | Khớp: {kw_str}\n"
                    )
                    self._insert_colored_log(self.txt_merge_log, row_line, force_tag="table_row", auto_scroll=False)

                footer_txt = (
                    f"--------------------------------------------------------------------------------------------------\n"
                    f"✅ Đã lấy đủ {len(selected_results)}/{target_channels_count} video khớp chủ đề vào Lô! Sẵn sàng bấm nút BẮT ĐẦU GHÉP VIDEO.\n"
                )
                self._insert_colored_log(self.txt_merge_log, footer_txt, force_tag="ok", auto_scroll=True)

                summary_msg = f"Đã lọc & lấy {len(selected_results)}/{target_channels_count} video từ '{source_dir.name}' theo chủ đề!"
                self.diary.add_log("LOC_VIDEO_THEO_CHU_DE", f"{summary_msg} (Chủ đề: {global_topic})")
                self._set_status(1.0, f"✅ {summary_msg}")
                messagebox.showinfo(
                    "Hoàn Tất Tuyển Chọn Video Theo Chủ Đề & Số Kênh",
                    f"📂 Nguồn video: {source_dir}\n"
                    f"🎯 Chủ đề lọc: {global_topic}\n"
                    f"📊 Số lượng kênh: Đã lấy chuẩn {len(selected_results)}/{target_channels_count} video (trong tổng số {len(all_mp4s)} video của kho).\n\n"
                    f"Toàn bộ video đã được chuẩn hóa thứ tự (01 -> {target_channels_count:02d}) trong thư mục Lô:\n{self.current_batch_dir}",
                )

            self.after(0, _done)

        threading.Thread(target=_worker, daemon=True).start()

    # =========================================================================
    # TAB 4: GHÉP VIDEO HOÀN HẢO LOOP MƯỢT MÀ V16 & BẢNG ĐĂNG BÀI (BƯỚC 4 & 5)
    # =========================================================================
    def _build_tab4_merge_v16(self, parent):
        parent.grid_columnconfigure(0, weight=1)
        parent.grid_rowconfigure(2, weight=1)

        hdr = ctk.CTkFrame(parent, fg_color="#161f30", corner_radius=10)
        hdr.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        ctk.CTkLabel(
            hdr,
            text="🎬 BƯỚC 4: CHỌN FOLDER LỌC VIDEO THEO CHỦ ĐỀ + GHÉP VIDEO SEAMLESS LOOP CÓ TIẾNG MƯỢT MÀ (CHẠY NGẦM 1 MÀN HÌNH)",
            font=ctk.CTkFont(size=15, weight="bold"),
            text_color="#ffd166",
        ).pack(padx=14, pady=(8, 2), anchor="w")
        ctk.CTkLabel(
            hdr,
            text="Chạy 100% trên duy nhất 1 màn hình theo thứ tự 01→46, hiện rõ Bảng Ghép Cặp, xử lý âm thanh qsin crossfade mượt mà, KHÔNG chớp nháy Powershell và KHÔNG chiếm chuột/bàn phím.",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#06d6a0",
        ).pack(padx=14, pady=(0, 8), anchor="w")

        ctrl = ctk.CTkFrame(parent, fg_color="#141c2b", corner_radius=10)
        ctrl.grid(row=1, column=0, sticky="ew", pady=(0, 8))

        row1 = ctk.CTkFrame(ctrl, fg_color="transparent")
        row1.pack(fill="x", padx=12, pady=(8, 4))

        self.lbl_merge_stats = ctk.CTkLabel(
            row1,
            text="📁 Thư mục Lô: ...",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#06d6a0",
        )
        self.lbl_merge_stats.pack(side="left", padx=(0, 10))

        self.chk_cut_move = ctk.CTkCheckBox(
            row1,
            text="✂️ Cut & Move nếu từ Downloads",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#c77dff",
            onvalue=True,
            offvalue=False,
        )
        self.chk_cut_move.select()
        self.chk_cut_move.pack(side="left", padx=6)

        ctk.CTkButton(
            row1,
            text="🔄 Làm Mới",
            width=105,
            height=32,
            fg_color="#2d3c56",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._refresh_step4_folder_stats,
        ).pack(side="right", padx=4)

        ctk.CTkButton(
            row1,
            text="📂 Đổi Thư Mục Lô",
            width=140,
            height=32,
            fg_color="#2d3c56",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._on_pick_batch_dir,
        ).pack(side="right", padx=4)

        ctk.CTkButton(
            row1,
            text="📂 Chọn Folder & Lọc Video Theo Chủ Đề + Số Kênh",
            height=32,
            fg_color="#8b5cf6",
            hover_color="#7c3aed",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._on_collect_mp4_from_downloads,
        ).pack(side="right", padx=4)

        ctk.CTkButton(
            row1,
            text="📥 Tự Chọn & Copy Video Vào Lô",
            height=32,
            fg_color="#10b981",
            hover_color="#059669",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._on_supply_videos_from_library,
        ).pack(side="right", padx=4)

        # Hàng Folder Chứa Video Nền (Toàn quyền quét đệ quy các folder con & AI tự ghép)
        row_src = ctk.CTkFrame(ctrl, fg_color="#101826", corner_radius=8)
        row_src.pack(fill="x", padx=12, pady=(4, 6))

        ctk.CTkLabel(
            row_src,
            text="📂 Folder Chứa Video:",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#ffd166",
        ).pack(side="left", padx=(8, 6), pady=6)

        default_src = self.cfg.data.get("video_source_folder", r"C:\Users\PC\Downloads\1026 - Video Reels") if hasattr(self, "cfg") else r"C:\Users\PC\Downloads\1026 - Video Reels"
        self.ent_video_source_dir = ctk.CTkEntry(
            row_src,
            width=280,
            font=ctk.CTkFont(size=11),
            placeholder_text="Đường dẫn Folder Chứa Video nền...",
        )
        self.ent_video_source_dir.insert(0, str(default_src))
        self.ent_video_source_dir.pack(side="left", padx=(0, 6), pady=6, fill="x", expand=True)

        ctk.CTkButton(
            row_src,
            text="📂 Chọn Folder Chứa",
            width=135,
            height=30,
            fg_color="#0284c7",
            hover_color="#0369a1",
            font=ctk.CTkFont(size=11, weight="bold"),
            command=self._on_browse_video_source_dir,
        ).pack(side="left", padx=3, pady=6)

        self.chk_recursive_subfolders = ctk.CTkCheckBox(
            row_src,
            text="🌐 Toàn quyền Folder con (Recursive)",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color="#48cae4",
            onvalue=True,
            offvalue=False,
        )
        if hasattr(self, "cfg") and self.cfg.data.get("video_source_recursive", True):
            self.chk_recursive_subfolders.select()
        else:
            self.chk_recursive_subfolders.deselect()
        self.chk_recursive_subfolders.pack(side="left", padx=6, pady=6)

        self.chk_direct_merge = ctk.CTkCheckBox(
            row_src,
            text="⚡ Ghép trực tiếp từ Kho (Không cần copy)",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color="#06d6a0",
            onvalue=True,
            offvalue=False,
        )
        if hasattr(self, "cfg") and self.cfg.data.get("direct_merge_from_source", True):
            self.chk_direct_merge.select()
        else:
            self.chk_direct_merge.deselect()
        self.chk_direct_merge.pack(side="left", padx=6, pady=6)

        ctk.CTkButton(
            row_src,
            text="🧠 AI Tự Đọc & Khớp Video Tốt Nhất",
            height=30,
            fg_color="#f59e0b",
            hover_color="#d97706",
            text_color="#0b101a",
            font=ctk.CTkFont(size=11, weight="bold"),
            command=self._on_ai_preview_match_videos,
        ).pack(side="left", padx=4, pady=6)

        # Hàng tuỳ chọn thời lượng xuất video, độ mượt Crossfade, FPS và Độ nét
        row_opt = ctk.CTkFrame(ctrl, fg_color="transparent")
        row_opt.pack(fill="x", padx=12, pady=(4, 4))

        ctk.CTkLabel(row_opt, text="⏱️ Thời lượng xuất Video:", font=ctk.CTkFont(size=13, weight="bold"), text_color="#ffd166").pack(
            side="left", padx=(0, 6)
        )
        self.cmb_duration = ctk.CTkComboBox(
            row_opt,
            width=165,
            values=[
                "16s (Chuẩn V16)",
                "12s (Ngắn gọn)",
                "15s (Chuẩn Reels)",
                "18s (Vừa vặn)",
                "20s (Sâu lắng)",
                "24s (Kể chuyện)",
                "30s (Trọn vẹn)",
            ],
        )
        self.cmb_duration.set("16s (Chuẩn V16)")
        self.cmb_duration.pack(side="left", padx=(0, 14))

        ctk.CTkLabel(row_opt, text="🌊 Độ mượt nối Loop & Tiếng:", font=ctk.CTkFont(size=13, weight="bold"), text_color="#48cae4").pack(
            side="left", padx=(0, 6)
        )
        self.cmb_crossfade = ctk.CTkComboBox(
            row_opt,
            width=165,
            values=[
                "1.5s (Chuẩn Siêu Mượt)",
                "1.2s (Nhanh gọn)",
                "1.8s (Êm dịu)",
                "2.0s (Tan chảy sâu)",
            ],
        )
        self.cmb_crossfade.set("1.5s (Chuẩn Siêu Mượt)")
        self.cmb_crossfade.pack(side="left", padx=(0, 14))

        ctk.CTkLabel(row_opt, text="🎞️ Khung hình:", font=ctk.CTkFont(size=13, weight="bold")).pack(
            side="left", padx=(0, 6)
        )
        self.cmb_fps = ctk.CTkComboBox(
            row_opt,
            width=145,
            values=[
                "Giữ FPS gốc",
                "30 FPS Chuẩn",
                "60 FPS Siêu Mượt",
            ],
        )
        self.cmb_fps.set("Giữ FPS gốc")
        self.cmb_fps.pack(side="left", padx=(0, 14))

        ctk.CTkLabel(row_opt, text="💎 Độ phân giải:", font=ctk.CTkFont(size=13, weight="bold")).pack(
            side="left", padx=(0, 6)
        )
        self.cmb_scale_mode = ctk.CTkComboBox(
            row_opt,
            width=220,
            values=["Chuẩn 1080×1920 (Nhanh, Nét Facebook)", "Siêu Nét 2x (2160×3840 4K)"],
        )
        self.cmb_scale_mode.set("Chuẩn 1080×1920 (Nhanh, Nét Facebook)")
        self.cmb_scale_mode.pack(side="left", padx=(0, 6))

        row2 = ctk.CTkFrame(ctrl, fg_color="transparent")
        row2.pack(fill="x", padx=12, pady=(4, 8))

        self.btn_run_merge = ctk.CTkButton(
            row2,
            text="🎬 BẮT ĐẦU GHÉP VIDEO SEAMLESS LOOP CÓ TIẾNG MƯỢT MÀ (A-Z)",
            height=46,
            fg_color="#00b894",
            hover_color="#00997a",
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self._on_run_merge_v16,
        )
        self.btn_run_merge.pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            row2,
            text="🚀 Mở Bảng Copy Caption Đăng Bài (HTML)",
            height=46,
            fg_color="#0984e3",
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._on_open_posting_dashboard,
        ).pack(side="left", padx=6)

        ctk.CTkButton(
            row2,
            text="💾 Tải File .HTML Bản Cũ (V50)",
            height=46,
            fg_color="#f59e0b",
            hover_color="#d97706",
            text_color="#0b101a",
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._on_save_html_like_old_version,
        ).pack(side="left", padx=6)

        ctk.CTkButton(
            row2,
            text="📂 Mở Video_Hoan_Thien",
            height=46,
            fg_color="#6c5ce7",
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._on_open_video_output_dir,
        ).pack(side="left", padx=6)

        # Khung nhật ký ghép video trực tiếp (1 màn hình duy nhất, chữ lớn, đa sắc màu)
        log_frame = ctk.CTkFrame(parent, fg_color="#141c2b", corner_radius=10, border_width=1, border_color="#00b4d8")
        log_frame.grid(row=2, column=0, sticky="nsew")
        log_frame.grid_rowconfigure(1, weight=1)
        log_frame.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            log_frame,
            text="📟 BẢNG GHÉP CẶP & TIẾN TRÌNH RENDER SEAMLESS LOOP TUẦN TỰ TRÊN 1 MÀN HÌNH (⏳ Đang ghép  |  ✅ Hoàn thành  |  🔊 Tiếng mượt):",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color="#48cae4",
        ).grid(row=0, column=0, padx=12, pady=8, sticky="w")

        self.txt_merge_log = ctk.CTkTextbox(
            log_frame,
            font=ctk.CTkFont(family="Consolas", size=14, weight="bold"),
            fg_color="#070b12",
        )
        self.txt_merge_log.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 10))
        self._setup_colored_textbox_tags(self.txt_merge_log, font_size=14)

    def _refresh_step4_folder_stats(self):
        d = self.current_batch_dir
        pngs = list(d.glob("*.png")) if d.exists() else []
        mp4s = [p for p in d.glob("*.mp4") if p.is_file()] if d.exists() else []
        out_dir = d / "Video_Hoan_Thien"
        done_mp4s = list(out_dir.glob("*.mp4")) if out_dir.exists() else []

        src_dir_val = self.ent_video_source_dir.get().strip() if hasattr(self, "ent_video_source_dir") else ""
        src_info = ""
        if src_dir_val and Path(src_dir_val).is_dir():
            src_name = Path(src_dir_val).name
            src_info = f"   |   🌐 Kho: {src_name}"

        self.lbl_merge_stats.configure(
            text=(
                f"📁 Lô: {d.name}   |   🖼️ PNG: {len(pngs)}   |   "
                f"🎞️ MP4 Lô: {len(mp4s)}{src_info}   |   ✅ Hoàn Thiện: {len(done_mp4s)}"
            )
        )

    def _on_browse_video_source_dir(self):
        """Mở hộp thoại chọn Folder Chứa Video Nền (được toàn quyền truy cập tất cả folder con)."""
        cur = self.ent_video_source_dir.get().strip() if hasattr(self, "ent_video_source_dir") else ""
        initial = cur if (cur and Path(cur).is_dir()) else str(BASE_DIR)
        selected = filedialog.askdirectory(
            title="Chọn Folder Chứa Video Nền (AI được toàn quyền duyệt mọi folder con)",
            initialdir=initial,
        )
        if selected:
            if hasattr(self, "ent_video_source_dir"):
                self.ent_video_source_dir.delete(0, "end")
                self.ent_video_source_dir.insert(0, selected)
            if hasattr(self, "cfg"):
                self.cfg.data["video_source_folder"] = selected
                self.cfg.save()
            self._refresh_step4_folder_stats()

    def _on_ai_preview_match_videos(self):
        """AI tự đọc video từ Folder Chứa (và toàn bộ folder con) + Lô, đối chiếu với từng ảnh overlay và hiển thị Bảng Khớp Đầy Đủ."""
        src_dir_val = self.ent_video_source_dir.get().strip() if hasattr(self, "ent_video_source_dir") else ""
        src_path = Path(src_dir_val) if src_dir_val else None

        self._set_status(0.2, f"🧠 AI đang đọc thư viện video từ [{src_dir_val or 'Kho mặc định'}] và các folder con...")
        self.txt_merge_log.delete("1.0", "end")
        self._insert_colored_log(
            self.txt_merge_log,
            f"🧠 AI ĐANG ĐỌC & ĐỐI CHIẾU VIDEO TỪ FOLDER CHỨA VÀ TẤT CẢ FOLDER CON...\n"
            f"📂 Thư mục nguồn: {src_dir_val or 'Kho mặc định'}\n"
            f"📁 Thư mục Lô: {self.current_batch_dir.name}\n"
            f"--------------------------------------------------------------------------------------------------\n",
            force_tag="header",
        )

        def _worker():
            matches = brain.preview_match_videos_in_batch(
                self.current_batch_dir,
                video_source_dir=src_path,
            )

            def _done():
                self.txt_merge_log.delete("1.0", "end")
                total = len(matches)
                matched_cnt = sum(1 for m in matches if m["video"] != "(Chưa có video khớp)")
                src_pool_cnt = matches[0].get("source_pool_count", 0) if matches else 0
                header_txt = (
                    f"🧠 BẢNG ĐỐI CHIẾU KHỚP VIDEO NỀN TỰ ĐỘNG BỞI AI (TOÀN QUYỀN TRUY CẬP FOLDER CON)\n"
                    f"==================================================================================================\n"
                    f"• Nguồn Video: {src_dir_val or 'Kho video mặc định'} (Tổng cộng {src_pool_cnt:,} video trong toàn bộ cây thư mục)\n"
                    f"• Trạng thái khớp: {matched_cnt}/{total} kênh đã tìm thấy video nền tối ưu nhất.\n\n"
                    f"🎯 BẢNG GHÉP CẶP THEO THỨ TỰ (01 ➜ {total:02d}) — ẢNH OVERLAY (.PNG) ↔ VIDEO NỀN (.MP4):\n"
                    f"--------------------------------------------------------------------------------------------------\n"
                )
                self._insert_colored_log(self.txt_merge_log, header_txt, force_tag="header")
                for m in matches:
                    kw_str = ", ".join(m["matched_keywords"][:6]) if m["matched_keywords"] else "-"
                    v_name = m["video"]
                    if len(v_name) > 42:
                        v_name = v_name[:39] + "..."
                    sub_info = f" [{m['subfolder']}]" if m.get("subfolder") else ""
                    row_line = f"#{m['index']:02d} | {m['png']:<10} ↔ {v_name:<42} | Điểm: {m['score']:>3}{sub_info} | Từ khóa: {kw_str}\n"
                    row_tag = "warn" if m["video"] == "(Chưa có video khớp)" else "table_row"
                    self._insert_colored_log(self.txt_merge_log, row_line, force_tag=row_tag, auto_scroll=False)
                self._insert_colored_log(
                    self.txt_merge_log,
                    f"--------------------------------------------------------------------------------------------------\n"
                    f"✅ AI đã hoàn tất tuyển chọn! Sẵn sàng bấm nút BẮT ĐẦU GHÉP VIDEO để xuất {matched_cnt} video Reels.\n",
                    force_tag="ok",
                    auto_scroll=True,
                )
                self._set_status(1.0, f"✅ Đã đối chiếu xong! Tìm thấy video nền tối ưu cho {matched_cnt}/{total} kênh.")

            self.after(0, _done)

        threading.Thread(target=_worker, daemon=True).start()

    def _on_run_merge_v16(self):
        d = self.current_batch_dir
        d.mkdir(parents=True, exist_ok=True)

        # CHỐT CHẶN ĐÚNG N (V52): script 06 ghép TẤT CẢ PNG trong folder, nên
        # phải dọn PNG/MP4/video hoàn thiện thừa của lô cũ TRƯỚC khi ghép.
        n_merge = self.get_effective_num_channels()
        self.effective_num_channels = n_merge
        stale_merge = self._cleanup_stale_batch_files(d, n_merge, clean_png=True, clean_mp4=True, clean_output=True)
        if stale_merge:
            self._append_step_log(f"🧹 Bước 4: đã xóa {len(stale_merge)} file thừa của lô cũ (chỉ giữ đúng {n_merge}): {', '.join(stale_merge[:8])}{'...' if len(stale_merge) > 8 else ''}", "warn")

        self._refresh_step4_folder_stats()

        pngs = list(d.glob("*.png"))
        mp4s = [p for p in d.glob("*.mp4") if p.is_file()]
        if len(pngs) > n_merge:
            # Phòng thủ cuối: nếu vẫn còn thừa (vd: tên PNG không đánh số),
            # dừng lại và báo rõ thay vì âm thầm ghép thừa.
            messagebox.showwarning(
                "Số PNG vượt số kênh đã chọn",
                f"Thư mục {d.name} đang có {len(pngs)} ảnh PNG nhưng chỉ chọn {n_merge} kênh.\n"
                "Hãy xóa bớt ảnh thừa trong thư mục Lô rồi bấm ghép lại.",
            )
            return
        if len(pngs) < n_merge:
            self._append_step_log(f"⚠️ Bước 4: chỉ có {len(pngs)}/{n_merge} ảnh PNG — sẽ ghép đúng {len(pngs)} video có sẵn, không tự tạo thêm.", "warn")

        # Kiểm tra Folder Chứa Video cấu hình
        src_video_dir = ""
        if hasattr(self, "ent_video_source_dir"):
            src_video_dir = self.ent_video_source_dir.get().strip()
        if not src_video_dir and hasattr(self, "cfg"):
            src_video_dir = self.cfg.data.get("video_source_folder", "")

        has_src_videos = False
        if src_video_dir and Path(src_video_dir).is_dir():
            has_src_videos = True

        if not pngs:
            messagebox.showwarning(
                "Thiếu ảnh PNG Overlay",
                f"Thư mục {d.name} hiện chưa có ảnh .png overlay nào.\n"
                "Hãy bấm nút 'Tạo Ảnh Chữ Đứng PNG V50' ở Bước 2 trước khi ghép!",
            )
            return

        if not mp4s and not has_src_videos:
            messagebox.showwarning(
                "Thiếu video nền .mp4",
                f"Thư mục {d.name} chưa có video .mp4 và cũng chưa chọn Folder Chứa Video Nền hợp lệ.\n"
                "Hãy bấm nút '📂 Chọn Folder & Lọc Video Theo Chủ Đề + Số Kênh' hoặc chọn Folder Chứa Video Nền ở phía trên!",
            )
            return

        script_06 = d / "06_Ghep_Video_Hoan_Hao_LOOP_V16.py"
        # Luôn đồng bộ trọn bộ công cụ mới nhất (06, ai_reels_brain...) từ BASE_DIR sang thư mục Lô và dọn bản dư thừa
        try:
            brain.deploy_full_toolset_to_folder(d, include_versioned_copies=False)
        except Exception:
            if (BASE_DIR / "06_Ghep_Video_Hoan_Hao_LOOP_V16.py").exists():
                shutil.copy2(BASE_DIR / "06_Ghep_Video_Hoan_Hao_LOOP_V16.py", script_06)

        # Đảm bảo file JSON kịch bản của Lô nằm sẵn trong thư mục Lô để Bước 4 nhận diện tức thì.
        # Luôn ghi đè bằng JSON đang chọn (đã cắt đúng N) — bản cũ trong lô có
        # thể là lô 42 bài, nếu chỉ copy khi chưa có thì 06 sẽ đọc nhầm 42 bài.
        batch_data_file = d / f"{d.name}.json"
        if self.current_json_path and self.current_json_path.exists():
            try:
                shutil.copy2(self.current_json_path, batch_data_file)
            except Exception:
                pass
        if not batch_data_file.exists():
            alt_html = d / f"{d.name}.html"
            if alt_html.exists():
                batch_data_file = alt_html

        # Đọc thông số thời lượng, crossfade, fps, scale từ giao diện
        dur_raw = self.cmb_duration.get().strip()
        m_dur = re.search(r"(\d+(?:\.\d+)?)", dur_raw)
        target_dur = float(m_dur.group(1)) if m_dur else 16.0
        target_dur = max(6.0, min(60.0, target_dur))

        xf_raw = self.cmb_crossfade.get().strip()
        m_xf = re.search(r"(\d+(?:\.\d+)?)", xf_raw)
        crossfade_sec = float(m_xf.group(1)) if m_xf else 1.5
        crossfade_sec = max(0.5, min(3.5, crossfade_sec))

        fps_raw = self.cmb_fps.get().strip()
        fps_val = 0
        if "60" in fps_raw:
            fps_val = 60
        elif "30" in fps_raw:
            fps_val = 30

        scale_val = 2 if "2x" in self.cmb_scale_mode.get() else 1

        self.btn_run_merge.configure(
            state="disabled",
            fg_color="#d97706",
            text=f"⏳ ĐANG GHÉP SEAMLESS LOOP {target_dur:g}s CÓ TIẾNG MƯỢT (CHẠY NGẦM 100%)...",
        )
        self.txt_merge_log.delete("1.0", "end")
        if not mp4s and has_src_videos:
            self._insert_colored_log(
                self.txt_merge_log,
                f"⚡ KÍCH HOẠT CHẾ ĐỘ GHÉP TRỰC TIẾP TỪ KHO VIDEO NỀN:\n"
                f"📂 Nguồn: {src_video_dir}\n"
                f"🌐 AI toàn quyền duyệt đệ quy mọi folder con & tự chọn video tối ưu nhất cho từng ảnh PNG!\n\n",
                force_tag="ok",
            )
        self._set_status(0.05, f"⏳ Đang khởi chạy Engine Ghép Video Hoàn Hảo LOOP V16 ({target_dur:g}s, Có tiếng mượt mà, Không chớp cửa sổ)...")

        def _worker():
            cmd = [
                sys.executable,
                "-u",
                str(script_06.name),
                f"--duration={target_dur}",
                f"--crossfade={crossfade_sec}",
                f"--fps={fps_val}",
                f"--scale={scale_val}",
                "--auto",
            ]
            if batch_data_file.exists():
                cmd.append(f"--file={batch_data_file.name}")
            if src_video_dir and Path(src_video_dir).is_dir():
                cmd.append(f"--video-folder={src_video_dir}")

            child_env = os.environ.copy()
            child_env["REELS_AUTO_CONFIRM"] = "1"
            if batch_data_file.exists():
                child_env["REELS_DATA_FILE"] = batch_data_file.name
            if src_video_dir and Path(src_video_dir).is_dir():
                child_env["REELS_VIDEO_SOURCE_DIR"] = src_video_dir
            _no_win = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) if sys.platform == "win32" else 0
            proc = subprocess.Popen(
                cmd,
                cwd=str(d),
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
                # Cập nhật thanh tiến trình & Nhật ký từng bước khi bắt đầu hoặc hoàn thành từng video
                m_prog = re.search(r"\[(\d+)/(\d+)\]", s_ln)
                if m_prog:
                    cur_i, tot_i = int(m_prog.group(1)), max(1, int(m_prog.group(2)))
                    pct_val = cur_i / tot_i
                    self._set_status(pct_val, s_ln)
                elif any(s_ln.startswith(p) for p in ("✅ HOÀN THÀNH", "⚠️", "❌", "🎉")):
                    self._append_step_log(s_ln)

                self.after(
                    0,
                    lambda ln=line: self._insert_colored_log(self.txt_merge_log, ln, auto_scroll=True),
                )
            proc.wait()

            # Đọc báo cáo CSV để AI tự học độ khớp từ khóa & chất lượng Loop
            csv_report = d / "Video_Hoan_Thien" / "Bao_Cao_Ghep_Cap.csv"
            if csv_report.exists():
                try:
                    with open(csv_report, "r", encoding="utf-8-sig") as f:
                        rows = list(csv.DictReader(f))
                    ok_cnt = sum(1 for r in rows if r.get("ket_qua") in ("OK", "GIU_NGUYEN"))
                    self.diary.add_log(
                        "HOAN_THANH_GHEP_V16",
                        f"Lô {d.name}: Ghép hoàn thiện {ok_cnt}/{len(rows)} video Loop {target_dur:g}s có tiếng mượt + Xuất Bảng Đăng Bài.",
                    )
                except Exception:
                    pass

            def _done():
                self.btn_run_merge.configure(
                    state="normal",
                    fg_color="#00b894",
                    text="🎬 BẮT ĐẦU GHÉP VIDEO SEAMLESS LOOP CÓ TIẾNG MƯỢT MÀ (A-Z)",
                )
                self._refresh_step4_folder_stats()
                self._refresh_global_status()
                self._refresh_step5_diary_ui()
                # Kiểm chứng sau ghép: đếm video hoàn thiện, thừa thì báo rõ.
                _out_mp4s = list((d / "Video_Hoan_Thien").glob("*.mp4")) if (d / "Video_Hoan_Thien").is_dir() else []
                if len(_out_mp4s) > n_merge:
                    self._append_step_log(f"⚠️ Bước 4 ghép ra {len(_out_mp4s)} video, vượt {n_merge} kênh đã chọn — kiểm tra lại thư mục Video_Hoan_Thien, có thể còn video lô cũ chưa dọn.", "warn")
                    self._set_status(1.0, f"⚠️ Đã ghép xong Lô {d.name} nhưng có {len(_out_mp4s)} video (vượt {n_merge} kênh đã chọn).")
                else:
                    self._set_status(1.0, f"✅ Đã ghép xong Lô {d.name} — đúng {len(_out_mp4s)}/{n_merge} video ({target_dur:g}s, Có tiếng mượt mà)! Mở Bảng Đăng Bài để copy caption.")
                # Tự động mở folder Video_Hoan_Thien ngay khi ghép xong
                out_dir = d / "Video_Hoan_Thien"
                if out_dir.is_dir():
                    try:
                        os.startfile(str(out_dir.resolve()))
                    except Exception:
                        pass

            self.after(0, _done)

        threading.Thread(target=_worker, daemon=True).start()

    def _on_open_posting_dashboard(self):
        out_dir = self.current_batch_dir / "Video_Hoan_Thien"
        dash = out_dir / "Bang_Dang_Bai_Facebook_Reels.html"
        csv_path = out_dir / "Bao_Cao_Ghep_Cap.csv"
        # Tự động nâng cấp / tái tạo Bảng Copy Caption Đăng Bài chuẩn mới (Mô tả + Hashtag đầy đủ, Không lấy tiêu đề)
        if csv_path.exists():
            try:
                import importlib.util
                spec = importlib.util.spec_from_file_location("mod_ghep_v16", str(BASE_DIR / "06_Ghep_Video_Hoan_Hao_LOOP_V16.py"))
                mod_ghep = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod_ghep)
                with open(csv_path, "r", encoding="utf-8-sig") as f:
                    rows = list(csv.DictReader(f))
                src_files = [
                    str(p) for p in sorted(self.current_batch_dir.glob("*"))
                    if p.suffix.lower() in (".json", ".html")
                    and "Bang_Dang_Bai" not in p.name
                    and "Bao_Cao_Ghep_Cap" not in p.name
                    and "05_Cong-cu" not in p.name
                ]
                if self.current_json_path and self.current_json_path.exists():
                    src_files.insert(0, str(self.current_json_path))
                recs, _ = mod_ghep.scan_json_data(src_files)
                by_idx = {int(it.get("index", 0)): it for it in (recs or []) if isinstance(it, dict) and it.get("index")}
                by_simple = {it.get("out_simple"): it for it in (recs or []) if isinstance(it, dict) and it.get("out_simple")}
                queue = []
                for idx_i, r in enumerate(rows, 1):
                    img_f = r.get("anh_png", "") or r.get("video_xuat", "")
                    m_num = re.match(r"^(\d+)", img_f)
                    ch_num = int(m_num.group(1)) if m_num else idx_i
                    base_s = mod_ghep.simplify_name(mod_ghep.strip_ext(img_f))
                    m_info = dict(by_idx.get(ch_num) or by_simple.get(base_s) or {})
                    if not m_info.get("caption_raw") and r.get("caption_dang_bai"):
                        m_info["caption_raw"] = r.get("caption_dang_bai", "")
                    if not m_info.get("title_text") and r.get("tieu_de"):
                        m_info["title_text"] = r.get("tieu_de", "")
                    if not m_info.get("channel_text") and r.get("kenh"):
                        m_info["channel_text"] = r.get("kenh", "")
                    if m_info.get("caption_raw"):
                        r["caption_dang_bai"] = m_info["caption_raw"]
                    queue.append({"item": m_info})
                mod_ghep._write_posting_dashboard(out_dir, rows, queue)
            except Exception as e:
                self._append_step_log(f"⚠️ Không thể tái tạo tự động Bảng Đăng Bài: {e}", "warn")

        if dash.exists():
            os.startfile(str(dash))
            self._set_status(1.0, f"🚀 Đã mở Bảng Copy Caption & Kéo Thả Khối: {dash.name}")
        else:
            messagebox.showinfo(
                "Chưa có Bảng Đăng Bài",
                f"Bảng đăng bài sẽ được tạo tự động ngay sau khi ghép video tại:\n{dash}",
            )

    def _on_open_video_output_dir(self):
        """[V51 / V03] Mở đúng folder Video_Hoan_Thien của lô hiện tại hoặc lô vừa dựng gần nhất."""
        out_dir = self.current_batch_dir / "Video_Hoan_Thien"
        has_videos = out_dir.is_dir() and any(out_dir.glob("*.mp4"))

        if not has_videos:
            # Tìm thư mục Lô tương ứng với JSON hiện tại nếu current_batch_dir chưa khớp
            if self.current_json_path and self.current_json_path.exists():
                cand_dir = BASE_DIR / self.current_json_path.stem / "Video_Hoan_Thien"
                if cand_dir.is_dir() and any(cand_dir.glob("*.mp4")):
                    self.current_batch_dir = cand_dir.parent
                    out_dir = cand_dir
                    has_videos = True

        if not has_videos:
            # Quét tìm Folder Lô có Video_Hoan_Thien chứa .mp4 mới nhất trong BASE_DIR
            all_batches = [
                p for p in BASE_DIR.glob("*")
                if p.is_dir() and (p / "Video_Hoan_Thien").is_dir() and any((p / "Video_Hoan_Thien").glob("*.mp4"))
            ]
            if all_batches:
                all_batches.sort(key=lambda p: (p / "Video_Hoan_Thien").stat().st_mtime, reverse=True)
                self.current_batch_dir = all_batches[0]
                out_dir = self.current_batch_dir / "Video_Hoan_Thien"

        out_dir.mkdir(parents=True, exist_ok=True)
        try:
            os.startfile(str(out_dir.resolve()))
            self._set_status(1.0, f"📂 Đã mở thư mục Video Hoàn Thiện: {self.current_batch_dir.name}/Video_Hoan_Thien")
        except Exception as e:
            messagebox.showerror("Không thể mở thư mục", str(e))

    # =========================================================================
    # TAB 5: NHẬT KÝ AI TỰ HỌC 42 KÊNH & CÀI ĐẶT KEY GEMINI / DEEPSEEK
    # =========================================================================
    def _build_tab5_learning_diary(self, parent):
        parent.grid_columnconfigure(0, weight=1)
        parent.grid_rowconfigure(2, weight=1)

        # Khung 1: Cấu hình Key Gemini API & DeepSeek API
        api_frame = ctk.CTkFrame(parent, fg_color="#161f30", corner_radius=10)
        api_frame.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        api_frame.grid_columnconfigure(1, weight=1)
        api_frame.grid_columnconfigure(3, weight=1)

        ctk.CTkLabel(
            api_frame,
            text="🔑 CẤU HÌNH TRÍ TUỆ NHÂN TẠO ĐA TẦNG (GOOGLE GEMINI API + DEEPSEEK API):",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color="#ffd200",
        ).grid(row=0, column=0, columnspan=5, padx=12, pady=(10, 6), sticky="w")

        ctk.CTkLabel(api_frame, text="Gemini API Key:", font=ctk.CTkFont(size=12, weight="bold")).grid(
            row=1, column=0, padx=12, pady=6, sticky="w"
        )
        self.ent_gemini_key = ctk.CTkEntry(api_frame, show="*")
        self.ent_gemini_key.insert(0, self.cfg.data.get("gemini_api_key", ""))
        self.ent_gemini_key.grid(row=1, column=1, padx=6, pady=6, sticky="ew")

        ctk.CTkLabel(api_frame, text="DeepSeek API Key:", font=ctk.CTkFont(size=12, weight="bold")).grid(
            row=1, column=2, padx=12, pady=6, sticky="w"
        )
        self.ent_deepseek_key = ctk.CTkEntry(api_frame, show="*")
        self.ent_deepseek_key.insert(0, self.cfg.data.get("deepseek_api_key", ""))
        self.ent_deepseek_key.grid(row=1, column=3, padx=6, pady=6, sticky="ew")

        def _toggle_tab5_keys():
            cur = self.ent_gemini_key.cget("show")
            nxt = "" if cur == "*" else "*"
            self.ent_gemini_key.configure(show=nxt)
            self.ent_deepseek_key.configure(show=nxt)

        ctk.CTkButton(
            api_frame,
            text="👁️ Hiện/Ẩn",
            width=90,
            height=34,
            fg_color="#334155",
            hover_color="#475569",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=_toggle_tab5_keys,
        ).grid(row=1, column=4, padx=4, pady=6)

        self.btn_test_api = ctk.CTkButton(
            api_frame,
            text="🔌 Lưu & Kiểm Tra Kết Nối API",
            height=34,
            fg_color="#00b894",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._on_save_and_test_api,
        )
        self.btn_test_api.grid(row=1, column=5, padx=12, pady=6)

        self.lbl_api_test_result = ctk.CTkLabel(
            api_frame,
            text="✅ Đã nạp sẵn Gemini API Key & DeepSeek API Key (Hỗ trợ tự động chuyển đổi dự phòng 3 lớp).",
            font=ctk.CTkFont(size=11),
            text_color="#7fe0a0",
        )
        self.lbl_api_test_result.grid(row=2, column=0, columnspan=5, padx=12, pady=(0, 8), sticky="w")

        # Khung 2: Dạy AI học từ tương tác thực tế của từng kênh
        fb_frame = ctk.CTkFrame(parent, fg_color="#141c2b", corner_radius=10)
        fb_frame.grid(row=1, column=0, sticky="ew", pady=(0, 10))

        ctk.CTkLabel(
            fb_frame,
            text="📈 GHI NHẬN KÊNH TƯƠNG TÁC TỐT ĐỂ AI TỰ HỌC & NÂNG CẤP CHẤT LƯỢNG LÔ TIẾP THEO:",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#48d2ff",
        ).pack(padx=12, pady=(8, 4), anchor="w")

        fb_row = ctk.CTkFrame(fb_frame, fg_color="transparent")
        fb_row.pack(fill="x", padx=12, pady=(0, 10))

        ctk.CTkLabel(fb_row, text="Chọn Kênh:", font=ctk.CTkFont(size=12)).pack(side="left", padx=(0, 6))
        self.cmb_feedback_channel = ctk.CTkComboBox(
            fb_row, width=180, values=[f"Kênh {i:02d} — Trung Tính" for i in range(1, 43)]
        )
        self.cmb_feedback_channel.set("Kênh 01 — Trung Tính")
        self.cmb_feedback_channel.pack(side="left", padx=(0, 10))

        ctk.CTkLabel(fb_row, text="Ghi chú bài học (Chủ đề/Câu Hook ăn khách):", font=ctk.CTkFont(size=12)).pack(
            side="left", padx=(0, 6)
        )
        self.ent_feedback_note = ctk.CTkEntry(
            fb_row,
            width=340,
            placeholder_text="VD: Bài về mẹ già + màu hồng đào đạt 50k view, nhiều người chia sẻ...",
        )
        self.ent_feedback_note.pack(side="left", padx=(0, 10))

        ctk.CTkButton(
            fb_row,
            text="🔥 Tương Tác Đỉnh (Viral)",
            height=34,
            fg_color="#e17055",
            hover_color="#c95d44",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=lambda: self._on_submit_channel_feedback("viral"),
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            fb_row,
            text="✅ Giữ Chân Tốt",
            height=34,
            fg_color="#00b894",
            command=lambda: self._on_submit_channel_feedback("good"),
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            fb_row,
            text="⚡ Cần Đổi Hook Mới",
            height=34,
            fg_color="#636e72",
            command=lambda: self._on_submit_channel_feedback("change"),
        ).pack(side="left", padx=4)

        # Khung 3: Hiển thị Hồ sơ 42 Kênh & Nhật ký tiến hóa của AI
        diary_body = ctk.CTkFrame(parent, fg_color="#141c2b", corner_radius=10)
        diary_body.grid(row=2, column=0, sticky="nsew")
        diary_body.grid_rowconfigure(0, weight=1)
        diary_body.grid_columnconfigure(0, weight=3)
        diary_body.grid_columnconfigure(1, weight=2)

        self.txt_channel_profiles = ctk.CTkTextbox(
            diary_body, font=ctk.CTkFont(family="Consolas", size=12), fg_color="#0b101a"
        )
        self.txt_channel_profiles.grid(row=0, column=0, sticky="nsew", padx=(10, 6), pady=10)

        self.txt_diary_events = ctk.CTkTextbox(
            diary_body, font=ctk.CTkFont(family="Consolas", size=12), fg_color="#0b101a"
        )
        self.txt_diary_events.grid(row=0, column=1, sticky="nsew", padx=(6, 10), pady=10)

    def _on_save_and_test_api(self):
        g_key = self.ent_gemini_key.get().strip()
        d_key = self.ent_deepseek_key.get().strip()
        self._sync_api_keys_Across_ui(g_key, d_key)
        self.btn_test_api.configure(state="disabled", text="⏳ Đang kiểm tra...")
        self._set_status(0.4, "⏳ Đang lưu & kiểm tra kết nối Gemini API + DeepSeek API...")

        def _worker():
            res = self.ai_client.test_connections()
            msg = f"✅ Gemini: {res['gemini']}   |   DeepSeek: {res['deepseek']}"
            self.diary.add_log("KIEM_TRA_API", msg)

            def _done():
                self.btn_test_api.configure(state="normal", text="🔌 Lưu & Kiểm Tra Kết Nối API")
                self.lbl_api_test_result.configure(text=msg)
                self._refresh_step5_diary_ui()
                self._set_status(1.0, msg)

            self.after(0, _done)

        threading.Thread(target=_worker, daemon=True).start()

    def _on_submit_channel_feedback(self, rating: str):
        ch_str = self.cmb_feedback_channel.get()
        m = re.search(r"(\d+)", ch_str)
        k_num = int(m.group(1)) if m else 1
        note = self.ent_feedback_note.get().strip()
        self.diary.record_channel_feedback(k_num, rating, note)
        self.ent_feedback_note.delete(0, "end")
        self._refresh_global_status()
        self._refresh_step5_diary_ui()
        self._set_status(1.0, f"📓 Đã lưu bài học tối ưu cho Kênh {k_num:02d} vào AI_Nhat_Ky_Hoc_Tap.json!")

    def _refresh_step5_diary_ui(self):
        self.txt_channel_profiles.delete("1.0", "end")
        self.txt_channel_profiles.insert(
            "end",
            "🏆 HỒ SƠ TỐI ƯU 42 KÊNH (Xếp theo Điểm Tương Tác & Góc Hook):\n"
            "========================================================================\n",
        )
        sorted_ch = sorted(
            self.diary.data.get("ho_so_42_kenh", {}).items(),
            key=lambda kv: kv[1].get("diem_tuong_tac", 0),
            reverse=True,
        )
        for k_name, prof in sorted_ch:
            recent = " | ".join(prof.get("lich_su_tieu_de", [])[-2:])
            self.txt_channel_profiles.insert(
                "end",
                f"• {k_name} [{prof.get('diem_tuong_tac', 88)}đ] — {prof.get('trang_thai', '')}\n"
                f"  + Ô Ma trận: {prof.get('ma_goc_khung')} ({prof.get('mo_ta_goc_khung')})\n"
                f"  + Màu chủ đạo: {prof.get('palette_chu_dao')} | CTA ưu tiên: {prof.get('cta_hieu_qua')} | Đã làm: {prof.get('so_bai_da_xuat')} bài\n"
                f"  + Bài gần nhất: {recent}\n"
                f"  + Ghi chú AI : {prof.get('ghi_chu_hoc_tap', '')}\n"
                f"------------------------------------------------------------------------\n",
            )

        self.txt_diary_events.delete("1.0", "end")
        self.txt_diary_events.insert(
            "end",
            "📓 DÒNG THỜI GIAN NHẬT KÝ HỌC TẬP AI:\n"
            "==================================================\n",
        )
        for ev in self.diary.data.get("nhat_ky_su_kien", [])[:60]:
            self.txt_diary_events.insert(
                "end",
                f"[{ev.get('thoi_gian')}] ({ev.get('loai')})\n👉 {ev.get('noi_dung')}\n\n",
            )

    # =========================================================================
    # CHẠY LIÊN HOÀN 1-CLICK (BƯỚC 1: AI SOẠN JSON -> BƯỚC 2: XUẤT PNG theo số kênh đã chọn)
    # =========================================================================
    def _on_merge_multiple_jsons_dialog(self):
        """Cho phép chọn nhiều file kịch bản JSON để gộp thành 1 Lô Mega-Batch hàng chục / hàng trăm hình .PNG và câu lệnh tạo video không trùng."""
        paths = filedialog.askopenfilenames(
            title="Chọn nhiều file kịch bản JSON để ghép thành 1 lần triển khai lớn (Mega-Batch)",
            initialdir=str(BASE_DIR),
            filetypes=[("JSON / HTML Files", "*.json *.html")],
        )
        if not paths:
            return
        selected_files = [Path(p) for p in paths]
        default_title = f"Lo_Tong_Hop_{len(selected_files)}_Kich_Ban"
        dialog = ctk.CTkInputDialog(
            text=(
                f"Đã chọn {len(selected_files)} file kịch bản JSON.\n"
                "Nhập tên Lô Tổng Hợp (Tool sẽ tự động đặt tên chuẩn MMDD_Tên_Lô_Vxx,\n"
                "khử trùng 100% câu lệnh tạo video và đóng gói đủ bộ công cụ vào Folder Lô mới):"
            ),
            title="📚 Ghép Nhiều JSON Thành 1 Lần Triển Khai",
        )
        custom_name = dialog.get_input()
        if custom_name is None:
            return
        custom_name = custom_name.strip() or default_title

        self._set_status(0.15, f"📚 Đang ghép {len(selected_files)} kịch bản JSON thành 1 Lô lớn & kiểm tra chống trùng câu lệnh video...")

        def _worker():
            try:
                res = brain.merge_multiple_json_files_into_mega_batch(
                    selected_files,
                    custom_batch_name=custom_name,
                    diary=self.diary,
                    force_unique_prompts=True,
                )
                out_json = Path(res["json_path"])
                out_dir = Path(res["batch_dir"])
                tot_ch = res["total_channels"]
                src_cnt = res["source_count"]
                audit = res["audit_report"]
                msg = (
                    f"Đã ghép {src_cnt} kịch bản thành Lô lớn [{res['batch_folder_name']}] gồm {tot_ch} kênh PNG & "
                    f"{tot_ch} câu lệnh tạo video độc bản 100% (đã làm mới {audit['replaced_duplicates']} câu lệnh trùng)."
                )
                ok = True
            except Exception as e:
                ok = False
                msg = str(e)
                out_json = None
                out_dir = None

            def _done():
                if not ok or not out_json or not out_dir:
                    messagebox.showerror("Lỗi ghép nhiều JSON", msg)
                    return
                self.current_json_path = out_json
                self.current_batch_dir = out_dir
                self.ent_json_outname.delete(0, "end")
                self.ent_json_outname.insert(0, out_json.name)
                self.ent_batch_dir.delete(0, "end")
                self.ent_batch_dir.insert(0, str(out_dir))
                # Ghép nhiều JSON là hành động gộp có chủ đích nên tổng số kênh
                # mới là chuẩn: đồng bộ ComboBox theo tổng đó để các bước sau
                # vẽ/ghép đúng tổng, không quay về 42 hay số cũ.
                self._sync_num_channels_from_json(out_json, log_it=False)
                # Preset (V53): gán lại bảng màu + hashtag + Fanpage cho lô gộp.
                self._apply_preset_to_json_file(out_json)
                ok_val, val_msg = brain.validate_json_file(out_json)
                self._load_json_into_step1_preview(out_json, val_msg)
                self._refresh_global_status()
                self._refresh_step2_info()
                self._refresh_step3_prompts()
                self._refresh_step4_folder_stats()
                self._refresh_step5_diary_ui()
                self._set_status(1.0, f"🎉 {msg}")
                if messagebox.askyesno(
                    "🎉 Ghép Nhiều JSON Thành Công",
                    f"{msg}\n\n"
                    f"📄 File JSON tổng hợp: {out_json.name}\n"
                    f"📂 Folder Lô mới (đã có đủ bộ công cụ): {out_dir}\n\n"
                    "Bạn có muốn TỰ ĐỘNG XUẤT NGAY toàn bộ hình ảnh .PNG chất lượng cao vào Folder Lô này không?",
                ):
                    self.select_tab(1)
                    self._on_run_step2_auto_png()

            self.after(0, _done)

        threading.Thread(target=_worker, daemon=True).start()

    def _on_audit_deduplicate_prompts(self):
        """Kiểm tra kỹ câu lệnh tạo video trong JSON hiện tại, đảm bảo không lặp lại bất kỳ video nào trước đó và luôn rực rỡ sắc màu tôn chữ."""
        if not self.current_json_path.exists():
            messagebox.showwarning("Chưa có file JSON", "Vui lòng chọn hoặc tạo file JSON trước.")
            return
        try:
            raw = json.loads(self.current_json_path.read_text(encoding="utf-8"))
            items = raw.get("items", raw) if isinstance(raw, dict) else raw
            if not isinstance(items, list) or not items:
                messagebox.showwarning("JSON rỗng", "File JSON không có danh sách kênh hợp lệ.")
                return
            topic_str = raw.get("topic", self.current_json_path.stem) if isinstance(raw, dict) else self.current_json_path.stem
            audit = brain.audit_and_deduplicate_video_prompts(
                items,
                diary=self.diary,
                force_refresh_all=True,
            )
            replaced_cnt = audit["replaced_duplicates"] + audit["upgraded_visual"]
            total_cnt = audit["total_checked"]
            if isinstance(raw, dict):
                raw["items"] = items
            else:
                raw = {"topic": topic_str, "version": "V06-Deduplicated", "items": items}

            self.current_json_path.write_text(
                json.dumps(raw, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            # Đồng bộ vào bản copy trong current_batch_dir nếu có
            batch_json = self.current_batch_dir / self.current_json_path.name
            if self.current_batch_dir.exists() and batch_json.resolve() != self.current_json_path.resolve():
                batch_json.write_text(
                    json.dumps(raw, ensure_ascii=False, indent=2), encoding="utf-8"
                )

            ok_val, val_msg = brain.validate_json_file(self.current_json_path)
            self._load_json_into_step1_preview(self.current_json_path, val_msg)
            self._refresh_step2_info()
            self._refresh_step3_prompts()
            self._refresh_step5_diary_ui()
            summary = (
                f"✅ Đã kiểm tra chống trùng {total_cnt} câu lệnh tạo video trong {self.current_json_path.name}!\n"
                f"🔄 Đã tự động làm mới {replaced_cnt}/{total_cnt} câu lệnh để đảm bảo:\n"
                f"• 100% KHÔNG LẶP LẠI với kho {audit['historical_total']} video đã tạo trước đó.\n"
                "• Nền tĩnh vật đa sắc màu, bokeh mịn mượt giúp nổi bật tối đa chữ trên màn hình overlay."
            )
            self._set_status(1.0, f"🔍 Đã khử trùng câu lệnh video: làm mới {replaced_cnt}/{total_cnt} câu ({self.current_json_path.name})")
            messagebox.showinfo("Kiểm Tra & Khử Trùng Câu Lệnh Tạo Video", summary)
        except Exception as e:
            messagebox.showerror("Lỗi kiểm tra câu lệnh video", str(e))

    def _on_deploy_date_version_folders(self):
        """Tạo thêm một Folder mới theo Ngày và theo Version có toàn bộ công cụ để sử dụng ở bất kỳ đâu."""
        try:
            res = brain.ensure_daily_and_version_tool_folders(version_num=None, create_next_version=False)
            if self.current_batch_dir.exists():
                brain.deploy_full_toolset_to_folder(self.current_batch_dir, include_versioned_copies=False)
            self.cmb_batch_version.configure(values=self._list_available_batch_versions())
            daily_f = Path(res["daily_folder"])
            nested_v = Path(res["daily_version_folder"])
            root_v = Path(res["root_version_folder"])
            self._set_status(
                1.0,
                f"📦 Đã tạo Folder Ngày ({daily_f.name}) & Folder Version ({nested_v.name}) đầy đủ toàn bộ công cụ!",
            )
            if messagebox.askyesno(
                "Đã Tạo Folder Ngày & Version Đầy Đủ Công Cụ",
                f"Đã đóng gói toàn bộ bộ công cụ (Studio Pro, Brain AI, V50 HTML, Auto Flow V20, Ghép Video V16, File .bat khởi động nhanh, Nhật ký AI) vào:\n\n"
                f"1️⃣ Folder Ngày: {daily_f}\n"
                f"2️⃣ Folder Version trong Ngày: {nested_v}\n"
                f"3️⃣ Folder Version tại Gốc: {root_v}\n\n"
                "Bạn có muốn mở ngay Folder Ngày/Version vừa tạo để kiểm tra không?",
            ):
                os.startfile(str(nested_v))
        except Exception as e:
            messagebox.showerror("Lỗi đóng gói Folder công cụ", str(e))

    def _run_combo_step1_and_step2(self):
        topic = self.ent_topic.get().strip() or "Cổ nhân dạy giữ phúc khí, bình an gia đạo và sức khỏe cuối năm"
        topic = self._preset_topic(topic)  # Preset (V53): AI viết đúng tinh thần nhóm kênh
        n_ch = self.get_num_channels()  # Số kênh duy nhất lấy từ ComboBox Bước 1
        unified_v02 = brain.format_mmdd_v02_name(topic, auto_next_version=True)
        out_name = f"{unified_v02}.json"
        out_path = BASE_DIR / out_name
        batch_dir = BASE_DIR / unified_v02

        self.btn_oneclick_12.configure(state="disabled", text="⏳ ĐANG CHẠY LIÊN HOÀN...")

        def _worker():
            try:
                payload, prov = brain.generate_full_v02_batch(
                    self.ai_client,
                    self.diary,
                    topic=topic,
                    num_channels=n_ch,
                    progress_cb=self._set_status,
                )
                # BÁO RÕ KHI AI KHÔNG TRẢ LỜI (sửa 18/11): prov vẫn là kho nội
                # tại nghĩa toàn bộ lô dựng từ kho mẫu cũ, nội dung sẽ lặp lại.
                if "Kho Tri Thức Nội Tại" in str(prov):
                    self._append_step_log(
                        f"⚠️ AI trực tuyến không trả lời ({prov}) — lô này dựng từ kho nội tại nên nội dung có thể lặp lại bài cũ. Kiểm tra DeepSeek/Gemini rồi chạy lại để có bài mới.",
                        "warn",
                    )
                # CHỐT CHẶN ĐÚNG N (V52) trước khi ghi JSON và trước khi vẽ PNG.
                payload, actual_n, removed_n, short_n = self._enforce_exact_items(payload, n_ch)
                if removed_n:
                    self._append_step_log(f"✂️ AI trả thừa {removed_n} bài — đã cắt về đúng {actual_n} kênh đã chọn, không tạo thừa.", "warn")
                if short_n:
                    self._append_step_log(f"⚠️ AI chỉ trả được {actual_n}/{n_ch} kênh — giữ đúng {actual_n} bài thật, không tự chế thêm bài trùng.", "warn")
                self.effective_num_channels = actual_n
                # Preset (V53): gán lại bảng màu + hashtag + Fanpage vào JSON.
                payload, _preset_n = self._apply_preset_to_payload(payload)
                out_path.write_text(
                    json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
                )
                ok_val, val_msg = brain.validate_json_file(out_path)
                self.current_json_path = out_path
                self.current_batch_dir = batch_dir

                self._cleanup_stale_batch_files(batch_dir, actual_n, clean_png=True, clean_mp4=False, clean_output=False)
                ok_png, png_msg = brain.auto_render_pngs_via_v50_engine(
                    out_path,
                    batch_dir,
                    copy_scripts=True,
                    progress_cb=self._set_status,
                )
                _pngs_combo = sorted(batch_dir.glob("*.png")) if batch_dir.exists() else []
                self._cleanup_stale_batch_files(batch_dir, actual_n, clean_png=True, clean_mp4=False, clean_output=False)
                _pngs_combo = sorted(batch_dir.glob("*.png")) if batch_dir.exists() else []
                if len(_pngs_combo) != actual_n:
                    ok_png = False
                    png_msg = f"⚠️ Liên hoàn vẽ được {len(_pngs_combo)}/{actual_n} ảnh PNG."
                else:
                    png_msg = f"✅ Liên hoàn hoàn tất đúng {actual_n}/{actual_n} kênh: JSON + {actual_n} PNG."
                self.diary.sync_existing_json_batches()
                self.diary.add_log(
                    "CHAY_LIEN_HOAN_1_2",
                    f"Hoàn tất Lô {batch_dir.name}: đúng {actual_n}/{n_ch} kênh ({prov}) -> {png_msg}",
                )

                def _done():
                    self.btn_oneclick_12.configure(
                        state="normal",
                        text=f"⚡ CHẠY LIÊN HOÀN: AI SOẠN JSON\n+ XUẤT {actual_n} ẢNH PNG VÀO LÔ MỚI",
                    )
                    self._load_json_into_step1_preview(out_path, val_msg)
                    self._refresh_global_status()
                    self._refresh_step2_info()
                    self._refresh_step3_prompts()
                    self._refresh_step4_folder_stats()
                    self._refresh_step5_diary_ui()
                    self.select_tab(1)
                    self._set_status(1.0, f"🎉 Liên hoàn hoàn tất! {png_msg}")

                self.after(0, _done)
            except Exception as e:
                import traceback
                traceback.print_exc()
                err_msg = str(e)

                def _on_err_12(msg=err_msg):
                    self.btn_oneclick_12.configure(
                        state="normal",
                        text=f"⚡ CHẠY LIÊN HOÀN: AI SOẠN JSON\n+ XUẤT {n_ch} ẢNH PNG VÀO LÔ MỚI",
                    )
                    self._set_status(0, f"❌ Lỗi chạy liên hoàn: {msg}")
                    self._append_step_log(f"❌ Lỗi chạy liên hoàn: {msg}", "err")

                self.after(0, _on_err_12)

        threading.Thread(target=_worker, daemon=True).start()

    def _on_supply_videos_from_library(self):
        """Tự động chọn video nền phù hợp từ Folder Chứa Video (quét toàn quyền mọi folder con) và copy vào Folder Lô."""
        unified_v02 = brain.format_mmdd_v02_name(self.current_batch_dir.name or self.current_json_path.stem)
        if self.current_batch_dir.name.lower() != unified_v02.lower():
            self.current_batch_dir = BASE_DIR / unified_v02
        self.current_batch_dir.mkdir(parents=True, exist_ok=True)
        target_json = self.current_batch_dir / f"{unified_v02}.json"
        if not target_json.exists() and self.current_json_path.exists():
            try:
                shutil.copy2(self.current_json_path, target_json)
            except Exception:
                pass

        src_video_dir = ""
        if hasattr(self, "ent_video_source_dir"):
            src_video_dir = self.ent_video_source_dir.get().strip()
        if not src_video_dir and hasattr(self, "cfg"):
            src_video_dir = self.cfg.data.get("video_source_folder", "")
        src_path = Path(src_video_dir) if (src_video_dir and Path(src_video_dir).is_dir()) else None

        self._set_status(
            0.25,
            f"🎞️ Đang quét Kho Video Nền ({src_path.name if src_path else 'Mặc định'}) và các folder con để chọn & copy video phù hợp vào [{self.current_batch_dir.name}]...",
        )

        def _worker():
            # Truyền target_count rõ ràng: brain mặc định max(len(items),
            # len(pngs), 42) — không truyền thì lô 5 bài vẫn bị lấy đủ 42 video.
            _n_supply = self.get_effective_num_channels()
            self._cleanup_stale_batch_files(self.current_batch_dir, _n_supply, clean_png=False, clean_mp4=True, clean_output=False)
            res = brain.auto_supply_videos_from_library(
                self.current_batch_dir,
                target_count=_n_supply,
                video_source_dir=src_path,
                only_if_shortage=False,
                progress_cb=self._set_status,
            )
            matches = brain.preview_match_videos_in_batch(
                self.current_batch_dir,
                video_source_dir=src_path,
            )

            def _done():
                self._refresh_global_status()
                self._refresh_step2_info()
                self._refresh_step4_folder_stats()
                self.select_tab(3)
                self.txt_merge_log.delete("1.0", "end")
                header_txt = (
                    f"🎞️ KẾT QUẢ TỰ CHỌN & COPY VIDEO NỀN TỪ KHO VỀ FOLDER: {self.current_batch_dir.name}\n"
                    f"==================================================================================================\n"
                    f"• {res.get('summary')}\n\n"
                    f"🎯 BẢNG GHÉP CẶP THEO THỨ TỰ (01 ➜ {len(matches):02d}) — ẢNH OVERLAY (.PNG) ↔ VIDEO NỀN (.MP4):\n"
                    f"--------------------------------------------------------------------------------------------------\n"
                )
                self._insert_colored_log(self.txt_merge_log, header_txt)
                matched_cnt = 0
                for m in matches:
                    if m["video"] != "(Chưa có video khớp)":
                        matched_cnt += 1
                    kw_str = ", ".join(m["matched_keywords"][:6]) if m["matched_keywords"] else "-"
                    v_name = m["video"]
                    if len(v_name) > 42:
                        v_name = v_name[:39] + "..."
                    sub_info = f" [{m['subfolder']}]" if m.get("subfolder") else ""
                    row_line = f"#{m['index']:02d} | {m['png']:<10} ↔ {v_name:<42} | Điểm: {m['score']:>3}{sub_info} | Từ khóa: {kw_str}\n"
                    row_tag = "warn" if m["video"] == "(Chưa có video khớp)" else "table_row"
                    self._insert_colored_log(self.txt_merge_log, row_line, force_tag=row_tag, auto_scroll=False)
                self._insert_colored_log(
                    self.txt_merge_log,
                    f"--------------------------------------------------------------------------------------------------\n"
                    f"✅ Sẵn sàng ghép {matched_cnt}/{len(matches)} cặp PNG ↔ MP4 nền!\n",
                    force_tag="ok",
                    auto_scroll=True,
                )
                self._set_status(1.0, f"🎞️ {res.get('summary')} (Sẵn sàng ghép {matched_cnt}/{len(matches)} kênh)")

            self.after(0, _done)

        threading.Thread(target=_worker, daemon=True).start()

    def start_auto_pipeline_from_file(
        self,
        input_path: Path,
        custom_batch_name: str = "",
        auto_close: bool = False,
        result_file: Path = None,
    ):
        """
        Chạy tự động toàn trình A-Z trên giao diện Studio (hoặc từ Google Drive):
        Bước 1 (Nhận JSON/MD) -> Bước 2 (Vẽ PNG V50 & Tạo Folder Lô) -> Bước 3 (Tự lấy Video Nền từ Kho 1026 & 00-Video) -> Bước 4 (Ghép Loop V16).
        """
        input_p = Path(input_path).resolve()
        self.select_tab(3)
        self.txt_merge_log.delete("1.0", "end")
        self._insert_colored_log(
            self.txt_merge_log,
            f"🚀 KHỞI CHẠY TỰ ĐỘNG TOÀN TRÌNH A-Z TỪ TỆP: {input_p.name}\n"
            f"==================================================================================================\n",
            force_tag="header",
        )
        if hasattr(self, "btn_oneclick_full_az"):
            self.btn_oneclick_full_az.configure(state="disabled", text="⏳ ĐANG DỰNG PHIM TỰ ĐỘNG A-Z...")
        if hasattr(self, "btn_run_merge"):
            self.btn_run_merge.configure(state="disabled", text="⏳ ĐANG DỰNG PHIM TỰ ĐỘNG A-Z (PNG + KHO VIDEO + GHÉP V16)...")

        def _prog_cb(pct: float, msg: str):
            self._set_status(pct, msg)
            self.after(
                0,
                lambda m=msg + "\n": self._insert_colored_log(self.txt_merge_log, m, auto_scroll=True),
            )

        def _worker():
            try:
                # Với input .md/.txt, brain sẽ tự soạn JSON theo num_channels_if_text
                # (mặc định 42) — truyền đúng số trên ComboBox để không tạo thừa.
                # Với input .json, số bài lấy theo đúng file JSON đó.
                res = brain.run_full_automated_reels_pipeline(
                    input_file_path=input_p,
                    custom_batch_name=custom_batch_name,
                    work_root_dir=BASE_DIR,
                    duration=16.0,
                    crossfade=1.5,
                    fps=0,
                    scale=1,
                    num_channels_if_text=self.get_num_channels(),
                    progress_cb=_prog_cb,
                )
            except Exception as e:
                res = {"ok": False, "error": str(e), "summary": f"❌ Lỗi quy trình tự động: {e}"}
                _prog_cb(0.0, res["summary"])

            if result_file:
                try:
                    Path(result_file).write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
                except Exception:
                    pass

            def _done():
                if res.get("batch_dir"):
                    self.current_batch_dir = Path(res["batch_dir"])
                if res.get("json_path"):
                    self.current_json_path = Path(res["json_path"])
                    # Đồng bộ ComboBox theo JSON thật sự vừa dựng xong.
                    self._sync_num_channels_from_json(self.current_json_path, log_it=False)
                    # Preset (V53): gán bảng màu + hashtag + Fanpage vào JSON
                    # vừa dựng xong. Lưu ý: với input .md/.txt, nội dung bài
                    # do AI viết từ văn bản gốc nên chỉ gán được màu/hashtag/
                    # Fanpage, tinh thần trong câu chữ phụ thuộc văn bản gốc.
                    _n_az = self._apply_preset_to_json_file(self.current_json_path)
                    if _n_az:
                        self._append_step_log(f"🎭 A-Z: đã áp Preset '{self.get_channel_preset()['name']}' vào {self.current_json_path.name} ({_n_az} bài).", "info")
                if hasattr(self, "btn_oneclick_full_az"):
                    self.btn_oneclick_full_az.configure(
                        state="normal",
                        text="🚀 DỰNG TỰ ĐỘNG A-Z (1-CLICK):\nPNG + KHO VIDEO NỀN + GHÉP V16",
                    )
                if hasattr(self, "btn_run_merge"):
                    self.btn_run_merge.configure(
                        state="normal",
                        fg_color="#00b894",
                        text="🎬 BẮT ĐẦU GHÉP VIDEO SEAMLESS LOOP CÓ TIẾNG MƯỢT MÀ (A-Z)",
                    )
                self._refresh_global_status()
                self._refresh_step2_info()
                self._refresh_step3_prompts()
                self._refresh_step4_folder_stats()
                self._refresh_step5_diary_ui()
                # Tự động mở folder Video_Hoan_Thien khi hoàn tất dựng phim tự động
                if res.get("output_dir") and Path(res["output_dir"]).is_dir():
                    try:
                        os.startfile(str(Path(res["output_dir"]).resolve()))
                    except Exception:
                        pass
                if auto_close:
                    self._append_step_log("✅ Đã hoàn tất dựng phim tự động! Tự động đóng Studio sau 2.5s để trả kết quả về Google Drive...", "ok")
                    self.after(2500, self.destroy)

            self.after(0, _done)

        threading.Thread(target=_worker, daemon=True).start()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="REELS AI STUDIO PRO V51")
    parser.add_argument("--auto-pipeline", dest="auto_pipeline", default="", help="Đường dẫn file JSON/MD/TXT để dựng tự động A-Z")
    parser.add_argument("--batch-name", dest="batch_name", default="", help="Tên Lô tuỳ chọn (MMDD_Ten_Lo_Vxx)")
    parser.add_argument("--result-file", dest="result_file", default="", help="Đường dẫn file JSON lưu kết quả chạy tự động")
    parser.add_argument("--auto-close", dest="auto_close", action="store_true", help="Tự động đóng cửa sổ sau khi hoàn tất")
    parser.add_argument("--headless", dest="headless", action="store_true", help="Chạy thẳng không mở cửa sổ GUI")
    args, _ = parser.parse_known_args()

    # Nếu chạy không tham số nhưng phát hiện file `input_kịch_bản_tự_động.json` vừa được tạo bởi auto_drive_deepseek.py (nhỏ hơn 120 giây trước)
    default_auto_input = BASE_DIR / "input_kịch_bản_tự_động.json"
    auto_trigger_file = Path(args.auto_pipeline).resolve() if args.auto_pipeline else None
    auto_close_flag = bool(args.auto_close)

    if not auto_trigger_file and default_auto_input.exists():
        age_sec = time.time() - default_auto_input.stat().st_mtime
        if age_sec < 120 or os.environ.get("REELS_DRIVE_AUTO") == "1":
            auto_trigger_file = default_auto_input
            auto_close_flag = True

    res_fp = Path(args.result_file).resolve() if args.result_file else (BASE_DIR / "auto_pipeline_result.json")

    if args.headless and auto_trigger_file and auto_trigger_file.exists():
        # Headless không có ComboBox: lấy số kênh đã lưu trong config (mặc định 42).
        try:
            _cfg_headless = brain.AIConfigManager()
            _n_headless = int(re.sub(r"[^\d]", "", str(_cfg_headless.data.get("num_channels", 42)))) or 42
        except Exception:
            _n_headless = 42
        _n_headless = max(1, min(1000, _n_headless))
        res_data = brain.run_full_automated_reels_pipeline(
            input_file_path=auto_trigger_file,
            custom_batch_name=args.batch_name,
            work_root_dir=BASE_DIR,
            num_channels_if_text=_n_headless,
        )
        res_fp.write_text(json.dumps(res_data, ensure_ascii=False, indent=2), encoding="utf-8")
        sys.exit(0 if res_data.get("ok") else 1)

    app = ReelsAIStudioApp()
    if auto_trigger_file and auto_trigger_file.exists():
        app.after(
            400,
            lambda: app.start_auto_pipeline_from_file(
                auto_trigger_file,
                custom_batch_name=args.batch_name,
                auto_close=auto_close_flag,
                result_file=res_fp,
            ),
        )
    app.mainloop()