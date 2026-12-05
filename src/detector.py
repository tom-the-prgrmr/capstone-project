"""Tìm mặt trong một khung hình và chấm điểm giả cho từng mặt (dùng khi chạy thật, chỉ cần CPU)."""
import json
from pathlib import Path

import cv2
import numpy as np
import onnxruntime as ort

YUNET_PATH = Path("models/face_detection_yunet_2023mar.onnx")
ONNX_PATH = Path("models/detector.onnx")
CONFIG_PATH = Path("models/detector.json")
# Đo trên 600 ảnh train: khung mặt YuNet cao khoảng 49% cạnh ảnh và nằm giữa ảnh,
# nên khi chạy thật cắt hình vuông cạnh 2 x chiều cao khung mặt để giống ảnh train.
CROP_SCALE = 2.0
DETECT_MAX_SIDE = 960  # thu nhỏ khung hình trước khi tìm mặt cho nhanh
MIN_FACE_HEIGHT = 40  # mặt nhỏ hơn mức này (pixel) không đủ chi tiết để chấm
MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)


def crop_face(image: np.ndarray, box: tuple[float, float, float, float]) -> np.ndarray:
    """Cắt hình vuông quanh khung mặt (x, y, w, h); phần tràn ra ngoài ảnh được lặp mép."""
    x, y, w, h = box
    half = int(round(CROP_SCALE * h / 2))
    cx, cy = int(round(x + w / 2)), int(round(y + h / 2))
    padded = cv2.copyMakeBorder(image, half, half, half, half, cv2.BORDER_REPLICATE)
    return padded[cy:cy + 2 * half, cx:cx + 2 * half]


def preprocess(face_bgr: np.ndarray) -> np.ndarray:
    rgb = cv2.cvtColor(cv2.resize(face_bgr, (224, 224), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB)
    return ((rgb.astype(np.float32) / 255 - MEAN) / STD).transpose(2, 0, 1)


def make_face_detector() -> cv2.FaceDetectorYN:
    return cv2.FaceDetectorYN.create(str(YUNET_PATH), "", (320, 320), 0.6)


def find_faces(face_detector: cv2.FaceDetectorYN, image: np.ndarray) -> list[tuple[float, float, float, float]]:
    scale = min(1.0, DETECT_MAX_SIDE / max(image.shape[:2]))
    small = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA) if scale < 1 else image
    face_detector.setInputSize((small.shape[1], small.shape[0]))
    _, faces = face_detector.detect(small)
    boxes = [] if faces is None else [tuple(float(v) / scale for v in face[:4]) for face in faces]
    return [box for box in boxes if box[3] >= MIN_FACE_HEIGHT]


class Detector:
    def __init__(self) -> None:
        self.face_detector = make_face_detector()
        self.session = ort.InferenceSession(str(ONNX_PATH), providers=["CPUExecutionProvider"])
        self.threshold = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))["threshold"]

    def score_faces(self, image: np.ndarray) -> list[dict]:
        """Trả về mỗi mặt một dòng: khung (x, y, w, h) trên ảnh gốc và điểm giả 0..1; mặt vượt ngưỡng có thêm heatmap Grad-CAM 7x7."""
        boxes = find_faces(self.face_detector, image)
        if not boxes:
            return []
        batch = np.stack([preprocess(crop_face(image, box)) for box in boxes])
        logits = self.session.run(None, {"image": batch})[0][:, 0]
        scores = 1 / (1 + np.exp(-logits))
        faces = [{"box": [round(v) for v in box], "score": round(float(score), 4)} for box, score in zip(boxes, scores)]
        suspect = [i for i, score in enumerate(scores) if score >= self.threshold]
        if suspect:
            import torch  # nạp muộn: chỉ cần khi có mặt vượt ngưỡng

            from src.model.gradcam import deployed_model, grad_cam
            heatmaps = grad_cam(deployed_model(), torch.from_numpy(batch[suspect]))
            for i, heatmap in zip(suspect, heatmaps):
                # heatmap phủ lên hình vuông đã cắt: tâm trùng tâm khung mặt, cạnh CROP_SCALE x chiều cao khung
                faces[i]["heatmap"] = np.round(heatmap, 2).tolist()
        return faces
