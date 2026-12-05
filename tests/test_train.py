import numpy as np

from src.model.train import tpr_at_fpr


def test_tpr_at_fpr():
    is_fake = np.array([0] * 100 + [1] * 4)
    # ảnh thật có điểm 0.00..0.99; ngưỡng ở mức báo nhầm 1% nằm sát 0.98
    scores = np.concatenate([np.arange(100) / 100, [0.5, 0.97, 0.995, 1.0]])
    assert tpr_at_fpr(is_fake, scores, fpr=0.01) == 0.5
