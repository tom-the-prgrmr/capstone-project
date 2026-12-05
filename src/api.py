"""API của hệ thống: uvicorn src.api:app

/api/frame    nhận một khung hình, trả về điểm giả của từng khuôn mặt. Không lưu ảnh.
/api/results  kết quả các lần train và chấm điểm (trang Đánh giá)
/api/stats    số liệu vận hành tính từ log (trang Giám sát)
Mọi đường dẫn khác trả về web React đã build ở web/dist.
"""
import json
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

import cv2
import numpy as np
from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from src.detector import Detector

LOG_PATH = Path("logs/requests.jsonl")
RESULTS_DIR = Path("results")
WEB_DIR = Path("web/dist")
STATS_LAST_ROWS = 5000  # trang Giám sát chỉ tính trên các request gần nhất
MAX_UPLOAD_BYTES = 5 * 1024 * 1024
state: dict = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    state["detector"] = Detector()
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
    rows = [row for row in read_jsonl(LOG_PATH) if row.get("endpoint") == "frame"][-STATS_LAST_ROWS:]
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
