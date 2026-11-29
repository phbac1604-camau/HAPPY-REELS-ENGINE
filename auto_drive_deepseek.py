# -*- coding: utf-8 -*-
"""
====================================================================================
🚀 HỆ THỐNG XƯỞNG PHIM TỰ ĐỘNG GOOGLE DRIVE ↔ DEEPSEEK ↔ REELS AI STUDIO PRO V51 (V03 SIÊU CẤP)
[1030 · V03] Sổ cái "đã dựng xong", không lặp vô hạn khi lỗi, không tải trùng Drive,
Tương thích toàn diện với Engine Đa Kênh V03, chống nghẽn bộ nhớ 85%, tự mở Folder Hoàn Thiện.
Tuỳ chọn dòng lệnh: --once | --dung-lai (ép dựng lại) | --thu-lai (mở lại tệp lỗi) | --khong-gui (không mở Studio)
====================================================================================
Quy trình khép kín 100% không cần thao tác tay:
  1. Tự động quét tệp mới (.json, .md, .txt, .html) từ Google Drive Input Folder
     (hoặc khôi phục xử lý ngay tệp `input_kịch_bản_tự_động.json` đang chờ sẵn tại máy).
  2. Nếu tệp là .md / .txt -> gọi DeepSeek API + Brain V50 biên tập thành trọn bộ kịch bản JSON chuẩn.
  3. Tự động tạo Folder Lô mới (`MMDD_Tên_Lô_Vxx`) có sẵn đầy đủ bộ công cụ dựng phim.
  4. Tự động xuất 100% ảnh `.png` overlay (1080×1920) từ Engine V50.
  5. Tự động chọn & copy video nền `.mp4` phù hợp từ 2 kho:
     - `C:\\Users\\PC\\Downloads\\1026 - Video Reels`
     - `C:\\Users\\PC\\Downloads\\00 - VIDEO Nen Reels theo ngay`
     (kèm tự động gom từ `Downloads` nếu bạn vừa tạo trên Google Flow) vào Folder Lô mới.
  6. Tự động gọi Trình Ghép Video Seamless Loop V16 (`06_Ghep_Video_Hoan_Hao_LOOP_V16.py --auto`)
     ghép hết 100% số hình ảnh `.png` overlay lên số video `.mp4` hiện có.
  7. Tự động tạo thư mục Lô trên Google Drive Output và tải toàn bộ Video hoàn thiện (`.mp4`)
     + `Bang_Dang_Bai_Facebook_Reels.html` + `Bao_Cao_Ghep_Cap.csv` lên Google Drive.
====================================================================================
"""

import os
import io
import re
import sys
import time
import json
import shutil
import subprocess
from pathlib import Path
import requests

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload, MediaFileUpload

import ai_reels_brain as brain

# Đảm bảo hiển thị tiếng Việt chuẩn trên Windows Console
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

BASE_DIR = Path(__file__).resolve().parent

try:
    import security_vault as _vault
except Exception:
    _vault = None

# ==============================================================================
# CẤU HÌNH HỆ THỐNG CỦA BẠN (ĐÃ KẾT NỐI GOOGLE DRIVE & DEEPSEEK)
# ==============================================================================
SCOPES = ["https://www.googleapis.com/auth/drive.file"]
FOLDER_INPUT_ID = os.environ.get("GDRIVE_FOLDER_INPUT_ID", "1pGEuYS_8ExgOlNvmUDAhwjhpz3oPCz8e")
FOLDER_OUTPUT_ID = os.environ.get("GDRIVE_FOLDER_OUTPUT_ID", "1YBCe3sS8xCUVynziDjMMveUqn50gi3MV")
DEEPSEEK_API_KEY = (
    _vault.get_secret("DEEPSEEK_API_KEY", "") if _vault else os.environ.get("DEEPSEEK_API_KEY", "")
)


def _clean_api_key(raw_key: str) -> str:
    k = str(raw_key or "").strip()
    if " " in k:
        k = k.split()[0].strip()
    return k


def _find_auth_file(filename: str) -> Path:
    """Tìm token.json hoặc credentials.json ở thư mục hiện tại, thư mục gốc hoặc Folder Ngày."""
    candidates = [
        BASE_DIR / filename,
        brain.ROOT_WORKSPACE_DIR / filename,
        brain.ROOT_WORKSPACE_DIR / "1028_Bo_Cong_Cu_Reels_AI" / filename,
    ]
    for sub in brain.ROOT_WORKSPACE_DIR.glob("*_Bo_Cong_Cu_Reels_AI"):
        candidates.append(sub / filename)
    for c in candidates:
        if c.exists():
            if c.resolve() != (BASE_DIR / filename).resolve():
                try:
                    shutil.copy2(c, BASE_DIR / filename)
                except Exception:
                    pass
            return BASE_DIR / filename
    return BASE_DIR / filename


def ket_noi_drive():
    """Thiết lập kết nối an toàn với Google Drive."""
    creds = None
    token_path = _find_auth_file("token.json")
    cred_path = _find_auth_file("credentials.json")

    if token_path.exists():
        creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not cred_path.exists():
                raise FileNotFoundError(
                    f"Không tìm thấy tệp xác thực Google Drive `credentials.json` tại {BASE_DIR}"
                )
            flow = InstalledAppFlow.from_client_secrets_file(str(cred_path), SCOPES)
            creds = flow.run_local_server(port=0)
        token_path.write_text(creds.to_json(), encoding="utf-8")
    return build("drive", "v3", credentials=creds)


def tai_tep_tu_drive(service, file_id: str, file_name: str) -> str:
    """Tải tệp nguyên liệu từ Google Drive về máy trạm."""
    request = service.files().get_media(fileId=file_id)
    fh = io.BytesIO()
    downloader = MediaIoBaseDownload(fh, request)
    done = False
    while done is False:
        status, done = downloader.next_chunk()
    fh.seek(0)
    return fh.read().decode("utf-8", errors="replace")


def tao_hoac_lay_thu_muc_drive(service, folder_name: str, parent_id: str) -> str:
    """Tạo thư mục Lô sản xuất trên Google Drive Output để chứa toàn bộ video .mp4 hoàn thiện."""
    safe_name = folder_name.replace("'", "\\'")
    query = (
        f"'{parent_id}' in parents and name = '{safe_name}' "
        f"and mimeType = 'application/vnd.google-apps.folder' and trashed = false"
    )
    res = service.files().list(q=query, fields="files(id, name)", pageSize=1).execute()
    files = res.get("files", [])
    if files:
        return files[0]["id"]
    meta = {
        "name": folder_name,
        "mimeType": "application/vnd.google-apps.folder",
        "parents": [parent_id],
    }
    folder = service.files().create(body=meta, fields="id").execute()
    return folder.get("id")


def liet_ke_tep_tren_drive(service, folder_id: str) -> dict:
    """[1030] Liệt kê tệp đã có trong thư mục Drive: {tên: (id, dung_luong)} để không tải trùng."""
    ket_qua = {}
    page_token = None
    while True:
        res = service.files().list(
            q=f"'{folder_id}' in parents and trashed = false",
            fields="nextPageToken, files(id, name, size)",
            pageSize=200,
            pageToken=page_token,
        ).execute()
        for f in res.get("files", []):
            ket_qua[f["name"]] = (f["id"], int(f["size"]) if f.get("size") else -1)
        page_token = res.get("nextPageToken")
        if not page_token:
            break
    return ket_qua


def tai_tep_len_drive(service, file_path: Path, folder_id: str, mime_type: str = None, existing_id: str = "") -> str:
    """Đẩy tệp thành phẩm (.mp4, .html, .csv, .json) lên Google Drive. Có existing_id thì GHI ĐÈ tệp cũ (không sinh bản trùng)."""
    file_path = Path(file_path)
    if not file_path.exists():
        return ""
    if not mime_type:
        ext = file_path.suffix.lower()
        mime_map = {
            ".mp4": "video/mp4",
            ".html": "text/html",
            ".json": "application/json",
            ".csv": "text/csv",
            ".png": "image/png",
        }
        mime_type = mime_map.get(ext, "application/octet-stream")

    print(f"  [↑] Đang tải [{file_path.name}] lên Google Drive...", flush=True)
    media = MediaFileUpload(str(file_path), mimetype=mime_type, resumable=True)
    if existing_id:
        file = service.files().update(fileId=existing_id, media_body=media, fields="id").execute()
    else:
        file_metadata = {"name": file_path.name, "parents": [folder_id]}
        file = service.files().create(body=file_metadata, media_body=media, fields="id").execute()
    file_id = file.get("id", "")
    print(f"  [✓] Hoàn tất tải lên: {file_path.name} (ID: {file_id})", flush=True)
    return file_id


def tai_tron_bo_ket_qua_len_drive(service, pipeline_res: dict) -> bool:
    """
    Tải video hoàn thiện (.mp4) + Bảng đăng bài HTML + Báo cáo CSV lên Google Drive Output.
    [1030] Tệp đã có trên Drive (cùng tên, cùng dung lượng) thì BỎ QUA; cùng tên khác dung lượng thì GHI ĐÈ.
    Trả về True nếu mọi tệp đã nằm đủ trên Drive.
    """
    if not service:
        return False
    batch_name = pipeline_res.get("batch_name") or "Lo_Video_Reels_Hoan_Thien"
    out_dir = Path(pipeline_res.get("output_dir", ""))
    if not out_dir.exists():
        print(f"[!] Không tìm thấy thư mục Video_Hoan_Thien tại: {out_dir}")
        return False

    mp4_files = sorted(out_dir.glob("*.mp4"))
    if not mp4_files:
        print(f"[!] Chưa có file .mp4 hoàn thiện nào trong {out_dir}")
        return False

    print(f"\n[☁️] Đang tạo/lấy thư mục Lô [{batch_name}] trên Google Drive Output...")
    drive_batch_folder_id = tao_hoac_lay_thu_muc_drive(service, batch_name, FOLDER_OUTPUT_ID)

    try:
        da_co = liet_ke_tep_tren_drive(service, drive_batch_folder_id)
    except Exception as e:
        print(f"  [!] Không liệt kê được tệp đã có trên Drive ({e}) — sẽ tải đầy đủ.")
        da_co = {}

    def _tai_neu_can(p: Path, mime=None) -> str:
        """'bo_qua' | 'ok' | 'loi'"""
        cu = da_co.get(p.name)
        if cu and cu[1] == p.stat().st_size:
            print(f"  [⏭️] Đã có trên Drive, bỏ qua: {p.name}", flush=True)
            return "bo_qua"
        try:
            tai_tep_len_drive(service, p, drive_batch_folder_id, mime_type=mime, existing_id=(cu[0] if cu else ""))
            return "ok"
        except Exception as e:
            print(f"  [!] Lỗi tải {p.name}: {e}")
            return "loi"

    for extra_p in [
        out_dir / "Bang_Dang_Bai_Facebook_Reels.html",
        out_dir / "Bao_Cao_Ghep_Cap.csv",
        Path(pipeline_res.get("json_path") or "."),
    ]:
        if extra_p.is_file():
            _tai_neu_can(extra_p)

    moi, bo_qua, loi = 0, 0, 0
    for idx, mp4_p in enumerate(mp4_files, 1):
        print(f"[☁️ {idx:02d}/{len(mp4_files):02d}] {mp4_p.name}")
        kq = _tai_neu_can(mp4_p, mime="video/mp4")
        if kq == "ok":
            moi += 1
        elif kq == "bo_qua":
            bo_qua += 1
        else:
            loi += 1

    print(
        f"\n[🎉] Drive (Thư mục: {batch_name}): tải mới {moi}, đã có sẵn {bo_qua}, lỗi {loi} / {len(mp4_files)} video."
    )
    return loi == 0


def goi_deepseek_chuyen_van_ban_thanh_json_lo(raw_text: str, hint_name: str = "") -> dict:
    """
    Khi người dùng tải file .md hoặc .txt lên Google Drive:
    Sử dụng DeepSeek API Key + hệ thống Brain V50 để biên tập thành trọn bộ JSON chuẩn V02/V50
    (có đầy đủ danh sách `items`, `out`, `title`, `lines` viết hoa đầu dòng, `outro`, `sig`, `video_prompt`).
    """
    print("[*] Đang gửi văn bản cho DeepSeek AI + Brain V50 để biên tập trọn bộ kịch bản JSON Reels...")
    cfg = brain.AIConfigManager()
    clean_key = _clean_api_key(DEEPSEEK_API_KEY)
    if clean_key:
        cfg.data["deepseek_api_key"] = clean_key
        cfg.save()
    ai_client = brain.MultiLayerAIClient(cfg)
    diary = brain.ReelsLearningDiary()

    first_lines = [ln.strip("#* \t") for ln in raw_text.splitlines() if ln.strip()]
    topic_title = first_lines[0][:90] if first_lines else (hint_name or "Gia đình vợ chồng thấu hiểu bình an")
    topic_prompt = f"{topic_title} | Nội dung chi tiết: {raw_text[:1800]}"

    # [1030 · V03] Tự động trích xuất số kênh mong muốn nếu văn bản có nêu (VD: "Số kênh: 21" hoặc "60 kênh")
    m_ch = re.search(r"(?:số\s*kênh|channels?|kênh)\s*[:=]?\s*(\d+)", raw_text, re.IGNORECASE)
    desired_channels = int(m_ch.group(1)) if m_ch and 1 <= int(m_ch.group(1)) <= 1000 else 42

    payload, prov = brain.generate_full_v02_batch(
        ai_client,
        diary,
        topic=topic_prompt,
        num_channels=desired_channels,
    )
    print(f"[+] Đã biên tập xong kịch bản JSON ({len(payload.get('items', []))} kênh) qua {prov}!")
    return payload


def kich_hoat_dung_phim(
    json_file_path: str,
    custom_batch_name: str = "",
    use_studio_gui: bool = True,
    force: bool = False,
) -> dict:
    """
    Kích hoạt quy trình dựng phim tự động A-Z (xuất PNG -> chọn video nền từ Kho -> ghép Seamless Loop V16).
    [1030] - Kịch bản đã dựng xong (theo Sổ cái, nhận theo NỘI DUNG) thì KHÔNG dựng lại.
           - Studio đã chạy mà lỗi thì KHÔNG chạy lặp lần 2 bằng Brain (trước đây dựng 2 lần, lỗi 2 lần).
           - Không bao giờ ném lỗi ra ngoài: luôn trả về dict có ok/summary/error.
    """
    input_p = Path(json_file_path).resolve()
    print(f"\n[*] Đang kích hoạt Xưởng Dựng Phim Tự Động A-Z từ tệp: {input_p.name}")

    if not force:
        fp = brain.script_fingerprint_from_file(input_p)
        done_e = brain.ledger_script_done(fp) if fp else None
        if done_e:
            msg = (
                f"⏭️ Kịch bản này đã dựng xong ở Lô [{done_e.get('batch_name')}] "
                f"(lúc {done_e.get('updated_at', '?')}) — KHÔNG dựng lại."
            )
            print(f"[+] {msg}")
            return brain._result_from_ledger(done_e, fp, msg)

    result_file = BASE_DIR / "auto_pipeline_result.json"
    if result_file.exists():
        try:
            result_file.unlink()
        except Exception:
            pass

    studio_script = BASE_DIR / "01_Reels_AI_Studio_Pro.py"
    if use_studio_gui and not force and studio_script.exists():
        try:
            cmd = [
                sys.executable,
                "-u",
                str(studio_script),
                "--auto-pipeline",
                str(input_p),
                "--result-file",
                str(result_file),
                "--auto-close",
            ]
            if custom_batch_name:
                cmd.extend(["--batch-name", custom_batch_name])
            child_env = os.environ.copy()
            child_env["REELS_DRIVE_AUTO"] = "1"
            child_env["REELS_AUTO_CONFIRM"] = "1"
            subprocess.run(cmd, cwd=str(BASE_DIR), env=child_env, check=False)
        except Exception as e:
            print(f"[!] Cảnh báo khi gọi giao diện Studio: {e}. Chuyển sang chạy trực tiếp qua Brain Engine...")

    if result_file.exists():
        try:
            res_data = json.loads(result_file.read_text(encoding="utf-8"))
            if res_data.get("ok") and res_data.get("rendered_count", 0) > 0:
                print(f"[+] {res_data.get('summary')}")
                return res_data
            # Studio ĐÃ chạy rồi nhưng không thành công -> không chạy lặp lại cùng một việc (tránh dựng 2 lần)
            print(f"[!] Studio đã chạy nhưng chưa hoàn tất: {res_data.get('summary') or res_data.get('error')}")
            res_data.setdefault("ok", False)
            return res_data
        except Exception:
            pass

    print("[*] Đang thực thi trực tiếp quy trình dựng phim tự động qua Brain Engine...")
    try:
        res_data = brain.run_full_automated_reels_pipeline(
            input_file_path=input_p,
            custom_batch_name=custom_batch_name,
            work_root_dir=BASE_DIR,
            force=force,
        )
    except Exception as e:
        import traceback
        traceback.print_exc()
        res_data = {"ok": False, "error": str(e), "summary": f"❌ Lỗi quy trình dựng phim: {e}"}
    try:
        result_file.write_text(json.dumps(res_data, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass
    return res_data


def _da_du_video(res: dict) -> bool:
    """Đã ghép đủ video cho TẤT CẢ ảnh PNG của Lô chưa (không chỉ 'có ít nhất 1 video')."""
    need = int(res.get("png_count") or 0)
    got = int(res.get("rendered_count") or 0)
    return bool(res.get("ok")) and got >= max(need, 1)


def _derive_batch_name_from_json(json_path: Path, fallback_name: str = "") -> str:
    """Suy luận tên Folder Lô chuẩn MMDD_Ten_Lo_Vxx từ file JSON."""
    if fallback_name and fallback_name.lower() not in ("input_kịch_bản_tự_động", "input_kich_ban_tu_dong"):
        return brain.format_mmdd_v02_name(fallback_name, auto_next_version=False)
    try:
        data = json.loads(json_path.read_text(encoding="utf-8", errors="ignore"))
        items = data.get("items", data) if isinstance(data, dict) else data
        if isinstance(items, list) and items and isinstance(items[0], dict):
            first_out = str(items[0].get("out") or "")
            first_title = items[0].get("title", "")
            if isinstance(first_title, list):
                first_title = " ".join(str(x) for x in first_title)
            if "vo chong" in brain.slugify_vi(first_title + " " + first_out):
                return f"{brain.get_mmdd_prefix()}_Reels_Vo_Chong_Thau_Hieu_Nhau_V02"
            slug = brain.slugify_vi(first_title or first_out)[:36].strip("-_").replace("-", "_").title()
            if slug:
                return brain.format_mmdd_v02_name(f"Reels_{slug}", auto_next_version=False)
    except Exception:
        pass
    return f"{brain.get_mmdd_prefix()}_Reels_Vo_Chong_Thau_Hieu_Nhau_V02"


FORCE_REBUILD = "--dung-lai" in sys.argv      # ép dựng lại từ đầu (bỏ qua Sổ cái)
KHONG_GUI = "--khong-gui" in sys.argv         # chạy thẳng Brain Engine, không mở cửa sổ Studio
MAX_LAN_LOI = 3                               # một tệp Drive lỗi quá 3 lần thì dừng thử (dùng --thu-lai để mở lại)


def xu_ly_tep_kich_ban_cho_san_tai_may(service=None):
    """
    Nếu có `input_kịch_bản_tự_động.json` đã tải về máy nhưng chưa dựng xong video -> làm tiếp (bỏ qua phần đã xong).
    [1030] Nhận diện theo NỘI DUNG (Sổ cái): hôm qua dựng rồi thì hôm nay không dựng lại dù Folder Lô đổi ngày.
    """
    pending_json = BASE_DIR / "input_kịch_bản_tự_động.json"
    if not pending_json.exists():
        return False

    fp = brain.script_fingerprint_from_file(pending_json)
    try:
        raw_data = json.loads(pending_json.read_text(encoding="utf-8", errors="ignore"))
        items = raw_data.get("items", raw_data) if isinstance(raw_data, dict) else raw_data
        expected_cnt = len(items) if isinstance(items, list) else 0
    except Exception:
        expected_cnt = 0

    ledger_e = brain.ledger_get_script(fp) if fp else {}
    done_e = None if FORCE_REBUILD else (brain.ledger_script_done(fp, expected_cnt) if fp else None)

    batch_name = (ledger_e.get("batch_name") if ledger_e else "") or _derive_batch_name_from_json(pending_json)

    if done_e:
        print(
            f"\n[⏭️] Kịch bản chờ sẵn đã dựng xong ở Lô [{done_e.get('batch_name')}] — KHÔNG dựng lại."
        )
        if service and not done_e.get("uploaded"):
            res_old = brain._result_from_ledger(done_e, fp, "")
            try:
                if tai_tron_bo_ket_qua_len_drive(service, res_old):
                    brain.ledger_update_script(fp, uploaded=True)
            except Exception as e:
                print(f"[!] Lỗi khi tải thành phẩm cũ lên Google Drive: {e}")
        archived = BASE_DIR / f"da_xu_ly_{batch_name}.json"
        try:
            shutil.move(str(pending_json), str(archived))
        except Exception:
            pass
        return False

    print(
        f"\n[⚡] Phát hiện kịch bản đang chờ hoàn tất: {pending_json.name} "
        f"(Lô: {batch_name}, ledger: {ledger_e.get('status', 'mới')}) — sẽ làm tiếp, bỏ qua phần đã xong."
    )
    res = kich_hoat_dung_phim(
        str(pending_json), custom_batch_name=batch_name,
        use_studio_gui=not KHONG_GUI, force=FORCE_REBUILD,
    )
    if _da_du_video(res):
        try:
            if tai_tron_bo_ket_qua_len_drive(service, res):
                brain.ledger_update_script(res.get("fingerprint") or fp, uploaded=True)
        except Exception as e:
            print(f"[!] Lỗi khi tải thành phẩm lên Google Drive: {e}")
        archived = BASE_DIR / f"da_xu_ly_{batch_name}.json"
        try:
            shutil.copy2(pending_json, archived)
            pending_json.unlink()
        except Exception:
            pass
        return True
    print(f"[!] Chưa dựng đủ video cho tệp chờ: {res.get('summary')} — lần chạy sau sẽ làm tiếp.")
    return False


def xu_ly_mot_tep_drive(service, item: dict) -> str:
    """Xử lý 1 tệp từ Drive Input. Trả về: 'done' | 'skipped_done' | 'partial' (ném lỗi nếu hỏng)."""
    file_id = item["id"]
    file_name = item["name"]
    file_stem = Path(file_name).stem
    ext = Path(file_name).suffix.lower()

    noi_dung_goc = tai_tep_tu_drive(service, file_id, file_name)
    duong_dan_json_tam = BASE_DIR / "input_kịch_bản_tự_động.json"

    if ext == ".json":
        print("[*] Định dạng JSON hợp lệ. Đang nạp thẳng vào xưởng dựng phim...")
        try:
            json.loads(noi_dung_goc)
            duong_dan_json_tam.write_text(noi_dung_goc, encoding="utf-8")
            (BASE_DIR / file_name).write_text(noi_dung_goc, encoding="utf-8")
        except json.JSONDecodeError:
            print("[!] Tệp JSON bị lỗi cú pháp! Đang nhờ DeepSeek AI & Brain V50 sửa lỗi...")
            payload_fixed = goi_deepseek_chuyen_van_ban_thanh_json_lo(noi_dung_goc, hint_name=file_stem)
            duong_dan_json_tam.write_text(json.dumps(payload_fixed, ensure_ascii=False, indent=2), encoding="utf-8")
    elif ext in (".md", ".txt"):
        print(f"[*] Định dạng văn bản ({ext}). Đang chuyển cho DeepSeek AI & Brain V50 biên tập kịch bản...")
        payload_new = goi_deepseek_chuyen_van_ban_thanh_json_lo(noi_dung_goc, hint_name=file_stem)
        duong_dan_json_tam.write_text(json.dumps(payload_new, ensure_ascii=False, indent=2), encoding="utf-8")
    elif ext == ".html":
        duong_dan_html_tam = BASE_DIR / file_name
        duong_dan_html_tam.write_text(noi_dung_goc, encoding="utf-8")
        duong_dan_json_tam = duong_dan_html_tam

    # [1030] Kịch bản này (theo nội dung) đã dựng xong trước đây? -> không dựng lại
    fp = brain.script_fingerprint_from_file(duong_dan_json_tam)
    done_e = None if FORCE_REBUILD else (brain.ledger_script_done(fp) if fp else None)
    if done_e:
        print(
            f"[⏭️] [{file_name}] trùng nội dung với kịch bản đã dựng xong ở Lô [{done_e.get('batch_name')}] "
            f"— KHÔNG dựng lại."
        )
        if service and not done_e.get("uploaded"):
            try:
                if tai_tron_bo_ket_qua_len_drive(service, brain._result_from_ledger(done_e, fp, "")):
                    brain.ledger_update_script(fp, uploaded=True)
            except Exception as e:
                print(f"[!] Lỗi khi bổ sung tải thành phẩm lên Drive: {e}")
        if duong_dan_json_tam.name == "input_kịch_bản_tự_động.json" and duong_dan_json_tam.exists():
            try:
                duong_dan_json_tam.unlink()
            except Exception:
                pass
        return "skipped_done"

    ledger_e = brain.ledger_get_script(fp) if fp else {}
    clean_batch_name = ledger_e.get("batch_name") or brain.format_mmdd_v02_name(file_stem, auto_next_version=False)

    res = kich_hoat_dung_phim(
        str(duong_dan_json_tam),
        custom_batch_name=clean_batch_name,
        use_studio_gui=not KHONG_GUI,
        force=FORCE_REBUILD,
    )

    if not _da_du_video(res):
        raise RuntimeError(f"Dựng chưa đủ video: {res.get('summary') or res.get('error')}")

    up_ok = tai_tron_bo_ket_qua_len_drive(service, res)
    if up_ok:
        brain.ledger_update_script(res.get("fingerprint") or fp, uploaded=True)
        try:
            service.files().delete(fileId=file_id).execute()
            print(f"[✓] Đã dọn tệp nguyên liệu [{file_name}] khỏi hộp thư đến trên Drive.")
        except Exception as del_err:
            print(f"[!] Không thể xóa tệp nguyên liệu trên Drive: {del_err}")
    else:
        raise RuntimeError("Tải thành phẩm lên Drive chưa đủ — lần sau sẽ chỉ tải phần còn thiếu.")
    if duong_dan_json_tam.exists() and duong_dan_json_tam.name == "input_kịch_bản_tự_động.json":
        try:
            duong_dan_json_tam.unlink()
        except Exception:
            pass
    return "done"


def main():
    # Đồng bộ API Key sạch vào cấu hình chung của Studio
    clean_ds_key = _clean_api_key(DEEPSEEK_API_KEY)
    cfg = brain.AIConfigManager()
    if clean_ds_key and cfg.data.get("deepseek_api_key") != clean_ds_key:
        cfg.data["deepseek_api_key"] = clean_ds_key
        cfg.save()

    if "--thu-lai" in sys.argv:
        brain.ledger_reset_drive_errors()
        print("[♻️] Đã mở lại các tệp Drive từng bị đánh dấu lỗi.")

    lib_entries = brain.get_or_build_video_library_index(force_refresh=False)
    print("====================================================================================")
    print(">>> Hệ thống xưởng phim Drive - DeepSeek V03 Siêu Cấp (.md, .json, .txt, .html) đã sẵn sàng!")
    print(f">>> Kho Video Nền sẵn sàng: {len(lib_entries):,} video từ [1026 - Video Reels] & [00 - VIDEO Nen Reels theo ngay]")
    print(f">>> Sổ cái đã dựng: {brain.LEDGER_FILE}")
    print("====================================================================================")

    service = None
    try:
        service = ket_noi_drive()
        print("[+] Đã kết nối Google Drive thành công!")
    except Exception as e:
        print(f"[!] Cảnh báo kết nối Google Drive: {e}")

    try:
        xu_ly_tep_kich_ban_cho_san_tai_may(service=service)
    except Exception as e:
        print(f"[!] Lỗi khi xử lý tệp chờ sẵn: {e}")

    if "--once" in sys.argv:
        return

    da_bao_dung_thu = set()
    while True:
        try:
            if service is None:
                service = ket_noi_drive()

            query = f"'{FOLDER_INPUT_ID}' in parents and trashed = false"
            results = (
                service.files()
                .list(q=query, pageSize=30, orderBy="createdTime", fields="files(id, name, mimeType)")
                .execute()
            )
            items = results.get("files", [])

            for item in items:
                file_id, file_name = item["id"], item["name"]
                if Path(file_name).suffix.lower() not in (".md", ".json", ".txt", ".html"):
                    continue

                rec = brain.ledger_get_drive_file(file_id)
                if rec.get("status") in ("done", "skipped_done"):
                    continue
                if rec.get("status") == "error" and int(rec.get("fails", 0)) >= MAX_LAN_LOI:
                    if file_id not in da_bao_dung_thu:
                        da_bao_dung_thu.add(file_id)
                        print(
                            f"[⛔] [{file_name}] đã lỗi {rec.get('fails')} lần ({rec.get('error', '')[:120]}). "
                            f"Dừng thử lại. Sửa nguyên nhân rồi chạy lại với --thu-lai."
                        )
                    continue

                print(f"\n[+] Phát hiện tệp mới từ Drive: {file_name}")
                brain.ledger_update_drive_file(file_id, name=file_name, status="running")
                try:
                    kq = xu_ly_mot_tep_drive(service, item)
                    brain.ledger_update_drive_file(file_id, status=kq, fails=0, error="")
                except Exception as e:
                    import traceback
                    traceback.print_exc()
                    fails = int(rec.get("fails", 0)) + 1
                    # Lỗi dữ liệu/đường dẫn thử lại vẫn y hệt -> dừng ngay, không phí 3 lần
                    if isinstance(e, (ValueError, FileNotFoundError)) or "Không xuất được ảnh PNG" in str(e):
                        fails = MAX_LAN_LOI
                    brain.ledger_update_drive_file(file_id, status="error", fails=fails, error=str(e)[:300])
                    print(f"[!] Lỗi khi xử lý [{file_name}] (lần {fails}/{MAX_LAN_LOI}): {e}")

            time.sleep(10)
        except Exception as e:
            print(f"[!] Lỗi hệ thống vòng lặp Drive: {e}")
            time.sleep(30)


if __name__ == "__main__":
    main()
