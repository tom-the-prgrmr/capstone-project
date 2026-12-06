"""Xuất mô hình đã train sang ONNX để chạy trên CPU, và kiểm tra điểm khớp với bản PyTorch.

    python -m src.model.export_onnx --name finetune
"""
import argparse
import sys

import numpy as np
import onnxruntime as ort
import torch

from src.detector import ONNX_PATH
from src.model.train import MODEL_DIR, VAL_TRANSFORM, build_model, load_split


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # Windows: in tiếng Việt qua ống dẫn hỏng nếu để cp1252
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", required=True)
    args = parser.parse_args()

    model = build_model()
    model.load_state_dict(torch.load(MODEL_DIR / f"detector_{args.name}_best.pt", map_location="cpu"))
    model.eval()
    sample = torch.randn(4, 3, 224, 224, generator=torch.Generator().manual_seed(0))
    torch.onnx.export(model, sample, str(ONNX_PATH), input_names=["image"], output_names=["logit"],
                      dynamic_axes={"image": {0: "batch"}, "logit": {0: "batch"}}, opset_version=17)

    session = ort.InferenceSession(str(ONNX_PATH), providers=["CPUExecutionProvider"])
    # so trên ảnh thật: nhiễu ngẫu nhiên cho logit cực lớn (tới -125) nên sai số tuyệt đối không có nghĩa
    data = load_split("Validation", VAL_TRANSFORM)
    images = torch.stack([data[i][0] for i in range(0, len(data), len(data) // 64)])
    with torch.no_grad():
        expected = model(images).numpy()
    difference = float(np.abs(session.run(None, {"image": images.numpy()})[0] - expected).max())
    assert difference < 1e-3, f"ONNX lệch PyTorch {difference}"
    print(f"đã xuất {ONNX_PATH}; lệch logit lớn nhất so với PyTorch trên {len(images)} ảnh validation: {difference:.2e}")


if __name__ == "__main__":
    main()
