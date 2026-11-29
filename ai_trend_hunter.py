# -*- coding: utf-8 -*-
"""
ai_trend_hunter.py — AI Trend Hunter cho 6 Fanpage Việt Nam.

Nguyên tắc:
- Chỉ xác nhận là xu hướng đã kiểm chứng khi có bằng chứng từ dữ liệu 6 Fanpage,
  lịch sự kiện/ngày lễ Việt Nam hoặc nguồn công khai hợp pháp (Google Trends RSS VN).
- Phân biệt rõ `verification_status`:
    * `verified_internal` — tăng trưởng thật từ dữ liệu 6 Fanpage
    * `verified_public` — từ Google Trends RSS Việt Nam
    * `verified_calendar` — theo mùa/ngày lễ Việt Nam
    * `ai_hypothesis` — giả thuyết sáng tạo do AI đề xuất (chưa kiểm chứng thị trường)
- Không giả định tồn tại API lấy toàn bộ Facebook Reels đang viral.
- Không sao chép video của người khác.
"""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests

from facebook_analytics import FacebookAnalyticsEngine
from meta_connection_manager import VN_TZ

BASE_DIR = Path(__file__).resolve().parent
TREND_MEMORY_FILE = BASE_DIR / "trend_memory.json"
PROFILES_FILE = BASE_DIR / "fanpage_profiles.json"

GOOGLE_TRENDS_VN_RSS = "https://trends.google.com/trending/rss?geo=VN"

# Lịch sự kiện / ngày lễ Việt Nam (tháng, ngày) -> chủ đề phù hợp
VN_SEASONAL_CALENDAR = [
    (1, 1, "Năm mới dương lịch — Khởi đầu tích cực", ["dieumayman68", "tienbuoc68", "dieutuyetvoi168"]),
    (2, 14, "Ngày lễ tình nhân — Yêu thương và trân trọng", ["longbieton68", "dieutuyetvoi168"]),
    (3, 8, "Quốc tế Phụ nữ 8/3 — Biết ơn mẹ, vợ và người phụ nữ", ["longbieton68", "dieumayman68"]),
    (4, 30, "Kỳ nghỉ 30/4 - 1/5 — Nghỉ ngơi và cân bằng", ["songthuannhip68", "thiennhien68"]),
    (6, 28, "Ngày Gia đình Việt Nam 28/6 — Bữa cơm sum vầy", ["longbieton68", "dieutuyetvoi168"]),
    (9, 2, "Quốc khánh 2/9 — Bình yên và tự hào", ["thiennhien68", "dieumayman68"]),
    (10, 20, "Ngày Phụ nữ Việt Nam 20/10 — Lời cảm ơn chân thành", ["longbieton68", "dieutuyetvoi168"]),
    (11, 20, "Ngày Nhà giáo Việt Nam 20/11 — Tri ân người thầy", ["longbieton68", "tienbuoc68"]),
    (12, 24, "Giáng sinh an lành — Bình an và sẻ chia", ["dieumayman68", "songthuannhip68"]),
    (12, 31, "Tổng kết cuối năm — Buông bỏ điều cũ, đón năm mới", ["songthuannhip68", "tienbuoc68"]),
]


class AITrendHunter:
    def __init__(
        self,
        analytics: Optional[FacebookAnalyticsEngine] = None,
        trend_file: Path = TREND_MEMORY_FILE,
        profiles_file: Path = PROFILES_FILE,
        session: Optional[requests.Session] = None,
    ):
        self.analytics = analytics or FacebookAnalyticsEngine()
        self.trend_file = Path(trend_file)
        self.profiles_file = Path(profiles_file)
        self.session = session or requests.Session()

    def _load_profiles(self) -> Dict[str, Any]:
        if self.profiles_file.exists():
            return json.loads(self.profiles_file.read_text(encoding="utf-8")).get("fanpages", {})
        return {}

    def fetch_google_trends_vn(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Lấy từ khóa công khai từ Google Trends RSS Việt Nam nếu kết nối được."""
        now_iso = datetime.now(VN_TZ).isoformat(timespec="seconds")
        trends: List[Dict[str, Any]] = []
        try:
            resp = self.session.get(GOOGLE_TRENDS_VN_RSS, timeout=12)
            if resp.status_code != 200:
                return []
            root = ET.fromstring(resp.text)
            for item in root.findall(".//item")[:limit]:
                title = (item.findtext("title") or "").strip()
                traffic = (item.findtext("{https://trends.google.com/trending/rss}approx_traffic") or "").strip()
                if not title:
                    continue
                trends.append(
                    {
                        "topic_name": title,
                        "source": "Google Trends RSS (VN)",
                        "detected_at": now_iso,
                        "confidence": 0.78,
                        "verification_status": "verified_public",
                        "target_fanpages": self._match_fanpages_for_keyword(title),
                        "reason": f"Xu hướng tìm kiếm công khai tại Việt Nam (ước lượng: {traffic or 'đang tăng'}).",
                        "original_idea": f"Góc nhìn tích cực, bài học sống hoặc lời chúc bình an liên quan tới '{title}' (nội dung nguyên bản, không giật tít).",
                        "priority_score": 75,
                    }
                )
        except Exception:
            return []
        return trends

    def _match_fanpages_for_keyword(self, keyword: str) -> List[str]:
        kw = keyword.lower()
        matches = []
        if any(w in kw for w in ("gia đình", "mẹ", "cha", "tết", "tri ân", "thầy", "cô")):
            matches.append("longbieton68")
        if any(w in kw for w in ("thiên nhiên", "mưa", "rừng", "biển", "du lịch", "núi")):
            matches.append("thiennhien68")
        if any(w in kw for w in ("học", "làm việc", "kỷ luật", "kinh doanh", "thành công")):
            matches.append("tienbuoc68")
        if any(w in kw for w in ("ngủ", "chữa lành", "bình an", "stress", "nghỉ ngơi")):
            matches.append("songthuannhip68")
        if not matches:
            matches = ["dieumayman68", "dieutuyetvoi168"]
        return matches

    def detect_internal_trends(self) -> List[Dict[str, Any]]:
        """Tìm chủ đề đang có tương tác thật nổi bật trên 6 Fanpage từ reel_performance.db."""
        now_iso = datetime.now(VN_TZ).isoformat(timespec="seconds")
        rows = self.analytics.analyze_by_dimension("topic")
        results: List[Dict[str, Any]] = []
        for r in rows[:6]:
            if (r.get("reel_count") or 0) < 2:
                continue
            avg_eng = r.get("avg_engagement_rate")
            if avg_eng is None:
                continue
            results.append(
                {
                    "topic_name": r["key_value"],
                    "source": "Dữ liệu 6 Fanpage (SQLite Analytics)",
                    "detected_at": now_iso,
                    "confidence": min(0.95, 0.65 + 0.05 * r["reel_count"]),
                    "verification_status": "verified_internal",
                    "target_fanpages": list(self._load_profiles().keys()),
                    "reason": f"Đạt tỷ lệ tương tác chuẩn hóa TB {avg_eng:.4f} qua {r['reel_count']} Reel.",
                    "original_idea": f"Khai thác góc tiếp cận mới cho chủ đề '{r['key_value']}' với câu hỏi mở tương tác cuối video.",
                    "priority_score": int(min(98, 70 + avg_eng * 1000)),
                }
            )
        return results

    def detect_calendar_trends(self, now_dt: Optional[datetime] = None) -> List[Dict[str, Any]]:
        """Nhận diện sự kiện/ngày lễ Việt Nam trong vòng 5 ngày tới."""
        ref = now_dt or datetime.now(VN_TZ)
        now_iso = ref.isoformat(timespec="seconds")
        results: List[Dict[str, Any]] = []
        for month, day, label, pages in VN_SEASONAL_CALENDAR:
            try:
                ev = ref.replace(month=month, day=day, hour=0, minute=0, second=0, microsecond=0)
            except ValueError:
                continue
            diff_days = (ev - ref.replace(hour=0, minute=0, second=0, microsecond=0)).days
            if 0 <= diff_days <= 5:
                results.append(
                    {
                        "topic_name": label,
                        "source": "Lịch sự kiện Việt Nam",
                        "detected_at": now_iso,
                        "confidence": 0.92,
                        "verification_status": "verified_calendar",
                        "target_fanpages": pages,
                        "reason": f"Sự kiện diễn ra trong {diff_days} ngày tới ({day:02d}/{month:02d}).",
                        "original_idea": f"Chuỗi Reel nguyên bản theo chủ đề '{label}' phù hợp giọng văn từng Fanpage.",
                        "priority_score": 88 - diff_days * 3,
                    }
                )
        # Bổ sung nhịp tuần (đầu tuần / cuối tuần)
        if ref.weekday() == 0:
            results.append(
                {
                    "topic_name": "Năng lượng đầu tuần mới",
                    "source": "Nhịp sinh hoạt độc giả Việt Nam",
                    "detected_at": now_iso,
                    "confidence": 0.85,
                    "verification_status": "verified_calendar",
                    "target_fanpages": ["tienbuoc68", "dieumayman68"],
                    "reason": "Thứ Hai đầu tuần phù hợp nội dung khởi động tinh thần và kỷ luật.",
                    "original_idea": "3 thói quen nhỏ sáng thứ Hai giúp cả tuần nhẹ nhàng và hiệu quả hơn.",
                    "priority_score": 80,
                }
            )
        elif ref.weekday() in (5, 6):
            results.append(
                {
                    "topic_name": "Cuối tuần chậm lại bên gia đình và thiên nhiên",
                    "source": "Nhịp sinh hoạt độc giả Việt Nam",
                    "detected_at": now_iso,
                    "confidence": 0.85,
                    "verification_status": "verified_calendar",
                    "target_fanpages": ["songthuannhip68", "longbieton68", "thiennhien68"],
                    "reason": "Cuối tuần độc giả ưu tiên nội dung thư giãn, gia đình và nghỉ ngơi.",
                    "original_idea": "Khoảnh khắc bình yên cuối tuần: gác lại âu lo, về ăn bữa cơm nhà.",
                    "priority_score": 80,
                }
            )
        return results

    def build_ai_hypotheses(self) -> List[Dict[str, Any]]:
        """Đề xuất giả thuyết nội dung nguyên bản cho từng Fanpage (ghi rõ là ai_hypothesis)."""
        now_iso = datetime.now(VN_TZ).isoformat(timespec="seconds")
        profiles = self._load_profiles()
        hypotheses: List[Dict[str, Any]] = []
        for pid, prof in profiles.items():
            pillars = prof.get("content_pillars") or [prof.get("display_name", pid)]
            hypotheses.append(
                {
                    "topic_name": f"Thử nghiệm góc nhìn mới: {pillars[0]}",
                    "source": "AI Hypothesis Engine (chưa kiểm chứng)",
                    "detected_at": now_iso,
                    "confidence": 0.55,
                    "verification_status": "ai_hypothesis",
                    "target_fanpages": [pid],
                    "reason": "Giả thuyết AI nhằm kiểm tra phản hồi của độc giả trên khung giờ 11:30 hoặc 19:30.",
                    "original_idea": f"Kết hợp câu hỏi mở ngắn gọn đầu video cho nhóm chủ đề {pillars[0]}.",
                    "priority_score": 60,
                }
            )
        return hypotheses

    def run_daily_research(self, include_public_trends: bool = True) -> Dict[str, Any]:
        """Chạy nghiên cứu xu hướng hằng ngày và lưu vào trend_memory.json."""
        internal = self.detect_internal_trends()
        calendar = self.detect_calendar_trends()
        public = self.fetch_google_trends_vn(limit=8) if include_public_trends else []
        hypotheses = self.build_ai_hypotheses()

        all_trends = sorted(
            internal + calendar + public + hypotheses,
            key=lambda x: x.get("priority_score", 0),
            reverse=True,
        )
        payload = {
            "updated_at": datetime.now(VN_TZ).isoformat(timespec="seconds"),
            "counts": {
                "verified_internal": len(internal),
                "verified_calendar": len(calendar),
                "verified_public": len(public),
                "ai_hypothesis": len(hypotheses),
            },
            "trends": all_trends,
        }
        self.trend_file.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return payload

    def load_trends(self) -> Dict[str, Any]:
        if self.trend_file.exists():
            try:
                return json.loads(self.trend_file.read_text(encoding="utf-8"))
            except Exception:
                pass
        return {"updated_at": None, "counts": {}, "trends": []}
