import numpy as np
import torch
from PIL import Image

from src.eval.error_analysis import error_rates_by_quartile
from src.model.gradcam import grad_cam
from src.model.train import AUGMENT_TRANSFORM, build_model, degrade


def test_degrade_keeps_rgb_and_shrinks():
    image = Image.fromarray(np.random.default_rng(0).integers(0, 255, (256, 256, 3), dtype=np.uint8))
    small = degrade(image, 96, 30)
    assert small.size == (96, 96) and small.mode == "RGB"
    assert AUGMENT_TRANSFORM(image).shape == (3, 224, 224)


def test_grad_cam_gives_one_normalised_map_per_image():
    cam = grad_cam(build_model().eval(), torch.randn(2, 3, 224, 224, generator=torch.Generator().manual_seed(0)))
    assert cam.shape == (2, 7, 7) and cam.min() >= 0 and cam.max() <= 1


def test_error_rates_by_quartile():
    values = np.arange(8.0)  # nhóm 1: 0,1  nhóm 2: 2,3  nhóm 3: 4,5  nhóm 4: 6,7
    is_fake = np.array([0, 0, 0, 1, 1, 1, 0, 1])
    flagged = np.array([1, 0, 0, 1, 0, 0, 0, 1], bool)
    rows = error_rates_by_quartile(values, is_fake, flagged)
    assert [row["false_alarm_rate"] for row in rows] == [0.5, 0.0, None, 0.0]
    assert [row["miss_rate"] for row in rows] == [None, 0.0, 1.0, 0.0]
