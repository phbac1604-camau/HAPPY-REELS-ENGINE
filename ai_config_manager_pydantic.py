import json
from pathlib import Path
from pydantic import BaseModel, Field

# =====================================================================
# 1. ĐỊNH NGHĨA LƯỚI LỌC BẢO VỆ DỮ LIỆU BẰNG PYDANTIC
# =====================================================================
class AppConfigSchema(BaseModel):
    """
    Đây là lớp 'cảnh vệ', quy định nghiêm ngặt kiểu dữ liệu và giá trị mặc định.
    Bất kỳ dữ liệu nào đọc từ file lên đều phải đi qua màng lọc này.
    """
    ui_scale: str = Field(default="105% (Rõ đẹp)")
    window_size_preset: str = Field(default="1520×900 (Rộng rãi)")
    
    # API Keys: Nếu đọc lên bị lỗi null, tự động đưa về chuỗi rỗng an toàn
    gemini_api_key: str = Field(default="")
    deepseek_api_key: str = Field(default="")
    
    # Các cài đặt nâng cao khác (nếu lỡ quên, tự động gán mặc định)
    video_source_folder: str = Field(default=r"C:\Users\PC\Downloads\1026 - Video Reels")
    video_source_recursive: bool = Field(default=True)
    direct_merge_from_source: bool = Field(default=True)

    class Config:
        # allow extra: Cho phép giữ lại các biến lạ nếu người dùng tự gõ thêm vào file json
        # mà không làm văng lỗi chương trình
        extra = "allow" 

# =====================================================================
# 2. CLASS QUẢN LÝ TÍCH HỢP CHO GIAO DIỆN (TƯƠNG THÍCH 100% CODE CŨ)
# =====================================================================
class AIConfigManager:
    def __init__(self, config_file: str = "ai_studio_config.json"):
        self.config_path = Path(config_file)
        # Khởi tạo data dưới dạng DICTIONARY để các hàm .get() của anh Bắc vẫn chạy trơn tru
        self.data: dict = self._load_and_validate()

    def _load_and_validate(self) -> dict:
        raw_data = {}
        
        # 1. Cố gắng đọc dữ liệu thô từ file
        if self.config_path.exists():
            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                    # Chỉ chấp nhận nếu file thực sự là một cuốn từ điển
                    if isinstance(loaded, dict):
                        raw_data = loaded
            except Exception:
                pass # Kệ mọi lỗi (cú pháp, file rỗng, chuỗi rác), giữ raw_data = {}

        # 2. Đưa vào màng lọc Pydantic để ÉP KIỂU và BÙ ĐẮP MẶC ĐỊNH
        validated_model = AppConfigSchema(**raw_data)

        # 3. Trả về định dạng Dictionary (.model_dump() là hàm của Pydantic V2)
        # Dùng .dict() cho Pydantic V1 hoặc .model_dump() cho V2
        if hasattr(validated_model, "model_dump"):
            return validated_model.model_dump(exclude_unset=False)
        return validated_model.dict(exclude_unset=False)

    def save(self):
        # Trước khi lưu, đưa data ngược vào Pydantic để kiểm tra lần cuối
        validated_model = AppConfigSchema(**self.data)
        
        # Trích xuất chuỗi JSON hoàn chỉnh
        if hasattr(validated_model, "model_dump_json"):
            json_str = validated_model.model_dump_json(indent=4)
        else:
            json_str = validated_model.json(indent=4)
            
        # Lưu file an toàn
        try:
            with open(self.config_path, "w", encoding="utf-8") as f:
                f.write(json_str)
        except Exception as e:
            print(f"⚠️ Lỗi khi lưu cấu hình: {e}")
