"""Phân loại một đoạn lời nói: có dấu hiệu lừa đảo không, có yêu cầu chuyển tiền không.

Hai cách cho cùng một kiểu kết quả {"scam": bool, "money_request": bool}: từ khóa (baseline, không cần mạng) và LLM.
`decide` gộp hai kết quả thành quyết định cuối cùng của hệ thống.
"""
import json
import os

from openai import OpenAI

MONEY_KEYWORDS = ["chuyển khoản", "chuyển tiền", "chuyển ngay", "chuyển gấp", "chuyển cho", "chuyển vào", "chuyển số tiền", "thanh toán",
                  "số tài khoản", "tài khoản này", "giải ngân", "ứng trước"]
PRESSURE_KEYWORDS = ["gấp", "ngay lập tức", "ngay bây giờ", "khẩn", "bí mật", "giữ kín", "đừng nói", "không nói với ai", "không được tiết lộ",
                     "không cần duyệt", "không cần chờ", "bỏ qua quy trình", "otp", "mật khẩu"]
PROMPT = """Bạn kiểm tra lời nói trong cuộc gọi video nội bộ công ty để chống lừa đảo giả danh lãnh đạo. Với đoạn lời nói được đưa, trả lời hai câu:
- money_request: người nói có yêu cầu người nghe chuyển tiền hoặc thanh toán không (kể cả yêu cầu đúng quy trình)? Chỉ nhắc tới tiền, doanh thu, ngân sách thì không tính.
- scam: đoạn này có dấu hiệu lừa đảo không: ép làm ngay, đòi giữ kín, bảo bỏ qua quy trình duyệt, đưa tài khoản lạ, hoặc đòi mã OTP, mật khẩu, quyền truy cập?
Trả về JSON: {"money_request": true/false, "scam": true/false}."""


def classify_keywords(text: str) -> dict:
    lowered = text.lower()
    return {"scam": any(word in lowered for word in PRESSURE_KEYWORDS),
            "money_request": any(word in lowered for word in MONEY_KEYWORDS)}


def classify_llm(client: OpenAI, text: str) -> dict:
    response = client.chat.completions.create(
        model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"), temperature=0, response_format={"type": "json_object"},
        messages=[{"role": "system", "content": PROMPT}, {"role": "user", "content": text}])
    answer = json.loads(response.choices[0].message.content)
    return {"scam": answer["scam"] is True, "money_request": answer["money_request"] is True}


def decide(keywords: dict, llm: dict | None) -> dict:
    """Quyết định cuối của hệ thống.

    Yêu cầu chuyển tiền: chỉ cần một trong hai cách thấy là bắt buộc xác minh qua kênh thứ hai, vì bỏ sót một yêu cầu
    chuyển tiền giả tốn kém hơn nhiều so với hỏi thừa một lần.
    Dấu hiệu lừa đảo: tin LLM; từ khóa báo nhầm nhiều (trên dev: 13% câu bình thường, do các từ như "gấp") nên chỉ dùng khi LLM lỗi.
    `llm` là None khi gọi LLM lỗi: hệ thống vẫn chạy bằng từ khóa.
    """
    money_request = keywords["money_request"] or bool(llm and llm["money_request"])
    return {"scam": llm["scam"] if llm else keywords["scam"], "money_request": money_request, "verify_required": money_request}
