"""Grad-CAM: vùng nào của khuôn mặt khiến mô hình chấm điểm giả cao.

Chỉ gọi khi có khuôn mặt vượt ngưỡng, nên bản PyTorch của mô hình chỉ được nạp ở lần gọi đầu tiên.
"""
import json
from functools import lru_cache

import numpy as np
import torch

from src.model.train import MODEL_DIR, build_model


def grad_cam(model: torch.nn.Module, images: torch.Tensor) -> np.ndarray:
    """Trả về mỗi ảnh một bản đồ 7x7, giá trị 0..1 (1 = vùng đẩy điểm giả lên mạnh nhất)."""
    kept = {}
    hook = model.features.register_forward_hook(lambda module, inputs, output: kept.update(maps=output))
    try:
        with torch.enable_grad():
            logits = model(images)
            gradients = torch.autograd.grad(logits.sum(), kept["maps"])[0]
    finally:
        hook.remove()
    weights = gradients.mean(dim=(2, 3), keepdim=True)  # mỗi kênh đặc trưng quan trọng bao nhiêu với logit "giả"
    cam = torch.relu((weights * kept["maps"]).sum(dim=1))
    return (cam / cam.amax(dim=(1, 2), keepdim=True).clamp_min(1e-8)).detach().numpy()


@lru_cache(maxsize=1)
def deployed_model() -> torch.nn.Module:
    """Bản PyTorch của đúng mô hình đang phục vụ (tên ghi trong models/detector.json)."""
    name = json.loads((MODEL_DIR / "detector.json").read_text(encoding="utf-8"))["name"]
    model = build_model(pretrained=False)
    model.load_state_dict(torch.load(MODEL_DIR / f"detector_{name}_best.pt", map_location="cpu", weights_only=True))
    return model.eval()
