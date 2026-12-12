from pathlib import Path

import cv2
import numpy as np
from torchvision.datasets import ImageFolder

from src.data.make_swaps import ARCFACE_POINTS, align
from src.model import train


def test_align_puts_landmarks_on_arcface_template():
    points = ARCFACE_POINTS * 2 + 30  # một mặt to gấp đôi, lệch góc
    _, matrix = align(np.zeros((300, 300, 3), np.uint8), points, 112)
    moved = cv2.transform(points[None], matrix)[0]
    assert np.abs(moved - ARCFACE_POINTS).max() < 0.01


def test_swap_pairs_pairs_each_fake_with_its_real(tmp_path, monkeypatch):
    for folder in ("data/Validation/Real", "data/Validation/Fake", "swap/Validation"):
        (tmp_path / folder).mkdir(parents=True)
    for name in ("real_1.jpg", "real_2.jpg"):
        cv2.imwrite(str(tmp_path / "data/Validation/Real" / name), np.zeros((8, 8, 3), np.uint8))
        cv2.imwrite(str(tmp_path / "swap/Validation" / name), np.zeros((8, 8, 3), np.uint8))
    cv2.imwrite(str(tmp_path / "data/Validation/Fake/fake_1.jpg"), np.zeros((8, 8, 3), np.uint8))
    monkeypatch.setattr(train, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(train, "SWAP_DIR", tmp_path / "swap")

    pairs = train.swap_pairs(ImageFolder(tmp_path / "data/Validation"), "Validation")

    assert len(pairs) == 4
    labels = {(Path(path).name, Path(path).parent.name, label) for path, label in pairs.samples}
    assert labels == {("real_1.jpg", "Validation", 0), ("real_1.jpg", "Real", 1), ("real_2.jpg", "Validation", 0), ("real_2.jpg", "Real", 1)}


def test_swap_pairs_reads_hyperswap_folder_when_given(tmp_path, monkeypatch):
    for folder in ("data/Train/Real", "data/Train/Fake", "swap/Train", "hyper/Train"):
        (tmp_path / folder).mkdir(parents=True)
    for name in ("real_1.jpg", "real_2.jpg"):
        cv2.imwrite(str(tmp_path / "data/Train/Real" / name), np.zeros((8, 8, 3), np.uint8))
    cv2.imwrite(str(tmp_path / "data/Train/Fake/fake_1.jpg"), np.zeros((8, 8, 3), np.uint8))
    cv2.imwrite(str(tmp_path / "swap/Train/real_1.jpg"), np.zeros((8, 8, 3), np.uint8))
    cv2.imwrite(str(tmp_path / "hyper/Train/real_2.jpg"), np.zeros((8, 8, 3), np.uint8))
    monkeypatch.setattr(train, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(train, "SWAP_DIR", tmp_path / "swap")

    data = ImageFolder(tmp_path / "data/Train")
    pairs = train.swap_pairs(data, "Train", tmp_path / "hyper")

    assert {(Path(path).parent.name, label) for path, label in pairs.samples} == {("Train", 0), ("Real", 1)}
    assert {Path(path).name for path, _ in pairs.samples} == {"real_2.jpg"}
    assert {Path(path).name for path, _ in train.swap_pairs(data, "Train").samples} == {"real_1.jpg"}  # mặc định vẫn là inswapper
