"""Tìm pattern trong các ca mô hình chấm sai trên validation (đã loại ảnh trùng).

    python -m src.eval.error_analysis --name finetune

Mỗi ảnh được đo: độ sáng, độ nét, cỡ mặt, độ nghiêng mặt. Mỗi thuộc tính chia 4 nhóm đều nhau, rồi so tỷ lệ
báo nhầm (ảnh thật bị báo giả) và bỏ sót (ảnh giả không bị báo) giữa các nhóm, tại ngưỡng cảnh báo của mô hình.
Kết quả ghi vào results/error_analysis.json. Ảnh hưởng của nén xem ở results/detector_eval.jsonl (--degrade).
"""
import argparse
import sys
import json
from pathlib import Path

import cv2
import numpy as np
import torch
from torch.utils.data import DataLoader

from src.detector import make_face_detector
from src.model.evaluate import saved_threshold
from src.model.train import DATA_DIR, MODEL_DIR, VAL_TRANSFORM, build_model, load_split, predict

OUTPUT_PATH = Path("results/error_analysis.json")
ATTRIBUTES = {"brightness": "độ sáng trung bình (0-255)", "sharpness": "độ nét (phương sai Laplacian)",
              "face_height": "chiều cao mặt / cạnh ảnh", "yaw": "độ nghiêng: mũi lệch khỏi giữa hai mắt / khoảng cách hai mắt"}


def image_attributes(face_detector, image: np.ndarray) -> dict:
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    row = {"brightness": float(gray.mean()), "sharpness": float(cv2.Laplacian(gray, cv2.CV_64F).var()),
           "face_height": None, "yaw": None}
    face_detector.setInputSize((image.shape[1], image.shape[0]))
    _, faces = face_detector.detect(image)
    if faces is not None:
        face = max(faces, key=lambda f: f[3])  # x, y, w, h, mắt phải, mắt trái, mũi, hai khóe miệng
        eye_distance = abs(face[6] - face[4])
        row["face_height"] = float(face[3] / image.shape[0])
        row["yaw"] = float(abs(face[8] - (face[4] + face[6]) / 2) / eye_distance) if eye_distance > 1 else None
    return row


def error_rates_by_quartile(values: np.ndarray, is_fake: np.ndarray, flagged: np.ndarray) -> list[dict]:
    """Chia ảnh thành 4 nhóm đều nhau theo `values`; mỗi nhóm trả về khoảng giá trị, tỷ lệ báo nhầm và bỏ sót."""
    edges = np.quantile(values, [0, 0.25, 0.5, 0.75, 1])
    group = np.clip(np.searchsorted(edges, values, side="right") - 1, 0, 3)
    rows = []
    for g in range(4):
        real, fake = (group == g) & (is_fake == 0), (group == g) & (is_fake == 1)
        rows.append({"from": float(edges[g]), "to": float(edges[g + 1]), "real": int(real.sum()), "fake": int(fake.sum()),
                     "false_alarm_rate": float(flagged[real].mean()) if real.any() else None,
                     "miss_rate": float((~flagged[fake]).mean()) if fake.any() else None})
    return rows


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # Windows: in tiếng Việt qua ống dẫn hỏng nếu để cp1252
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", required=True)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()

    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = build_model().to(device)
    model.load_state_dict(torch.load(MODEL_DIR / f"detector_{args.name}_best.pt", map_location=device))
    data = load_split("Validation", VAL_TRANSFORM)
    scores, is_fake = predict(model, DataLoader(data, 64, num_workers=args.workers), device, use_amp=False)
    threshold = saved_threshold(args.name)
    assert threshold is not None, "chưa có ngưỡng: chạy src.model.evaluate trên Validation trước"
    flagged = scores > threshold

    face_detector = make_face_detector()
    paths = [path for path, _ in data.samples]
    rows = [image_attributes(face_detector, cv2.imread(path)) for path in paths]

    def rates(mask: np.ndarray) -> dict:
        real, fake = mask & (is_fake == 0), mask & (is_fake == 1)
        return {"real": int(real.sum()), "fake": int(fake.sum()), "false_alarm_rate": float(flagged[real].mean()),
                "miss_rate": float((~flagged[fake]).mean())}

    no_face = np.array([row["face_height"] is None for row in rows])
    report = {"name": args.name, "split": "Validation", "threshold": threshold, "all": rates(np.ones(len(rows), bool)),
              "face_not_found": rates(no_face), "by_attribute": {}}
    for key, meaning in ATTRIBUTES.items():
        known = np.array([row[key] is not None for row in rows])
        values = np.array([row[key] for row in rows if row[key] is not None])
        report["by_attribute"][key] = {"meaning": meaning, "quartiles": error_rates_by_quartile(values, is_fake[known], flagged[known])}

    def worst(indices: np.ndarray) -> list[dict]:
        return [{"path": Path(paths[i]).relative_to(DATA_DIR).as_posix(), "score": float(scores[i]), **rows[i]} for i in indices[:20]]

    order = np.argsort(scores)
    report["worst_false_alarms"] = worst(order[::-1][is_fake[order[::-1]] == 0])  # ảnh thật điểm cao nhất
    report["worst_misses"] = worst(order[is_fake[order] == 1])  # ảnh giả điểm thấp nhất
    OUTPUT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    for key, block in report["by_attribute"].items():
        print(key, [(round(q["false_alarm_rate"], 4), round(q["miss_rate"], 4)) for q in block["quartiles"]])
    print(f"đã ghi {OUTPUT_PATH}; không thấy mặt: {report['face_not_found']}")


if __name__ == "__main__":
    main()
