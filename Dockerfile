# Đóng gói API + web để chạy trên CPU:
#   docker build -t deepfake-call .
#   docker run -p 8000:8000 --env-file .env deepfake-call
# Cần có sẵn thư mục models/ (train rồi chạy src.model.export_onnx) trước khi build, vì models/ không nằm trong git.
# Đưa lên Hugging Face Spaces: xem mục "Deploy lên Hugging Face Spaces" trong README.
FROM node:24-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

FROM python:3.11-slim
WORKDIR /app
# opencv-python cần hai thư viện hệ thống này
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
# torch bản CPU (chỉ dùng để tính heatmap khi có cảnh báo); cài trước để requirements.txt không kéo bản CUDA nặng vài GB
RUN pip install --no-cache-dir torch==2.5.1 torchvision==0.20.1 --index-url https://download.pytorch.org/whl/cpu \
    && pip install --no-cache-dir -r requirements.txt
COPY src/ src/
COPY results/ results/
# detector_*_best.pt: bản PyTorch của mô hình đang phục vụ, cần cho heatmap
COPY models/detector.json models/detector.onnx models/face_detection_yunet_2023mar.onnx models/detector_*_best.pt models/
COPY --from=web /web/dist web/dist
# Hugging Face Spaces chạy container bằng user id 1000, không phải root: phải cho ghi được thư mục log
RUN mkdir logs && chmod 777 logs
EXPOSE 8000
CMD ["uvicorn", "src.api:app", "--host", "0.0.0.0", "--port", "8000"]
