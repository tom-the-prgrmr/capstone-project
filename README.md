# Cuộc gọi của sếp là giả — phát hiện deepfake trong video call

Đồ án cuối khóa AI Engineer. Hệ thống theo dõi hình ảnh của một cuộc gọi video và cảnh báo khi khuôn mặt người gọi có dấu hiệu bị làm giả, kèm heatmap chỉ vùng mặt đáng ngờ.

Bối cảnh: các vụ lừa đảo dùng deepfake giả làm lãnh đạo trong cuộc họp trực tuyến để yêu cầu nhân viên chuyển tiền.

## Hệ thống làm gì

1. Người dùng mở trang web cạnh cuộc gọi và chia sẻ tab cuộc gọi (Meet, Teams web, Zoom web), cả màn hình, hoặc webcam.
2. Mỗi giây trang gửi một khung hình lên API. API tìm từng khuôn mặt và chấm điểm giả.
3. Ít nhất 3 trong 5 khung hình gần nhất vượt ngưỡng thì trang báo đỏ và tô heatmap (Grad-CAM) lên khuôn mặt.
4. Hình ảnh không được lưu; log chỉ ghi thời điểm, điểm, quyết định và độ trễ.

5. Tiếng của cuộc gọi được cắt thành từng đoạn 10 giây, chuyển thành văn bản (OpenAI) và kiểm tra bằng từ khóa cùng LLM. Có yêu cầu chuyển tiền thì trang mở hộp thoại bắt buộc xác minh qua kênh thứ hai, bất kể điểm khuôn mặt. Tiếng và lời nói không được lưu, nhưng có đi qua máy chủ OpenAI.

Trạng thái từng bước ở [TIEN_DO.md](TIEN_DO.md).

## Kết quả hiện có

Đo trên tập validation đã loại ảnh trùng với tập train (31.723 ảnh):

| Mô hình | AUC | Bắt ảnh giả khi báo nhầm 1% |
|---|---|---|
| Baseline (EfficientNet-B0 đóng băng, chỉ học lớp cuối) | 0,866 | 25,8% |
| Fine-tune cả mạng | 0,995 | 90,5% |

Giới hạn đã đo được:

- Ảnh bị thu nhỏ còn 96 px và nén JPEG mức 30 (mô phỏng cuộc gọi chất lượng kém): AUC giảm còn 0,869, chỉ bắt được 25,5% ảnh giả.
- Khi tìm mặt rồi cắt lại như lúc chạy thật: tỷ lệ báo nhầm tăng từ 1,0% lên 6,6%.
- Tập test chưa được dùng; các số trên đều là số validation.

Số liệu đầy đủ, phân tích ca sai và các rủi ro ở [TIEN_DO.md](TIEN_DO.md).

## Công nghệ

| Phần | Lựa chọn |
|---|---|
| Dữ liệu | Bộ Kaggle "Deepfake and Real Images" (nguồn gốc OpenForensics, CC BY 4.0): 190.335 ảnh mặt 256×256 |
| Mô hình | EfficientNet-B0 (PyTorch, torchvision), xuất ONNX, chạy bằng ONNX Runtime trên CPU |
| Tìm mặt | YuNet của OpenCV |
| Giải thích | Grad-CAM tự viết bằng hook của PyTorch |
| API | FastAPI |
| Web | React, TypeScript, Tailwind CSS (Vite) |

## Cài đặt

Cần Python 3.11 và Node.js. Lệnh dưới đây dành cho Windows; trên macOS thay `.venv\Scripts\activate` bằng `source .venv/bin/activate`.

```bash
git clone https://github.com/tom-the-prgrmr/capstone-project.git
cd capstone-project

python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

cd web
npm install
cd ..
```

Để train bằng GPU, cài `torch` và `torchvision` bản CUDA từ https://download.pytorch.org/whl/cu121 (xem dòng đầu của [requirements.txt](requirements.txt)).

Repo không chứa dữ liệu và file mô hình, nên cần chuẩn bị thêm hai thứ:

**Dữ liệu.** Tải bộ [Deepfake and Real Images](https://www.kaggle.com/datasets/manjilkarki/deepfake-and-real-images) và giải nén sao cho có đường dẫn:

```
data/raw/deepfake_real_images/Dataset/Train
data/raw/deepfake_real_images/Dataset/Validation
data/raw/deepfake_real_images/Dataset/Test
```

**Mô hình tìm mặt.** Tải `face_detection_yunet_2023mar.onnx` từ [OpenCV Zoo](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet) và đặt vào thư mục `models/`.

## Cách sử dụng

Mọi lệnh chạy từ thư mục gốc của repo.

### 1. Train và xuất mô hình

```bash
# Train (fine-tune cả mạng, 20.000 ảnh, 5 vòng; khoảng 21 phút trên GTX 1650)
python src/model/train.py --mode finetune

# Chấm trên validation và lưu ngưỡng cảnh báo vào models/detector.json
python -m src.model.evaluate --name finetune --split Validation --save-threshold

# Xuất sang ONNX để API dùng (models/detector.onnx)
python -m src.model.export_onnx --name finetune
```

Train bị ngắt giữa chừng thì chạy lại với `--resume`. Baseline để so sánh: `--mode frozen`.

### 2. Chạy ứng dụng

```bash
cd web
npm run build
cd ..
uvicorn src.api:app
```

Mở http://127.0.0.1:8000 bằng Chrome hoặc Edge. Ứng dụng có ba trang:

- **Cuộc gọi**: bấm chia sẻ tab cuộc gọi, màn hình hoặc webcam, hoặc chọn một file video trên máy để phát. Trang hiện điểm, khung mặt và cảnh báo.
- **Đánh giá**: bảng kết quả các lần train và chấm điểm.
- **Giám sát**: số khung hình đã xử lý, tỷ lệ vượt ngưỡng, độ trễ, phân bố điểm.

Chạy bằng Docker (cần có sẵn thư mục `models/` trước khi build; ảnh nặng khoảng 2,8 GB):

```bash
docker build -t deepfake-call .
docker run -p 8000:8000 --env-file .env deepfake-call
```

Khi phát triển giao diện, chạy API bằng lệnh `uvicorn` như trên và mở thêm một cửa sổ lệnh chạy `npm run dev` trong thư mục `web/`; các request `/api` được chuyển tiếp tới API. Cấu hình ở [web/.env.example](web/.env.example).

### 3. Các thí nghiệm khác

```bash
python src/data/stats.py                # thống kê dữ liệu
python src/data/find_duplicates.py      # tìm ảnh trùng giữa các tập
python -m src.model.evaluate --name finetune --split Validation --degrade 96,30   # ảnh thu nhỏ và nén JPEG
python -m src.model.evaluate --name finetune --split Validation --recrop          # tìm mặt rồi cắt lại
python -m src.eval.error_analysis --name finetune                                 # phân tích ca sai
python -m src.eval.skin_tone                                                      # báo nhầm theo nhóm màu da
python -m src.model.quantize                                                      # bản 8 bit: AUC và độ trễ trước/sau
```

Kết quả ghi vào thư mục `results/`, mỗi thí nghiệm một dòng JSON.

### 4. Kiểm tra

```bash
pytest
cd web && npm run lint
```

## Cấu trúc thư mục

```
src/data/      thống kê dữ liệu, kiểm tra ảnh trùng
src/model/     train, đánh giá, Grad-CAM, xuất ONNX
src/eval/      phân tích ca sai
src/detector.py   tìm mặt và chấm điểm khi chạy thật
src/api.py     API và phục vụ web đã build
web/           giao diện React
tests/         test Python
results/       kết quả thí nghiệm
```

## Lưu ý khi dùng

Đây là đồ án học tập, không phải công cụ bảo mật. Mô hình có thể bỏ sót deepfake, nhất là khi hình ảnh cuộc gọi bị nén mạnh hoặc gặp loại deepfake chưa có trong dữ liệu train, và cũng có thể báo nhầm người thật. Cảnh báo chỉ là một tín hiệu để người dùng xác minh lại qua kênh khác, không phải kết luận.

## Nguồn dữ liệu

OpenForensics (Le và cộng sự), giấy phép CC BY 4.0, DOI [10.5281/zenodo.5528418](https://doi.org/10.5281/zenodo.5528418).
