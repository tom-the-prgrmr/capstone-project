"""Lượng tử hóa mô hình ONNX đang phục vụ xuống số nguyên 8 bit, rồi đo AUC và độ trễ trên CPU trước/sau.

    python -m src.model.quantize

Lượng tử hóa tĩnh (cần ảnh hiệu chỉnh, lấy từ tập Train). Bản 8 bit ghi vào models/detector_int8.onnx, KHÔNG thay bản đang phục vụ.
Số đo ghi vào results/quantization.json: AUC và tỷ lệ bắt ảnh giả trên một mẫu validation cố định, độ trễ một ảnh mỗi lần gọi.
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
import onnxruntime as ort
from onnxruntime.quantization import CalibrationDataReader, QuantFormat, QuantType, quantize_static
from onnxruntime.quantization.shape_inference import quant_pre_process
from sklearn.metrics import roc_auc_score

from src.detector import ONNX_PATH
from src.model.train import VAL_TRANSFORM, load_split, subset, tpr_at_fpr

INT8_PATH = ONNX_PATH.with_name("detector_int8.onnx")
OUTPUT_PATH = Path("results/quantization.json")
CALIBRATION_IMAGES = 200
EVAL_IMAGES = 5000
LATENCY_RUNS = 200
SEED = 42


class TrainImages(CalibrationDataReader):
    def __init__(self) -> None:
        data = subset(load_split("Train", VAL_TRANSFORM), CALIBRATION_IMAGES, SEED)
        self.batches = iter({"image": data[i][0].numpy()[None]} for i in range(len(data)))

    def get_next(self):
        return next(self.batches, None)


def measure(path: Path, images: np.ndarray, is_fake: np.ndarray) -> dict:
    session = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
    logits = np.concatenate([session.run(None, {"image": images[i:i + 64]})[0][:, 0] for i in range(0, len(images), 64)])
    scores = 1 / (1 + np.exp(-logits))
    one = images[:1]
    for _ in range(20):  # làm nóng
        session.run(None, {"image": one})
    times = []
    for _ in range(LATENCY_RUNS):
        started = time.perf_counter()
        session.run(None, {"image": one})
        times.append((time.perf_counter() - started) * 1000)
    return {"file_mb": round(path.stat().st_size / 1e6, 1), "auc": float(roc_auc_score(is_fake, scores)),
            "tpr_at_fpr_1pct": tpr_at_fpr(is_fake, scores), "latency_ms_p50": round(float(np.median(times)), 1),
            "latency_ms_p95": round(float(np.quantile(times, 0.95)), 1)}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    prepared = INT8_PATH.with_name("detector_prepared.onnx")
    quant_pre_process(str(ONNX_PATH), str(prepared))  # gộp BatchNorm vào Conv và suy ra kích thước, theo hướng dẫn của ONNX Runtime
    quantize_static(str(prepared), str(INT8_PATH), TrainImages(), quant_format=QuantFormat.QDQ, per_channel=True,
                    activation_type=QuantType.QUInt8, weight_type=QuantType.QInt8)
    prepared.unlink()

    data = subset(load_split("Validation", VAL_TRANSFORM), EVAL_IMAGES, SEED)
    images = np.stack([data[i][0].numpy() for i in range(len(data))])
    is_fake = np.array([1 - data[i][1] for i in range(len(data))])  # ImageFolder: Fake=0, Real=1
    report = {"split": "Validation", "images": len(images), "calibration_images": CALIBRATION_IMAGES,
              "float32": measure(ONNX_PATH, images, is_fake), "int8": measure(INT8_PATH, images, is_fake)}
    OUTPUT_PATH.write_text(json.dumps(report, indent=1), encoding="utf-8")
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
