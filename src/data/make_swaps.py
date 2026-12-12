"""Tạo ảnh giả kiểu Deep-Live-Cam hoặc FaceFusion: ghép mặt của một ảnh thật khác lên ảnh thật, bằng đúng mô hình mà công cụ đó dùng.

    python -m src.data.make_swaps --split Train --count 4000
    python -m src.data.make_swaps --split Validation --count 1000
    python -m src.data.make_swaps --model hyperswap --seed 43 --split Train --count 4000   # kiểu FaceFusion 3.9

Mỗi ảnh ghép lưu ở data/raw/swap/<tập>/<tên ảnh thật gốc>.jpg (hyperswap: data/raw/swap_hyperswap/), nên luôn có cặp thật/giả cùng nền, cùng tư thế.
Hyperswap dùng seed khác để chọn ảnh thật khác, không lặp lại đúng những ảnh đã ghép bằng inswapper.
Ảnh nguồn và ảnh đích lấy trong cùng một tập để không lẫn người giữa train, validation và test.
Cần models/swap/inswapper_128.onnx (huggingface.co/hacksider/deep-live-cam; bản fp32, cùng trọng số với bản fp16 mà Deep-Live-Cam dùng) và models/swap/w600k_r50.onnx (buffalo_l của insightface).
Mô hình của insightface chỉ được dùng cho nghiên cứu phi thương mại.
Hyperswap cần models/swap/hyperswap_1a_256.onnx (FaceFusion tự tải về .assets/models; giấy phép ResearchRAIL, chỉ cho nghiên cứu).
"""
import argparse
import sys
from pathlib import Path

import cv2
import numpy as np
import onnx
import onnxruntime as ort
import torch
from onnx import numpy_helper
from onnx2torch import convert

from src.detector import MIN_FACE_HEIGHT, make_face_detector
from src.model.train import load_split

SWAP_DIR = Path("data/raw/swap")
HYPERSWAP_DIR = Path("data/raw/swap_hyperswap")
SWAPPER_PATH = Path("models/swap/inswapper_128.onnx")
HYPERSWAP_PATH = Path("models/swap/hyperswap_1a_256.onnx")
# mẫu căn mặt 'arcface_128' của FaceFusion (facefusion/face_helper.py), theo tỷ lệ cạnh ảnh
FACEFUSION_ARCFACE_128 = np.array([[0.36167656, 0.40387734], [0.63696719, 0.40235469], [0.50019687, 0.56044219], [0.38710391, 0.72160547], [0.61507734, 0.72034453]], np.float32)
ARCFACE_PATH = Path("models/swap/w600k_r50.onnx")
# 5 điểm mốc chuẩn của ArcFace trên ảnh 112x112: mắt trái ảnh, mắt phải ảnh, mũi, khóe miệng trái ảnh, khóe miệng phải ảnh
ARCFACE_POINTS = np.array([[38.2946, 51.6963], [73.5318, 51.5014], [56.0252, 71.7366], [41.5493, 92.3655], [70.7299, 92.2041]], np.float32)


def landmarks(face_detector, image: np.ndarray) -> np.ndarray | None:
    """5 điểm mốc của mặt lớn nhất (YuNet trả cùng thứ tự với ArcFace); không có mặt đủ lớn thì None."""
    face_detector.setInputSize((image.shape[1], image.shape[0]))
    _, faces = face_detector.detect(image)
    if faces is None:
        return None
    face = max(faces, key=lambda f: f[3])
    return face[4:14].reshape(5, 2) if face[3] >= MIN_FACE_HEIGHT else None


def align(image: np.ndarray, points: np.ndarray, size: int) -> tuple[np.ndarray, np.ndarray]:
    """Xoay và co giãn mặt về vị trí chuẩn như insightface (ảnh 128 thì dịch sang phải 8 pixel)."""
    target = ARCFACE_POINTS * (size / 112 if size % 112 == 0 else size / 128) + (0 if size % 112 == 0 else 8 * size / 128, 0)
    matrix = cv2.estimateAffinePartial2D(points, target, method=cv2.LMEDS)[0]
    return cv2.warpAffine(image, matrix, (size, size), borderValue=0.0), matrix


class Swapper:
    def __init__(self) -> None:
        # đổi ONNX sang PyTorch để chạy trên GPU: onnxruntime trong .venv chỉ có CPU (khoảng 1 giây mỗi ảnh, GPU khoảng 0,2 giây)
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.arcface = convert(onnx.load(str(ARCFACE_PATH))).to(self.device).eval()
        swapper = onnx.load(str(SWAPPER_PATH))
        self.emap = numpy_helper.to_array(swapper.graph.initializer[-1]).astype(np.float32)
        self.swapper = convert(swapper).to(self.device).eval()

    @torch.no_grad()
    def run(self, model, *inputs: np.ndarray) -> np.ndarray:
        return model(*(torch.from_numpy(x).to(self.device) for x in inputs)).float().cpu().numpy()

    def identity(self, image: np.ndarray, points: np.ndarray) -> np.ndarray:
        face, _ = align(image, points, 112)
        blob = cv2.dnn.blobFromImage(face, 1 / 127.5, (112, 112), (127.5, 127.5, 127.5), swapRB=True)
        embedding = self.run(self.arcface, blob)[0]
        return embedding / np.linalg.norm(embedding)

    def swap(self, target: np.ndarray, target_points: np.ndarray, source_identity: np.ndarray) -> np.ndarray:
        """Ghép danh tính nguồn lên mặt đích rồi dán lại vào ảnh, viền mặt làm mờ như insightface paste_back."""
        face, matrix = align(target, target_points, 128)
        latent = source_identity.reshape(1, -1) @ self.emap
        latent /= np.linalg.norm(latent)
        blob = cv2.dnn.blobFromImage(face, 1 / 255, (128, 128), (0, 0, 0), swapRB=True)
        out = self.run(self.swapper, blob, latent.astype(np.float32))[0]
        fake = np.clip(out.transpose(1, 2, 0) * 255, 0, 255).astype(np.uint8)[:, :, ::-1]
        inverse = cv2.invertAffineTransform(matrix)
        height, width = target.shape[:2]
        fake = cv2.warpAffine(fake, inverse, (width, height), borderValue=0.0)
        mask = cv2.warpAffine(np.full((128, 128), 255, np.uint8), inverse, (width, height), borderValue=0.0)
        mask = (mask > 20).astype(np.uint8) * 255
        rows, cols = np.where(mask == 255)
        mask_size = int(np.sqrt((rows.max() - rows.min()) * (cols.max() - cols.min())))
        k = max(mask_size // 10, 10)
        mask = cv2.erode(mask, np.ones((k, k), np.uint8))
        k = max(mask_size // 20, 5)
        mask = cv2.GaussianBlur(mask, (2 * k + 1, 2 * k + 1), 0)[:, :, None].astype(np.float32) / 255
        return (mask * fake + (1 - mask) * target).astype(np.uint8)


class HyperSwapper(Swapper):
    """Ghép mặt như FaceFusion 3.9 để mặc định: hyperswap_1a_256, face_swapper_weight 0,5 (không trộn danh tính đích),
    mặt nạ hộp làm mờ 0,3, không pixel boost. Khác FaceFusion ở chỗ lấy 5 điểm mốc từ YuNet thay vì yoloface + 2dfan4."""

    SIZE = 256

    def __init__(self) -> None:
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.arcface = convert(onnx.load(str(ARCFACE_PATH))).to(self.device).eval()
        # chạy trên CPU: đổi sang PyTorch cho ra NaN và không nhanh hơn (khoảng 0,3 giây mỗi ảnh)
        self.swapper = ort.InferenceSession(str(HYPERSWAP_PATH), providers=["CPUExecutionProvider"])
        # mặt nạ hộp của FaceFusion (create_box_mask): viền 19 pixel bằng 0 rồi làm mờ
        blur = int(self.SIZE * 0.5 * 0.3)
        edge = max(blur // 2, 1)
        box = np.zeros((self.SIZE, self.SIZE), np.float32)
        box[edge:-edge, edge:-edge] = 1
        self.mask = cv2.GaussianBlur(box, (0, 0), blur * 0.25)

    def swap(self, target: np.ndarray, target_points: np.ndarray, source_identity: np.ndarray) -> np.ndarray:
        matrix = cv2.estimateAffinePartial2D(target_points, FACEFUSION_ARCFACE_128 * self.SIZE, method=cv2.RANSAC, ransacReprojThreshold=100)[0]
        face = cv2.warpAffine(target, matrix, (self.SIZE, self.SIZE), borderMode=cv2.BORDER_REPLICATE, flags=cv2.INTER_AREA)
        blob = ((face[:, :, ::-1] / 255.0 - 0.5) / 0.5).transpose(2, 0, 1)[None].astype(np.float32)
        out = self.swapper.run(None, {"source": source_identity.reshape(1, -1).astype(np.float32), "target": blob})[0][0]
        fake = (np.clip(out.transpose(1, 2, 0) * 0.5 + 0.5, 0, 1)[:, :, ::-1] * 255).astype(np.float32)
        inverse = cv2.invertAffineTransform(matrix)
        height, width = target.shape[:2]
        fake = cv2.warpAffine(fake, inverse, (width, height), borderMode=cv2.BORDER_REPLICATE)
        mask = cv2.warpAffine(self.mask, inverse, (width, height)).clip(0, 1)[:, :, None]
        return (mask * fake + (1 - mask) * target).astype(np.uint8)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # Windows: in tiếng Việt qua ống dẫn hỏng nếu để cp1252
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=["Train", "Validation", "Test"], required=True)
    parser.add_argument("--count", type=int, required=True)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--model", choices=["inswapper", "hyperswap"], default="inswapper", help="inswapper: kiểu Deep-Live-Cam; hyperswap: kiểu FaceFusion")
    args = parser.parse_args()

    reals = [path for path, label in load_split(args.split, None).samples if label == 1]  # Fake=0, Real=1
    rng = np.random.default_rng(args.seed)
    order = rng.permutation(len(reals))
    out_dir = (HYPERSWAP_DIR if args.model == "hyperswap" else SWAP_DIR) / args.split
    out_dir.mkdir(parents=True, exist_ok=True)
    face_detector, swapper = make_face_detector(), HyperSwapper() if args.model == "hyperswap" else Swapper()

    made = skipped = 0
    for i in order:
        if made >= args.count:
            break
        target_path = Path(reals[i])
        source_path = Path(reals[rng.integers(len(reals))])
        target, source = cv2.imread(str(target_path)), cv2.imread(str(source_path))
        target_points, source_points = landmarks(face_detector, target), landmarks(face_detector, source)
        if target_points is None or source_points is None or source_path == target_path:
            skipped += 1
            continue
        fake = swapper.swap(target, target_points, swapper.identity(source, source_points))
        cv2.imwrite(str(out_dir / target_path.name), fake, [cv2.IMWRITE_JPEG_QUALITY, 95])
        made += 1
        if made % 500 == 0:
            print(f"{made}/{args.count}", flush=True)
    print(f"xong {args.split}: {made} ảnh ghép, bỏ qua {skipped} ảnh không thấy mặt -> {out_dir}")


if __name__ == "__main__":
    main()
