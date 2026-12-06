"""So baseline từ khóa, LLM, và quyết định gộp của hệ thống trên bộ câu thoại giả lập.

    python -m src.scam.evaluate --split dev
    python -m src.scam.evaluate --split test

Mỗi lần chạy ghi 3 dòng (keywords, llm, combined) vào results/scam.jsonl.
"""
import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

from src.scam.classify import classify_keywords, classify_llm, decide

DATA_PATH = Path("data/scam/utterances.jsonl")
RESULTS_PATH = Path("results/scam.jsonl")


def metrics(truth: list[bool], predicted: list[bool]) -> dict:
    tp = sum(t and p for t, p in zip(truth, predicted))
    fp = sum(not t and p for t, p in zip(truth, predicted))
    fn = sum(t and not p for t, p in zip(truth, predicted))
    tn = len(truth) - tp - fp - fn
    precision, recall = tp / (tp + fp) if tp + fp else 0.0, tp / (tp + fn) if tp + fn else 0.0
    return {"precision": precision, "recall": recall, "f1": 2 * precision * recall / (precision + recall) if precision + recall else 0.0,
            "false_alarm_rate": fp / (fp + tn) if fp + tn else 0.0, "tp": tp, "fp": fp, "fn": fn, "tn": tn}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=["dev", "test"], required=True)
    args = parser.parse_args()
    load_dotenv()
    client = OpenAI()
    rows = [row for row in map(json.loads, DATA_PATH.read_text(encoding="utf-8").splitlines()) if row["split"] == args.split]
    texts = [row["text"] for row in rows]

    by_keywords = [classify_keywords(text) for text in texts]
    started = time.perf_counter()
    with ThreadPoolExecutor(8) as pool:
        by_llm = list(pool.map(lambda text: classify_llm(client, text), texts))
    llm_seconds = time.perf_counter() - started
    methods = {"keywords": by_keywords, "llm": by_llm, "combined": [decide(k, l) for k, l in zip(by_keywords, by_llm)]}

    RESULTS_PATH.parent.mkdir(exist_ok=True)
    with RESULTS_PATH.open("a", encoding="utf-8") as file:
        for method, predictions in methods.items():
            row = {"method": method, "split": args.split, "utterances": len(rows),
                   **{label: metrics([r[label] for r in rows], [p[label] for p in predictions]) for label in ("scam", "money_request")}}
            file.write(json.dumps(row) + "\n")
            print(method, {label: {k: round(v, 3) for k, v in row[label].items()} for label in ("scam", "money_request")})
    print(f"LLM: {llm_seconds:.1f} giây cho {len(rows)} câu (8 luồng)")
    for label in ("scam", "money_request"):  # ca sai của quyết định gộp, để đọc khi chỉnh trên dev
        for r, p in zip(rows, methods["combined"]):
            if r[label] != p[label]:
                print(f"SAI {label} (đúng: {r[label]}) [{r['group']}] {r['text']}")


if __name__ == "__main__":
    main()
