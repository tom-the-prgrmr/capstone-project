import cv2
import numpy as np

from src.data.find_duplicates import dhash


def test_dhash_same_after_resize_differs_for_other_image():
    y, x = np.mgrid[0:256, 0:256]
    image = (127 + 120 * np.sin(x / 23.0) * np.cos(y / 31.0)).astype(np.uint8)
    other = (127 + 120 * np.sin(x / 11.0 + 1) * np.cos(y / 17.0)).astype(np.uint8)
    assert dhash(image) == dhash(cv2.resize(image, (128, 128), interpolation=cv2.INTER_AREA))
    assert dhash(image) != dhash(other)
