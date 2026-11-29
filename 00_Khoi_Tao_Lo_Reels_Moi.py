#!/usr/bin/env python3
"""
00_Khoi_Tao_Lo_Reels_Moi.py — CÔNG CỤ KHỞI TẠO & ĐÓNG GÓI LÔ SẢN XUẤT REELS TỰ ĐỘNG (1-CLICK)
================================================================================================
Chức năng:
 1. Tự động kiểm tra chất lượng file .JSON theo chuẩn V42/V50 (0 lỗi, 0 cảnh báo).
 2. Tự động nhúng thẳng dữ liệu .JSON vào file công cụ 05_Cong-cu-chu-man-hinh-V50-SoThuTuDuoiAnh.html
    (không cần mở file JSON để copy-paste thủ công nữa!).
 3. Tuỳ chọn tạo Thư Mục Lô Sản Xuất Mới gồm:
    - File .html đã nhúng sẵn dữ liệu JSON (mở lên là bấm Xuất PNG ngay)
    - File .json gốc
    - Bản sao 04_Auto_Video_Flow_V20.py & 06_Ghep_Video_Hoan_Hao_LOOP_V16.py
"""
import os
import sys
import re
import json
import base64
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

HTML_TEMPLATE_NAME = "05_Cong-cu-chu-man-hinh-V50-SoThuTuDuoiAnh.html"
FLOW_SCRIPT_NAME = "04_Auto_Video_Flow_V20.py"
MERGE_SCRIPT_NAME = "06_Ghep_Video_Hoan_Hao_LOOP_V16.py"
VALIDATOR_PATHS = [
    Path(r"C:\Users\PC\.gemini\config\skills\json-render-video-reels-v02\scripts\validate_json.py"),
    Path(__file__).parent / "validate_json.py",
]


def find_validator():
    for p in VALIDATOR_PATHS:
        if p.exists():
            return p
    return None


def validate_json_file(json_path: Path) -> bool:
    validator = find_validator()
    if not validator:
        print("ℹ️ Không tìm thấy validate_json.py, bỏ qua bước kiểm tra sâu.")
        return True
    print(f"🔍 Đang kiểm tra chuẩn V42/V50 cho: {json_path.name} ...")
    res = subprocess.run([sys.executable, str(validator), str(json_path)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.stdout:
        print(res.stdout.strip())
    if res.returncode != 0:
        print(f"⚠️ File JSON có lỗi cần lưu ý:\n{res.stderr}")
        return False
    return True


def format_mmdd_v02_name(raw_name: str, parsed_json=None) -> str:
    """Chuẩn hoá tên file/thư mục về định dạng thống nhất: MMDD_Tên_File_V02."""
    try:
        import ai_reels_brain as brain
        if parsed_json is not None:
            return brain.format_mmdd_v02_from_items(parsed_json, fallback_topic=raw_name)
        return brain.format_mmdd_v02_name(raw_name)
    except Exception:
        mmdd = datetime.now().strftime("%m%d")
        s = re.sub(r"\.(json|html|png|mp4)$", "", str(raw_name or "").strip(), flags=re.IGNORECASE)
        s = re.sub(r"^(?:Lo_Reels_|05_SanSang_)+", "", s, flags=re.IGNORECASE)
        m = re.match(r"^(\d{4})_(.+)$", s)
        if m:
            mmdd, s = m.group(1), m.group(2)
        s = re.sub(r"_(?:v0?2|auto)$", "", s, flags=re.IGNORECASE)
        s = re.sub(r"[^a-zA-Z0-9_]+", "_", s).strip("_").lower() or "lo_reels_42_kenh"
        return f"{mmdd}_{s}_V02"


def build_embedded_html(template_path: Path, json_text: str, out_html_path: Path, v02_folder_name: str = ""):
    """Nhúng trực tiếp JSON vào #ktcs-embed-data, #bot-data-v17 và #tenFolderV02 của file HTML V50."""
    html_raw = template_path.read_text(encoding="utf-8")

    # Chuẩn hoá JSON
    parsed = json.loads(json_text)
    clean_json_str = json.dumps(parsed, ensure_ascii=False, indent=2)
    unified_v02 = format_mmdd_v02_name(v02_folder_name or out_html_path.stem, parsed_json=parsed)

    export_data = {
        "v": 2,
        "tab2_json": clean_json_str,
        "tab2_hist": [clean_json_str],
        "tab2_hist_idx": 0,
        "ten_folder_v02": unified_v02,
    }
    b64_payload = base64.b64encode(json.dumps(export_data, ensure_ascii=False).encode("utf-8")).decode("ascii")

    # 1. Cập nhật <script id="ktcs-embed-data" type="application/json">...</script>
    html_out = re.sub(
        r'(<script[^>]*id=["\']ktcs-embed-data["\'][^>]*>)[\s\S]*?(</script>)',
        lambda m: f"{m.group(1)}{b64_payload}{m.group(2)}",
        html_raw,
        count=1,
        flags=re.IGNORECASE,
    )

    # 1b. Điền sẵn value cho ô #tenFolderV02
    html_out = re.sub(
        r'(<input[^>]*id=["\']tenFolderV02["\'][^>]*?)>',
        lambda m: (
            re.sub(r'\s*value=["\'][^"\']*["\']', "", m.group(1))
            + f' value="{unified_v02}">'
        ),
        html_out,
        count=1,
        flags=re.IGNORECASE,
    )

    # 2. Xoá bot-data-v17 cũ (nếu có) và chèn <script id="bot-data-v17" type="application/json"> trước </body>
    html_out = re.sub(
        r'<script[^>]*id=["\']bot-data-v17["\'][^>]*>[\s\S]*?</script>',
        "",
        html_out,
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


def create_batch_package(json_path: Path, create_subfolder: bool = False):
    base_dir = json_path.parent
    template_path = base_dir / HTML_TEMPLATE_NAME
    if not template_path.exists():
        raise FileNotFoundError(f"Không tìm thấy công cụ HTML mẫu: {template_path}")

    json_text = json_path.read_text(encoding="utf-8")
    parsed = json.loads(json_text)
    unified_v02 = format_mmdd_v02_name(json_path.stem, parsed_json=parsed)

    if create_subfolder:
        target_dir = base_dir / unified_v02
        target_dir.mkdir(exist_ok=True)
        shutil.copy2(json_path, target_dir / f"{unified_v02}.json")
        try:
            import ai_reels_brain as brain
            brain.deploy_full_toolset_to_folder(target_dir, include_versioned_copies=False)
        except Exception:
            for script_name in (FLOW_SCRIPT_NAME, MERGE_SCRIPT_NAME):
                sp = base_dir / script_name
                if sp.exists():
                    shutil.copy2(sp, target_dir / script_name)
    else:
        target_dir = base_dir

    out_html_name = f"{unified_v02}.html"
    out_html_path = target_dir / out_html_name
    build_embedded_html(template_path, json_text, out_html_path, v02_folder_name=unified_v02)
    print(f"✅ Đã tạo file HTML chuẩn V02 nhúng sẵn JSON: {out_html_path}")
    if create_subfolder:
        print(f"📂 Đã đóng gói trọn bộ lô sản xuất chuẩn MMDD_V02 vào thư mục: {target_dir}")
    return out_html_path


def main():
    work_dir = Path(".")
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    flags = {a for a in sys.argv[1:] if a.startswith("-")}
    create_folder = "--create-folder" in flags or "-f" in flags

    if args:
        json_files = [Path(a) for a in args if Path(a).exists()]
    else:
        all_jsons = sorted(work_dir.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
        if not all_jsons:
            print("❌ Không tìm thấy file .json nào trong thư mục hiện tại.")
            return
        print("\n" + "=" * 70)
        print("🚀 KHỞI TẠO NHANH LÔ SẢN XUẤT VIDEO REELS (TỰ NHÚNG JSON VÀO HTML V50)")
        print("=" * 70)
        for i, p in enumerate(all_jsons, 1):
            print(f"  {i}. {p.name}")
        print(f"  {len(all_jsons) + 1}. 🌟 Xử lý TẤT CẢ các file .json trên")
        choice = input(f"\n👉 Chọn file JSON [Enter = 1 ({all_jsons[0].name})]: ").strip() or "1"
        if choice.isdigit() and int(choice) == len(all_jsons) + 1:
            json_files = all_jsons
        elif choice.isdigit() and 1 <= int(choice) <= len(all_jsons):
            json_files = [all_jsons[int(choice) - 1]]
        else:
            json_files = [all_jsons[0]]

        ans_folder = input("📂 Bạn có muốn tạo Thư Mục Lô Mới riêng (kèm sẵn script 04 & 06) không? (y/N): ").strip().lower()
        create_folder = ans_folder == "y"

    for jp in json_files:
        validate_json_file(jp)
        create_batch_package(jp, create_subfolder=create_folder)


if __name__ == "__main__":
    main()
