"""Đếm ảnh theo tập và nhãn, kiểm tra kích thước ảnh -> data/processed/stats.json."""
import json
import random
from pathlib import Path

import cv2

RAW_DIR = Path("data/raw/deepfake_real_images/Dataset")
OUT_PATH = Path("data/processed/stats.json")
SEED = 42


def main() -> None:
    random.seed(SEED)
    stats = {"source": "kaggle manjilkarki/deepfake-and-real-images (từ OpenForensics)", "splits": {}}
    for split_dir in sorted(RAW_DIR.iterdir()):
        for label_dir in sorted(split_dir.iterdir()):
            files = sorted(label_dir.glob("*.jpg"))
            sizes = {}
            unreadable = 0
            for path in random.sample(files, min(200, len(files))):
                image = cv2.imread(str(path))
                if image is None:
                    unreadable += 1
                    continue
                key = f"{image.shape[1]}x{image.shape[0]}"
                sizes[key] = sizes.get(key, 0) + 1
            stats["splits"].setdefault(split_dir.name, {})[label_dir.name] = {
                "count": len(files),
                "sampled_sizes": sizes,
                "sampled_unreadable": unreadable,
            }
    assert stats["splits"], f"không thấy dữ liệu trong {RAW_DIR}"
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(stats, ensure_ascii=False))


if __name__ == "__main__":
    main()
