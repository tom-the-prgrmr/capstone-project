"""Tạo khung hình mặt từ video RAVDESS: bản thật và bản ghép mặt kiểu Deep-Live-Cam, cả hai đi qua cùng một lần nén H.264.

    python -m src.data.make_video_set

Mỗi clip: lấy 1 trong FRAME_STEP khung, ghép mặt từng khung bằng inswapper (như Deep-Live-Cam chạy trực tiếp),
rồi nén cả chuỗi thật lẫn chuỗi ghép thành video H.264 ở cùng một độ phân giải chọn ngẫu nhiên, đọc lại, cắt mặt
đúng như src/detector.py. Clip chẵn ghép mặt một người khác (ảnh thật của bộ ảnh, cùng tập); clip lẻ ghép chính mặt
diễn viên lấy từ clip khác, để mô hình không học "mặt người này là thật".
Chia theo diễn viên. Kết quả: data/raw/video_set/<tập>/<Real|Fake>/<clip>_<kiểu>_<chiều cao>_<i>.jpg.
RAVDESS: CC BY-NC-SA 4.0, Livingstone & Russo (2018), zenodo.org/records/1188976.
"""
import sys
from pathlib import Path

import cv2
import numpy as np

from src.data.make_swaps import Swapper, landmarks
from src.detector import crop_face, find_faces, make_face_detector
from src.model.train import load_split

RAVDESS_DIR = Path("data/raw/ravdess")
VIDEO_SET_DIR = Path("data/raw/video_set")
# chia theo diễn viên, mỗi tập có cả nam (số lẻ) lẫn nữ (số chẵn)
SPLITS = {"Train": (1, 2, 3, 4, 7, 8, 9, 10), "Validation": (5, 12), "Test": (6, 11)}
FRAME_STEP = 8  # khoảng 3,75 khung mỗi giây
HEIGHTS = (720, 480, 360, 240)  # mô phỏng các mức chất lượng của app gọi video
CROPS_PER_CLIP = 6


def read_frames(path: Path) -> list[np.ndarray]:
    capture, frames, i = cv2.VideoCapture(str(path)), [], 0
    while True:
        ok, frame = capture.read()
        if not ok:
            return frames
        if i % FRAME_STEP == 0:
            frames.append(frame)
        i += 1


def compress(frames: list[np.ndarray], height: int, tmp_path: Path) -> list[np.ndarray]:
    """Thu nhỏ còn `height` dòng, nén H.264 rồi đọc lại: mất chi tiết như video qua mạng."""
    width = round(frames[0].shape[1] * height / frames[0].shape[0] / 2) * 2
    # bộ nén H.264 có sẵn của Windows (Media Foundation); bản FFmpeg trong opencv-python thiếu thư viện OpenH264
    writer = cv2.VideoWriter(str(tmp_path), cv2.CAP_MSMF, cv2.VideoWriter_fourcc(*"avc1"), 30 / FRAME_STEP, (width, height))
    assert writer.isOpened(), "không mở được bộ nén H.264"
    for frame in frames:
        writer.write(cv2.resize(frame, (width, height), interpolation=cv2.INTER_AREA))
    writer.release()
    capture, out = cv2.VideoCapture(str(tmp_path)), []
    while (frame := capture.read())[0]:
        out.append(frame[1])
    return out


def face_crops(face_detector, frames: list[np.ndarray]) -> list[np.ndarray]:
    picks = np.linspace(0, len(frames) - 1, min(CROPS_PER_CLIP, len(frames))).round().astype(int)
    crops = []
    for i in picks:
        boxes = find_faces(face_detector, frames[i])
        if boxes:
            crops.append(crop_face(frames[i], max(boxes, key=lambda box: box[3])))
    return crops


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # Windows: in tiếng Việt qua ống dẫn hỏng nếu để cp1252
    rng = np.random.default_rng(42)
    swapper, face_detector = Swapper(), make_face_detector()
    tmp_path = VIDEO_SET_DIR / "_tmp.mp4"
    for split, actors in SPLITS.items():
        for label in ("Real", "Fake"):
            (VIDEO_SET_DIR / split / label).mkdir(parents=True, exist_ok=True)
        others = [path for path, label in load_split(split, None).samples if label == 1]
        counts = {"Real": 0, "Fake": 0}
        for actor in actors:
            clips = sorted((RAVDESS_DIR / f"Actor_{actor:02d}").glob("*.mp4"))
            for k, clip in enumerate(clips):
                # chạy tiếp sau khi dừng: ảnh ghép được ghi sau cùng nên có ảnh ghép là clip đã xong
                if any((VIDEO_SET_DIR / split / "Fake").glob(f"{clip.stem}_*")):
                    continue
                for leftover in (VIDEO_SET_DIR / split / "Real").glob(f"{clip.stem}_*"):
                    leftover.unlink()  # clip đang làm dở lúc dừng
                frames = read_frames(clip)
                points = [landmarks(face_detector, frame) for frame in frames]
                frames, points = [f for f, p in zip(frames, points) if p is not None], [p for p in points if p is not None]
                if not frames:
                    continue
                if k % 2 == 0:  # mặt người khác
                    kind, source, source_points = "khac", None, None
                    while source_points is None:
                        source = cv2.imread(others[rng.integers(len(others))])
                        source_points = landmarks(face_detector, source)
                else:  # chính mặt diễn viên, lấy từ một clip khác của họ
                    kind = "chinh"
                    other_frames = read_frames(clips[(k + 1 + rng.integers(len(clips) - 1)) % len(clips)])
                    source = other_frames[len(other_frames) // 2]
                    source_points = landmarks(face_detector, source)
                    if source_points is None:
                        continue
                identity = swapper.identity(source, source_points)
                fakes = [swapper.swap(frame, p, identity) for frame, p in zip(frames, points)]
                height = int(HEIGHTS[rng.integers(len(HEIGHTS))])
                for label, sequence in (("Real", frames), ("Fake", fakes)):
                    for i, crop in enumerate(face_crops(face_detector, compress(sequence, height, tmp_path))):
                        cv2.imwrite(str(VIDEO_SET_DIR / split / label / f"{clip.stem}_{kind}_{height}_{i}.jpg"), crop,
                                    [cv2.IMWRITE_JPEG_QUALITY, 95])
                        counts[label] += 1
            print(f"{split}: xong diễn viên {actor:02d}, {counts}", flush=True)
    tmp_path.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
