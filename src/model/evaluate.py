"""Chấm một mô hình đã train trên toàn bộ tập validation hoặc test (đã loại ảnh trùng).

    python -m src.model.evaluate --name finetune_aug --split Validation --recrop --save-threshold
    python -m src.model.evaluate --name finetune --split Test
    python -m src.model.evaluate --name finetune --split Validation --degrade 96,30   # thu nhỏ còn 96 px, nén JPEG mức 30
    python -m src.model.evaluate --name finetune --split Validation --recrop          # tìm mặt rồi cắt lại như khi chạy thật

Ngưỡng của mô hình đang phục vụ được chọn bằng --save-threshold trên validation đã cắt lại (giống khi chạy thật) và lưu vào
models/detector.json. Mô hình khác dùng ngưỡng chọn trên validation bản gốc. Ngưỡng không bao giờ chọn trên test hay ảnh nén.
"""
import argparse
import json
from functools import partial
from pathlib import Path

import cv2
import numpy as np
import torch
from sklearn.metrics import roc_auc_score
from PIL import Image
from torch.utils.data import DataLoader
from torchvision import transforms

from src.detector import crop_face, find_faces, make_face_detector
from src.model.train import MODEL_DIR, VAL_TRANSFORM, build_model, degrade, load_split, predict, tpr_at_fpr

RESULTS_PATH = Path("results/detector_eval.jsonl")
CONFIG_PATH = MODEL_DIR / "detector.json"
TARGET_FPR = 0.01


_face_detector = None  # mỗi tiến trình đọc ảnh tự tạo một bộ tìm mặt


def recrop(image: Image.Image) -> Image.Image:
    """Cắt lại quanh mặt lớn nhất đúng như src/detector.py làm khi chạy thật; không thấy mặt thì giữ nguyên ảnh."""
    global _face_detector
    _face_detector = _face_detector or make_face_detector()
    bgr = cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2BGR)
    boxes = find_faces(_face_detector, bgr)
    if not boxes:
        return image
    return Image.fromarray(cv2.cvtColor(crop_face(bgr, max(boxes, key=lambda box: box[3])), cv2.COLOR_BGR2RGB))


def saved_threshold(name: str) -> float | None:
    """Ngưỡng của mô hình `name`: lấy trong models/detector.json nếu đó là mô hình đang phục vụ, không thì từ lần chấm validation bản gốc gần nhất."""
    if CONFIG_PATH.exists() and json.loads(CONFIG_PATH.read_text(encoding="utf-8"))["name"] == name:
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))["threshold"]
    if not RESULTS_PATH.exists():
        return None
    rows = [json.loads(line) for line in RESULTS_PATH.read_text(encoding="utf-8").splitlines() if line.strip()]
    found = [row["threshold"] for row in rows if row["name"] == name and row["split"] == "Validation"
             and not row.get("degrade") and not row.get("recrop")]
    return found[-1] if found else None


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", required=True, help="tên lần train, ví dụ frozen hoặc finetune")
    parser.add_argument("--split", choices=["Validation", "Test"], required=True)
    parser.add_argument("--save-threshold", action="store_true", help="chọn ngưỡng báo nhầm 1% trên lần chấm này và lưu vào models/detector.json")
    parser.add_argument("--degrade", help="CẠNH,CHẤT_LƯỢNG: thu nhỏ rồi nén JPEG trước khi chấm, ví dụ 96,30")
    parser.add_argument("--recrop", action="store_true", help="tìm mặt rồi cắt lại như khi chạy thật")
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    assert not args.save_threshold or (args.split == "Validation" and not args.degrade), "ngưỡng chỉ chọn trên validation không nén"
    is_clean_validation = args.split == "Validation" and not args.degrade and not args.recrop
    serving = CONFIG_PATH.exists() and json.loads(CONFIG_PATH.read_text(encoding="utf-8"))["name"] == args.name
    # mô hình đang phục vụ giữ ngưỡng đã lưu; mô hình khác lấy ngưỡng từ lần chấm validation bản gốc
    chooses_threshold = args.save_threshold or (is_clean_validation and not serving)
    steps = []
    if args.degrade:
        side, quality = map(int, args.degrade.split(","))
        steps.append(partial(degrade, side=side, quality=quality))  # partial thì gửi được sang tiến trình đọc ảnh
    if args.recrop:
        steps.append(recrop)
    # Resize((224, 224)) vì khung cắt lại có thể lệch 1 pixel so với hình vuông
    transform = transforms.Compose([*steps, transforms.Resize((224, 224)), *VAL_TRANSFORM.transforms[1:]])

    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = build_model().to(device)
    model.load_state_dict(torch.load(MODEL_DIR / f"detector_{args.name}_best.pt", map_location=device))
    data = load_split(args.split, transform)
    scores, is_fake = predict(model, DataLoader(data, args.batch_size, num_workers=args.workers), device, use_amp=False)

    row = {"name": args.name, "split": args.split, "degrade": args.degrade, "recrop": args.recrop, "images": len(scores),
           "fake_share": round(float(is_fake.mean()), 4),
           "auc": float(roc_auc_score(is_fake, scores)), "tpr_at_fpr_1pct": tpr_at_fpr(is_fake, scores, TARGET_FPR)}
    threshold = float(np.quantile(scores[is_fake == 0], 1 - TARGET_FPR)) if chooses_threshold else saved_threshold(args.name)
    if threshold is not None:
        row.update(threshold=threshold, fpr_at_threshold=float((scores[is_fake == 0] > threshold).mean()),
                   tpr_at_threshold=float((scores[is_fake == 1] > threshold).mean()))
    if args.save_threshold:
        CONFIG_PATH.write_text(json.dumps({"name": args.name, "threshold": threshold,
                                           "chosen_on": "Validation, cắt lại" if args.recrop else "Validation", "target_fpr": TARGET_FPR}), encoding="utf-8")
    RESULTS_PATH.parent.mkdir(exist_ok=True)
    with RESULTS_PATH.open("a", encoding="utf-8") as file:
        file.write(json.dumps(row) + "\n")
    print(json.dumps(row))


if __name__ == "__main__":
    main()
