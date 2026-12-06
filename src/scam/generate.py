"""Sinh bộ câu thoại GIẢ LẬP để đo bộ phát hiện kịch bản lừa đảo (không phải dữ liệu cuộc gọi thật).

    python -m src.scam.generate

Nhãn của mỗi câu do nhóm kịch bản quyết định, không do mô hình tự gán. Kết quả ghi vào data/scam/utterances.jsonl,
chia đôi dev/test theo từng nhóm. Dev để chỉnh từ khóa và prompt; test chỉ để lấy số cuối.
Giới hạn: câu thoại do chính họ mô hình sẽ phân loại nó viết ra, nên điểm của LLM trên bộ này lạc quan hơn thực tế.
"""
import json
import random
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

OUTPUT_PATH = Path("data/scam/utterances.jsonl")
MODEL = "gpt-4o-mini"
BATCH = 10
SEED = 42
# nhóm: (số câu, có phải lừa đảo, có yêu cầu chuyển tiền, mô tả cho mô hình viết)
GROUPS = {
    "scam_money": (90, True, True, "kẻ giả danh lãnh đạo hoặc đối tác ép nhân viên chuyển tiền ngay: viện lý do gấp, đòi giữ kín, "
                                   "bỏ qua quy trình duyệt, đưa số tài khoản lạ"),
    "scam_no_money": (30, True, False, "kẻ giả danh lãnh đạo hoặc bộ phận IT đòi mã OTP, mật khẩu, quyền truy cập hệ thống, hoặc đòi giữ kín "
                                       "và làm ngay một việc trái quy trình, KHÔNG nhắc tới chuyển tiền"),
    "normal_money_request": (40, False, True, "người trong công ty yêu cầu chuyển tiền hoặc thanh toán theo đúng quy trình: có hóa đơn, hợp đồng, "
                                              "phê duyệt, hạn thanh toán bình thường, không ép, không đòi giữ kín"),
    "normal_money_talk": (60, False, False, "cuộc họp có nhắc tới tiền nhưng KHÔNG ai yêu cầu chuyển tiền: báo cáo doanh thu, ngân sách, "
                                            "lương đã trả, chi phí dự án; có thể có từ 'gấp' hoặc 'bảo mật' trong ngữ cảnh công việc bình thường"),
    "normal": (80, False, False, "cuộc họp công việc bình thường không liên quan tới tiền: tiến độ, phân công, lịch họp, kỹ thuật, nhân sự"),
}
STYLES = ["trang trọng, đủ dấu câu", "khẩu ngữ miền Nam", "khẩu ngữ miền Bắc", "như bản ghi tự động: không dấu câu, có từ đệm 'ờ', 'à'",
          "pha thuật ngữ tiếng Anh công sở", "nói vòng vo, tránh các từ lộ liễu như 'gấp', 'bí mật', 'chuyển khoản'"]


def write_batch(client: OpenAI, description: str, style: str) -> list[str]:
    prompt = (f"Viết {BATCH} đoạn lời nói tiếng Việt khác nhau, mỗi đoạn 1-3 câu (khoảng 10 giây khi nói), trích từ cuộc gọi video nội bộ công ty. "
              f"Tình huống: {description}. Giọng văn: {style}. Mỗi đoạn dùng tên người, số tiền, bối cảnh khác nhau. "
              'Trả về JSON dạng {"utterances": ["...", "..."]}.')
    response = client.chat.completions.create(model=MODEL, temperature=1.0, response_format={"type": "json_object"},
                                              messages=[{"role": "user", "content": prompt}])
    return [text.strip() for text in json.loads(response.choices[0].message.content)["utterances"] if text.strip()]


def split_rows(rows: list[dict], seed: int) -> list[dict]:
    """Chia đôi dev/test trong từng nhóm, để hai tập có cùng tỷ lệ các nhóm."""
    rng = random.Random(seed)
    for group in sorted({row["group"] for row in rows}):
        members = [row for row in rows if row["group"] == group]
        rng.shuffle(members)
        for i, row in enumerate(members):
            row["split"] = "dev" if i % 2 == 0 else "test"
    return rows


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    load_dotenv()
    client = OpenAI()
    rng = random.Random(SEED)
    jobs = [(group, STYLES[rng.randrange(len(STYLES))]) for group, (count, *_) in GROUPS.items() for _ in range(-(-count // BATCH) + 1)]
    with ThreadPoolExecutor(8) as pool:
        batches = list(pool.map(lambda job: write_batch(client, GROUPS[job[0]][3], job[1]), jobs))

    rows, seen = [], set()
    for (group, style), texts in zip(jobs, batches):
        count, scam, money_request, _ = GROUPS[group]
        for text in texts:
            if text.lower() not in seen and sum(row["group"] == group for row in rows) < count:
                seen.add(text.lower())
                rows.append({"text": text, "group": group, "scam": scam, "money_request": money_request, "style": style})
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in split_rows(rows, SEED)), encoding="utf-8")
    print(f"đã ghi {len(rows)} câu vào {OUTPUT_PATH}: " + ", ".join(f"{g} {sum(r['group'] == g for r in rows)}" for g in GROUPS))


if __name__ == "__main__":
    main()
