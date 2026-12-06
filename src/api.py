"""API của hệ thống: uvicorn src.api:app

/api/frame    nhận một khung hình, trả về điểm giả của từng khuôn mặt. Không lưu ảnh.
/api/audio    nhận một đoạn tiếng, chuyển thành văn bản (OpenAI), trả về có yêu cầu chuyển tiền / dấu hiệu lừa đảo không. Không lưu tiếng và văn bản.
/api/feedback người dùng báo một cảnh báo là sai; chỉ ghi điểm lúc đó vào log
/api/results  kết quả các lần train và chấm điểm (trang Đánh giá)
/api/stats    số liệu vận hành tính từ log (trang Giám sát)
Mọi đường dẫn khác trả về web React đã build ở web/dist.
"""
import json
import os
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

import cv2
import numpy as np
from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.responses import FileResponse
from dotenv import load_dotenv
from fastapi.staticfiles import StaticFiles
from openai import OpenAI, OpenAIError
from pydantic import BaseModel

from src.detector import Detector
from src.scam.classify import classify_keywords, classify_llm, decide

LOG_PATH = Path("logs/requests.jsonl")
RESULTS_DIR = Path("results")
WEB_DIR = Path("web/dist")
STATS_LAST_ROWS = 5000  # trang Giám sát chỉ tính trên các request gần nhất
MAX_UPLOAD_BYTES = 5 * 1024 * 1024
MAX_AUDIO_BYTES = 2 * 1024 * 1024  # 10 giây tiếng webm/opus chỉ khoảng 100 KB
state: dict = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    state["detector"] = Detector()
    load_dotenv()
    state["openai"] = OpenAI() if os.getenv("OPENAI_API_KEY") else None
    LOG_PATH.parent.mkdir(exist_ok=True)
    yield


app = FastAPI(lifespan=lifespan)


def log_request(row: dict) -> None:
    # chỉ ghi số liệu, không ghi hình
    with LOG_PATH.open("a", encoding="utf-8") as file:
        file.write(json.dumps({"time": datetime.now(timezone.utc).isoformat(), **row}) + "\n")


@app.post("/api/frame")
def check_frame(file: UploadFile) -> dict:
    started = time.perf_counter()
    data = file.file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "Ảnh lớn hơn 5 MB")
    image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise HTTPException(400, "Không đọc được ảnh")
    detector: Detector = state["detector"]
    faces = detector.score_faces(image)
    max_score = max((face["score"] for face in faces), default=None)
    latency_ms = round((time.perf_counter() - started) * 1000)
    log_request({"endpoint": "frame", "faces": len(faces), "max_score": max_score, "latency_ms": latency_ms})
    return {"faces": faces, "max_score": max_score, "threshold": detector.threshold, "latency_ms": latency_ms}


def transcribe(client: OpenAI, data: bytes, filename: str) -> str:
    model = os.getenv("OPENAI_TRANSCRIBE_MODEL") or "gpt-4o-mini-transcribe"  # để trống trong .env cũng dùng mặc định
    return client.audio.transcriptions.create(model=model, file=(filename, data), language="vi").text


@app.post("/api/audio")
def check_audio(file: UploadFile) -> dict:
    started = time.perf_counter()
    client = state["openai"]
    if client is None:
        raise HTTPException(503, "Chưa cấu hình OPENAI_API_KEY nên không kiểm tra được lời nói")
    data = file.file.read(MAX_AUDIO_BYTES + 1)
    if len(data) > MAX_AUDIO_BYTES:
        raise HTTPException(413, "Đoạn tiếng lớn hơn 2 MB")
    try:
        text = transcribe(client, data, file.filename or "chunk.webm").strip()
    except OpenAIError as error:
        raise HTTPException(502, "Không chuyển được tiếng thành văn bản") from error
    try:
        llm = classify_llm(client, text) if text else None
    except (OpenAIError, ValueError, KeyError, TypeError):
        llm = None  # LLM lỗi hoặc trả lời sai dạng: vẫn còn từ khóa
    decision = decide(classify_keywords(text), llm)
    latency_ms = round((time.perf_counter() - started) * 1000)
    # chỉ ghi quyết định, không ghi tiếng và không ghi văn bản
    log_request({"endpoint": "audio", **decision, "llm_ok": llm is not None, "latency_ms": latency_ms})
    return {"text": text, **decision, "llm_ok": llm is not None, "latency_ms": latency_ms}


class FalseAlarm(BaseModel):
    score: float | None = None  # điểm của khung hình lúc người dùng bấm


@app.post("/api/feedback")
def report_false_alarm(report: FalseAlarm) -> dict:
    log_request({"endpoint": "feedback", "kind": "false_alarm", "max_score": report.score})
    return {"status": "ok"}


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok"}


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


@app.get("/api/results")
def results() -> dict:
    return {"training": read_jsonl(RESULTS_DIR / "detector.jsonl"),
            "evaluation": read_jsonl(RESULTS_DIR / "detector_eval.jsonl")}


@app.get("/api/stats")
def stats() -> dict:
    log = read_jsonl(LOG_PATH)
    rows = [row for row in log if row.get("endpoint") == "frame"][-STATS_LAST_ROWS:]
    threshold = state["detector"].threshold
    scores = [row["max_score"] for row in rows if row["max_score"] is not None]
    latencies = sorted(row["latency_ms"] for row in rows)
    histogram = [0] * 10
    for score in scores:
        histogram[min(int(score * 10), 9)] += 1
    return {
        "requests": len(rows),
        "no_face": len(rows) - len(scores),
        "above_threshold": sum(score >= threshold for score in scores),
        "threshold": threshold,
        "false_alarm_reports": sum(row.get("endpoint") == "feedback" for row in log),
        "latency_ms": {"p50": latencies[len(latencies) // 2], "p95": latencies[int(len(latencies) * 0.95)]} if rows else None,
        "histogram": histogram,
        "last_time": rows[-1]["time"] if rows else None,
    }


if (WEB_DIR / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=WEB_DIR / "assets"), name="assets")


@app.get("/{path:path}")
def web(path: str) -> FileResponse:
    """Web là ứng dụng một trang: mọi route (/, /evaluation, /monitoring) đều trả về index.html."""
    if path.startswith("api/"):
        raise HTTPException(404, "Không có API này")
    if not (WEB_DIR / "index.html").is_file():
        raise HTTPException(503, "Chưa build web: chạy `npm run build` trong thư mục web")
    if path == "favicon.svg":
        return FileResponse(WEB_DIR / "favicon.svg")
    # không cho trình duyệt giữ bản index.html cũ sau khi web được build lại
    return FileResponse(WEB_DIR / "index.html", headers={"Cache-Control": "no-cache"})
