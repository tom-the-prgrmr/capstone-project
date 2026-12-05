"""Tìm ảnh trùng hoặc gần trùng giữa train và validation/test -> data/processed/duplicates.json.

Hai ảnh coi là trùng khi mã băm dHash 64 bit giống hệt nhau (chịu được nén lại và đổi cỡ nhẹ).
"""
import json
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np

RAW_DIR = Path("data/raw/deepfake_real_images/Dataset")
OUT_PATH = Path("data/processed/duplicates.json")


def dhash(gray: np.ndarray) -> int:
    small = cv2.resize(gray, (9, 8), interpolation=cv2.INTER_AREA)
    bits = small[:, 1:] > small[:, :-1]
    return int(np.packbits(bits).view(">u8")[0])


def hash_file(path: str) -> int:
    gray = cv2.imread(path, cv2.IMREAD_REDUCED_GRAYSCALE_4)
    assert gray is not None, f"không đọc được {path}"
    return dhash(gray)


def hash_split(pool: Pool, split: str) -> dict[str, int]:
    files = sorted(str(p.relative_to(RAW_DIR).as_posix()) for p in (RAW_DIR / split).rglob("*.jpg"))
    hashes = pool.map(hash_file, [str(RAW_DIR / f) for f in files], chunksize=512)
    return dict(zip(files, hashes))


def main() -> None:
    with Pool(8) as pool:
        train, validation, test = (hash_split(pool, s) for s in ("Train", "Validation", "Test"))
    train_hashes = set(train.values())
    validation_dup = sorted(f for f, h in validation.items() if h in train_hashes)
    seen = train_hashes | set(validation.values())
    test_dup = sorted(f for f, h in test.items() if h in seen)
    result = {
        "method": "dHash 64 bit giống hệt",
        "train_internal_duplicates": len(train) - len(train_hashes),
        "validation_in_train": len(validation_dup),
        "test_in_train_or_validation": len(test_dup),
        "test_in_train": sum(h in train_hashes for h in test.values()),
        "exclude": validation_dup + test_dup,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(result, indent=1), encoding="utf-8")
    print({k: v for k, v in result.items() if k != "exclude"})


if __name__ == "__main__":
    main()
