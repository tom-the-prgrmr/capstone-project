"""So tỷ lệ báo nhầm (ảnh thật bị báo giả) và bỏ sót (ảnh giả không bị báo) giữa 3 nhóm màu da trên tập test (đã loại ảnh trùng).

    python -m src.eval.skin_tone

Mỗi ảnh đi đúng đường khi chạy thật: YuNet tìm mặt, cắt lại, mô hình ONNX trên CPU, ngưỡng trong models/detector.json.
Màu da ước lượng bằng chỉ số ITA (Individual Typology Angle) trên vùng má và mũi: ITA = atan((L - 50) / b) theo độ, trong không gian CIELAB.
Giới hạn: ITA đo từ điểm ảnh nên lẫn cả ánh sáng của bức ảnh (ảnh tối bị xếp vào nhóm da tối); không có nhãn màu da do người gán.
Kết quả ghi vào results/fairness.json.
"""
import json
import math
import sys
from pathlib import Path

import cv2
import numpy as np
import onnxruntime as ort

from src.detector import CONFIG_PATH, MIN_FACE_HEIGHT, ONNX_PATH, crop_face, make_face_detector, preprocess
from src.model.train import load_split

OUTPUT_PATH = Path("results/fairness.json")
# gộp 6 mức ITA chuẩn thành 3 nhóm: sáng (very light, light), trung bình (intermediate, tan), tối (brown, dark)
GROUPS = {"sáng (ITA > 41)": (41, math.inf), "trung bình (10 < ITA ≤ 41)": (10, 41), "tối (ITA ≤ 10)": (-math.inf, 10)}


def ita(image: np.ndarray, face: np.ndarray) -> float:
    """ITA của vùng da giữa mặt: hình chữ nhật từ ngang mắt tới ngang khóe miệng, giữa hai mắt (má trong và mũi)."""
    xs, ys = face[4:14:2], face[5:14:2]  # mắt phải, mắt trái, mũi, hai khóe miệng
    left, right = int(min(xs[0], xs[1])), int(max(xs[0], xs[1]))
    top, bottom = int(max(ys[0], ys[1])), int(min(ys[3], ys[4]))
    patch = image[max(top, 0):bottom, max(left, 0):right]
    if patch.size == 0:
        return math.nan
    lab = cv2.cvtColor(patch.astype(np.float32) / 255, cv2.COLOR_BGR2Lab).reshape(-1, 3)  # ảnh float: L 0..100, b -127..127
    lightness, b = np.median(lab[:, 0]), np.median(lab[:, 2])
    return math.degrees(math.atan2(lightness - 50, b))


def wilson_interval(hits: int, total: int) -> list[float]:
    """Khoảng tin cậy 95% của một tỷ lệ (Wilson), dùng được cả khi số ca ít."""
    if total == 0:
        return [math.nan, math.nan]
    z, p = 1.96, hits / total
    centre, half = p + z * z / (2 * total), z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total))
    return [(centre - half) / (1 + z * z / total), (centre + half) / (1 + z * z / total)]


def rates(flagged: np.ndarray, is_fake: np.ndarray) -> dict:
    """Báo nhầm trên ảnh thật và bỏ sót trên ảnh giả của một nhóm ảnh."""
    false_alarms, real = int(flagged[~is_fake].sum()), int((~is_fake).sum())
    missed, fake = int((~flagged[is_fake]).sum()), int(is_fake.sum())
    return {"real": real, "false_alarms": false_alarms, "false_alarm_rate": false_alarms / real if real else None,
            "false_alarm_ci95": wilson_interval(false_alarms, real),
            "fake": fake, "missed": missed, "miss_rate": missed / fake if fake else None, "miss_ci95": wilson_interval(missed, fake)}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    session = ort.InferenceSession(str(ONNX_PATH), providers=["CPUExecutionProvider"])
    face_detector = make_face_detector()
    samples = load_split("Test", None).samples
    is_fake = np.array([label == 0 for _, label in samples])  # ImageFolder: Fake=0, Real=1

    tones, scores = [], []
    for path, _ in samples:
        image = cv2.imread(path)
        face_detector.setInputSize((image.shape[1], image.shape[0]))
        _, faces = face_detector.detect(image)
        face = max(faces, key=lambda f: f[3]) if faces is not None else None
        if face is None or face[3] < MIN_FACE_HEIGHT:  # khi chạy thật mặt này không được chấm: không tính vào nhóm nào
            tones.append(math.nan)
            scores.append(math.nan)
            continue
        logit = session.run(None, {"image": preprocess(crop_face(image, tuple(face[:4])))[None]})[0][0, 0]
        tones.append(ita(image, face))
        scores.append(1 / (1 + math.exp(-logit)))
    tones, scores = np.array(tones), np.array(scores)
    flagged = scores >= config["threshold"]  # nan >= ngưỡng là False

    scored = ~np.isnan(scores)
    report = {"name": config["name"], "split": "Test", "threshold": config["threshold"], "images": len(samples),
              "real_not_scored": int((~scored & ~is_fake).sum()), "fake_not_scored": int((~scored & is_fake).sum()),
              "skin_not_measured": int((np.isnan(tones) & scored).sum()), "all": rates(flagged[scored], is_fake[scored]),
              "groups": {name: rates(flagged[in_group], is_fake[in_group])
                         for name, (low, high) in GROUPS.items() for in_group in [(tones > low) & (tones <= high)]}}
    OUTPUT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
