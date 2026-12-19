"""Train bộ phát hiện mặt giả (EfficientNet-B0).

    python src/model/train.py --mode frozen      # baseline: chỉ học lớp cuối
    python src/model/train.py --mode finetune    # học cả mạng
    python src/model/train.py --mode finetune --resume   # chạy tiếp sau khi bị ngắt
    python src/model/train.py --mode finetune --augment --name finetune_aug   # thêm augmentation kiểu video call
    python src/model/train.py --mode finetune --augment --swap --init finetune_aug --epochs 3 --name finetune_swap   # thêm ảnh ghép mặt kiểu Deep-Live-Cam
    python src/model/train.py --mode finetune --augment --swap --video --init finetune_swap --epochs 3 --name finetune_video   # thêm khung hình video thật/ghép đã nén
    python src/model/train.py --mode finetune --augment --swap --hyperswap --init finetune_swap --epochs 3 --name finetune_hyperswap   # thêm ảnh ghép kiểu FaceFusion

Hai chế độ chỉ khác một điểm: thân mạng có được học hay không.
"""
import argparse
import copy
import sys
import io
import json
import random
import subprocess
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import torch
import torchvision
from PIL import Image
from sklearn.metrics import roc_auc_score
from torch.utils.data import ConcatDataset, DataLoader, Subset
from torchvision import transforms
from torchvision.datasets import ImageFolder

DATA_DIR = Path("data/raw/deepfake_real_images/Dataset")
DUPLICATES_PATH = Path("data/processed/duplicates.json")
SWAP_DIR = Path("data/raw/swap")
HYPERSWAP_DIR = Path("data/raw/swap_hyperswap")  # src/data/make_swaps.py --model hyperswap (kiểu FaceFusion)
VIDEO_SET_DIR = Path("data/raw/video_set")  # src/data/make_video_set.py
MODEL_DIR = Path("models")
RESULTS_PATH = Path("results/detector.jsonl")
HEAD_LR = 1e-3
BACKBONE_LR = 1e-4
NORMALIZE = transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])
TRAIN_TRANSFORM = transforms.Compose([transforms.Resize(224), transforms.RandomHorizontalFlip(), transforms.ToTensor(), NORMALIZE])
VAL_TRANSFORM = transforms.Compose([transforms.Resize(224), transforms.ToTensor(), NORMALIZE])


def degrade(image: Image.Image, side: int, quality: int) -> Image.Image:
    """Thu nhỏ ảnh còn cạnh `side` rồi nén JPEG: mô phỏng khuôn mặt sau khi đi qua Zoom/Meet/Teams."""
    buffer = io.BytesIO()
    image.resize((side, side), Image.BILINEAR).save(buffer, "JPEG", quality=quality)
    return Image.open(buffer).convert("RGB")


def random_degrade(image: Image.Image) -> Image.Image:
    return image if random.random() < 0.5 else degrade(image, random.randint(64, 256), random.randint(30, 90))


# Augmentation kiểu video call: khung cắt lệch và to nhỏ khoảng 0,8-1,25 lần (lặp mép như src/detector.py), rồi thu nhỏ + nén.
AUGMENT_TRANSFORM = transforms.Compose([
    transforms.Pad(32, padding_mode="edge"), transforms.RandomResizedCrop(224, scale=(0.4, 1.0), ratio=(0.9, 1.1)),
    transforms.Lambda(random_degrade), transforms.Resize((224, 224)), transforms.RandomHorizontalFlip(), transforms.ToTensor(), NORMALIZE])
PAUSE_AT_CELSIUS = 85  # GPU nóng tới mức này thì tạm nghỉ cho nguội rồi chạy tiếp


def tpr_at_fpr(is_fake: np.ndarray, scores: np.ndarray, fpr: float = 0.01) -> float:
    """Tỷ lệ ảnh giả bị bắt khi ngưỡng chỉ cho phép báo nhầm `fpr` ảnh thật."""
    threshold = np.quantile(scores[is_fake == 0], 1 - fpr)
    return float((scores[is_fake == 1] > threshold).mean())


def build_model(pretrained: bool = True) -> torch.nn.Module:
    # pretrained=False khi sắp nạp file .pt: khỏi tải trọng số ImageNet (container không có mạng hay ~/.cache vẫn chạy)
    model = torchvision.models.efficientnet_b0(weights="DEFAULT" if pretrained else None)
    model.classifier[1] = torch.nn.Linear(1280, 1)  # một đầu ra: logit "ảnh giả"
    return model


def gpu_temperature() -> int | None:
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=temperature.gpu", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=10).stdout
        return int(out.split()[0])
    except (OSError, ValueError, IndexError, subprocess.TimeoutExpired):
        return None


def load_split(split: str, transform) -> ImageFolder:
    """Đọc một tập ảnh; với Validation và Test thì bỏ ảnh trùng (src/data/find_duplicates.py) để số liệu không đẹp giả."""
    data = ImageFolder(DATA_DIR / split, transform)
    assert data.classes == ["Fake", "Real"], data.classes
    if split != "Train":
        exclude = set(json.loads(DUPLICATES_PATH.read_text(encoding="utf-8"))["exclude"])
        data.samples = [s for s in data.samples if Path(s[0]).relative_to(DATA_DIR).as_posix() not in exclude]
    return data


def swap_pairs(data: ImageFolder, split: str, root: Path | None = None) -> ImageFolder:
    """Các cặp (ảnh thật gốc, ảnh ghép mặt) do src/data/make_swaps.py tạo, dùng cùng transform với `data`.
    `root` là SWAP_DIR (mặc định; inswapper, kiểu Deep-Live-Cam) hoặc HYPERSWAP_DIR (kiểu FaceFusion)."""
    root = root or SWAP_DIR  # đọc lúc gọi, không lúc định nghĩa, để test đổi được SWAP_DIR
    pairs = copy.copy(data)
    fakes = sorted((root / split).glob("*.jpg"))
    assert fakes, f"chưa có ảnh ghép trong {root / split}: chạy python -m src.data.make_swaps --split {split}"
    pairs.samples = [s for fake in fakes for s in ((str(fake), 0), (str(DATA_DIR / split / "Real" / fake.name), 1))]
    return pairs


def video_frames(split: str, transform) -> ImageFolder:
    """Khung hình mặt cắt từ video RAVDESS thật và bản ghép mặt, đã nén H.264 (src/data/make_video_set.py)."""
    data = ImageFolder(VIDEO_SET_DIR / split, transform)
    assert data.classes == ["Fake", "Real"], data.classes
    return data


def subset(dataset: ImageFolder, size: int, seed: int) -> Subset:
    order = np.random.default_rng(seed).permutation(len(dataset))
    return Subset(dataset, order[:size].tolist())


@torch.no_grad()
def predict(model, loader, device, use_amp) -> tuple[np.ndarray, np.ndarray]:
    """Trả về (điểm giả 0..1, nhãn với giả=1) cho mọi ảnh của loader."""
    model.eval()
    scores, labels = [], []
    for images, targets in loader:
        with torch.autocast(device, enabled=use_amp):
            logits = model(images.to(device))
        scores.append(torch.sigmoid(logits.float()).squeeze(1).cpu().numpy())
        labels.append(1 - targets.numpy())  # ImageFolder: Fake=0, Real=1 -> đổi thành giả=1
    scores, labels = np.concatenate(scores), np.concatenate(labels)
    if not np.isfinite(scores).all():
        raise SystemExit("điểm ra NaN; nếu đang dùng --amp thì bỏ cờ đó")
    return scores, labels


def evaluate(model, loader, device, use_amp) -> dict:
    scores, labels = predict(model, loader, device, use_amp)
    return {"auc": float(roc_auc_score(labels, scores)), "tpr_at_fpr_1pct": tpr_at_fpr(labels, scores)}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # Windows: in tiếng Việt qua ống dẫn hỏng nếu để cp1252
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["frozen", "finetune"], required=True)
    parser.add_argument("--name", help="tên lần chạy, mặc định bằng --mode")
    parser.add_argument("--train-size", type=int, default=20000)
    parser.add_argument("--val-size", type=int, default=5000)
    parser.add_argument("--epochs", type=int, default=5)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--workers", type=int, default=4)
    # mặc định tắt: GTX 16xx cho ra NaN khi tính nửa độ chính xác, và cũng không nhanh hơn
    parser.add_argument("--amp", action="store_true", help="bật tính toán nửa độ chính xác (không dùng được trên GTX 16xx)")
    parser.add_argument("--augment", action="store_true", help="augmentation kiểu video call: cắt lệch, đổi tỷ lệ, thu nhỏ, nén JPEG")
    parser.add_argument("--swap", action="store_true", help="thêm mọi cặp thật/ghép mặt kiểu Deep-Live-Cam (src/data/make_swaps.py) vào train và validation")
    parser.add_argument("--hyperswap", action="store_true", help="thêm mọi cặp thật/ghép mặt kiểu FaceFusion (make_swaps.py --model hyperswap) vào train và validation")
    parser.add_argument("--video", action="store_true", help="thêm khung hình video thật/ghép đã nén (src/data/make_video_set.py) vào train và validation")
    parser.add_argument("--init", help="bắt đầu từ mô hình đã train này (tên lần chạy) thay vì từ ImageNet")
    parser.add_argument("--resume", action="store_true", help="chạy tiếp từ vòng học đã lưu gần nhất")
    args = parser.parse_args()

    name = args.name or args.mode
    device = "cuda" if torch.cuda.is_available() else "cpu"
    use_amp = device == "cuda" and args.amp
    config = {k: v for k, v in vars(args).items() if k not in ("resume", "workers", "epochs")} | {"name": name}
    last_path = MODEL_DIR / f"detector_{name}_last.pt"
    log_path = RESULTS_PATH.parent / "train_logs" / f"{name}.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)

    def log(message: str) -> None:
        """In ra màn hình và ghi thêm vào file log của lần chạy, kèm giờ."""
        print(message, flush=True)
        with log_path.open("a", encoding="utf-8") as file:
            file.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} {message}\n")

    run_info = config | {"epochs": args.epochs, "amp": use_amp, "device": device, "resume": args.resume}
    log(f"bắt đầu: {json.dumps(run_info)}")
    best_path = MODEL_DIR / f"detector_{name}_best.pt"
    torch.manual_seed(args.seed)

    train_data = load_split("Train", AUGMENT_TRANSFORM if args.augment else TRAIN_TRANSFORM)
    val_data = load_split("Validation", VAL_TRANSFORM)
    val_set = subset(val_data, args.val_size, args.seed)
    if args.swap:
        val_set = ConcatDataset([val_set, swap_pairs(val_data, "Validation")])
    if args.hyperswap:
        val_set = ConcatDataset([val_set, swap_pairs(val_data, "Validation", HYPERSWAP_DIR)])
    if args.video:
        val_set = ConcatDataset([val_set, video_frames("Validation", VAL_TRANSFORM)])
    val_loader = DataLoader(val_set, args.batch_size * 2, num_workers=args.workers)

    model = build_model().to(device)
    if args.init and not args.resume:
        model.load_state_dict(torch.load(MODEL_DIR / f"detector_{args.init}_best.pt", map_location=device))
    frozen = args.mode == "frozen"
    for param in model.features.parameters():
        param.requires_grad = not frozen
    groups = [{"params": model.classifier.parameters(), "lr": HEAD_LR}]
    if not frozen:
        groups.append({"params": model.features.parameters(), "lr": BACKBONE_LR})
    optimizer = torch.optim.AdamW(groups)
    scaler = torch.amp.GradScaler(enabled=use_amp)
    criterion = torch.nn.BCEWithLogitsLoss()

    state = {"epoch": 0, "best_auc": 0.0, "history": [], "train_seconds": 0.0, "max_gpu_celsius": 0}
    if args.resume:
        checkpoint = torch.load(last_path, map_location=device, weights_only=False)
        assert checkpoint["config"] == config, f"cấu hình khác lần chạy trước: {checkpoint['config']}"
        model.load_state_dict(checkpoint["model"])
        optimizer.load_state_dict(checkpoint["optimizer"])
        scaler.load_state_dict(checkpoint["scaler"])
        state = checkpoint["state"]
        log(f"chạy tiếp từ sau vòng {state['epoch']}")

    MODEL_DIR.mkdir(exist_ok=True)
    for epoch in range(state["epoch"] + 1, args.epochs + 1):
        started = time.time()
        # seed theo vòng học để thứ tự ảnh giống nhau dù chạy liền hay chạy tiếp
        generator = torch.Generator().manual_seed(args.seed + epoch)
        train_set = subset(train_data, args.train_size, args.seed)
        if args.swap:
            train_set = ConcatDataset([train_set, swap_pairs(train_data, "Train")])
        if args.hyperswap:
            train_set = ConcatDataset([train_set, swap_pairs(train_data, "Train", HYPERSWAP_DIR)])
        if args.video:
            train_set = ConcatDataset([train_set, video_frames("Train", train_data.transform)])
        loader = DataLoader(train_set, args.batch_size, shuffle=True,
                            generator=generator, num_workers=args.workers, drop_last=True)
        model.train()
        if frozen:
            model.features.eval()  # giữ nguyên thống kê BatchNorm của thân mạng
        total_loss = 0.0
        for step, (images, targets) in enumerate(loader, 1):
            labels = (1 - targets).float().unsqueeze(1).to(device)
            with torch.autocast(device, enabled=use_amp):
                loss = criterion(model(images.to(device)), labels)
            if not torch.isfinite(loss):
                raise SystemExit("loss không hữu hạn; nếu đang dùng --amp thì bỏ cờ đó")
            optimizer.zero_grad()
            scaler.scale(loss).backward()
            scaler.step(optimizer)
            scaler.update()
            total_loss += loss.item()
            if step % 100 == 0:
                celsius = gpu_temperature()
                log(f"vòng {epoch} bước {step}/{len(loader)} loss {total_loss / step:.4f} GPU {celsius}°C")
                state["max_gpu_celsius"] = max(state["max_gpu_celsius"], celsius or 0)
                while (gpu_temperature() or 0) >= PAUSE_AT_CELSIUS:
                    log(f"GPU nóng từ {PAUSE_AT_CELSIUS}°C trở lên, tạm nghỉ 30 giây")
                    time.sleep(30)

        metrics = evaluate(model, val_loader, device, use_amp)
        state["epoch"] = epoch
        state["train_seconds"] += time.time() - started
        state["history"].append({"epoch": epoch, "loss": total_loss / len(loader), **metrics})
        log(json.dumps(state["history"][-1]))
        if metrics["auc"] > state["best_auc"]:
            state["best_auc"] = metrics["auc"]
            torch.save(model.state_dict(), best_path)
        torch.save({"model": model.state_dict(), "optimizer": optimizer.state_dict(), "scaler": scaler.state_dict(),
                    "state": state, "config": config}, last_path)

    best = max(state["history"], key=lambda row: row["auc"])
    RESULTS_PATH.parent.mkdir(exist_ok=True)
    with RESULTS_PATH.open("a", encoding="utf-8") as file:
        file.write(json.dumps({**config, "epochs": args.epochs, "amp": use_amp, "split": "validation",
                               "best": best, "finished_at": datetime.now().isoformat(timespec="seconds"), "log": log_path.as_posix(),
                               "train_seconds": round(state["train_seconds"]),
                               "max_gpu_celsius": state["max_gpu_celsius"],
                               "history": state["history"]}) + "\n")
    log(f"xong: AUC validation tốt nhất {best['auc']:.4f} ở vòng {best['epoch']}; mô hình lưu ở {best_path}")


if __name__ == "__main__":
    main()
