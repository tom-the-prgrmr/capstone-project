# Cuộc gọi của sếp là giả

Đồ án cuối khóa AI Engineer. Kẻ lừa đảo dùng deepfake giả làm lãnh đạo trong cuộc họp video để bảo nhân viên chuyển tiền. Hệ thống này xem hình và nghe tiếng của cuộc gọi, rồi cảnh báo.

## Hệ thống làm gì

1. Bạn mở trang web cạnh cuộc gọi và chia sẻ tab cuộc gọi (Meet, Teams, Zoom bản web).
2. Mỗi giây ba khung hình được chấm điểm. 4 trong 15 khung hình gần nhất (5 giây) bị nghi là giả thì trang báo đỏ, tô vùng mặt đáng ngờ.
3. Tiếng được chuyển thành văn bản theo thời gian thực, từng từ trong lúc nói (OpenAI Realtime, `gpt-live-transcribe`; không kết nối được thì cắt đoạn 5 giây). Có ai yêu cầu chuyển tiền thì câu đó được tô đỏ trong ô lời thoại và dòng trạng thái chuyển sang cảnh báo, dù khuôn mặt trông thật tới đâu.

Hình, tiếng và lời nói không được lưu. Tiếng có đi qua máy chủ OpenAI để chuyển thành văn bản.

**Trên điện thoại:** trình duyệt điện thoại không chia sẻ được màn hình của app khác, nên không kiểm tra được trong lúc gọi. Hãy quay màn hình cuộc gọi bằng tính năng có sẵn của máy, rồi bấm "Chọn video cuộc gọi đã quay" (hoặc trên Android, sau khi cài web thành app, chia sẻ video từ thư viện ảnh vào app). Cài thành app và chia sẻ video cần mở web qua HTTPS, ví dụ triển khai lên máy chủ có HTTPS hoặc dùng một đường hầm như `cloudflared tunnel --url http://localhost:8000`; qua `http://` trong mạng nội bộ thì vẫn chọn video được.

## Tài liệu

- [docs/bao_cao.md](docs/bao_cao.md): báo cáo 8 mục
- [docs/kien_truc.md](docs/kien_truc.md): sơ đồ kiến trúc và luồng xử lý
- [docs/slides.html](docs/slides.html): slide tóm tắt (tải về rồi mở bằng trình duyệt)
- [TIEN_DO.md](TIEN_DO.md): nhật ký từng bước và mọi số đo

## Kết quả chính

| Phần | Kết quả |
|---|---|
| Mô hình khuôn mặt, trên tập test | AUC 0,967 (baseline 0,832) |
| Ở ngưỡng đang dùng, trên tập test | Báo nhầm 1,2% khung hình thật, bắt 56,1% khung hình giả |
| Bắt yêu cầu chuyển tiền trong lời nói | 98,5%, hỏi thừa 2,4% (150 câu thoại giả lập) |
| Độ trễ | 21 ms mỗi khung hình trên CPU; chữ hiện trong lúc nói, cảnh báo lời nói khoảng 1–2 giây sau khi nói hết câu |
| Chi phí API | Khoảng 0,19 USD mỗi giờ gọi (ước tính) |

Điểm yếu đã biết:

- Hình bị nén nặng thì chỉ bắt được khoảng 23% khung hình giả.
- Mô hình bỏ sót mặt giả của người da tối nhiều hơn (54,6% so với 38,2% ở người da sáng).
- Chưa thử trên deepfake khác nguồn dữ liệu train và chưa thử trên cuộc gọi thật.

Đây là đồ án học tập, không phải công cụ bảo mật. Cảnh báo chỉ là tín hiệu để bạn xác minh lại, không phải kết luận.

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

Repo không chứa dữ liệu, mô hình và khóa API, nên cần chuẩn bị thêm:

- **Dữ liệu.** Tải bộ [Deepfake and Real Images](https://www.kaggle.com/datasets/manjilkarki/deepfake-and-real-images) và giải nén sao cho có `data/raw/deepfake_real_images/Dataset/` với ba thư mục `Train`, `Validation`, `Test`.
- **Mô hình tìm mặt.** Tải `face_detection_yunet_2023mar.onnx` từ [OpenCV Zoo](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet), đặt vào `models/`.
- **Khóa OpenAI.** Sao chép `.env.example` thành `.env` và điền `OPENAI_API_KEY`. Không có khóa thì ứng dụng vẫn chạy, chỉ không kiểm tra lời nói.
- **GPU (nếu train).** Cài `torch` và `torchvision` bản CUDA từ https://download.pytorch.org/whl/cu121.

## Cách dùng

Mọi lệnh chạy từ thư mục gốc.

### 1. Train và xuất mô hình

```bash
python src/data/find_duplicates.py      # tìm ảnh trùng giữa các tập, để loại khi chấm
python src/model/train.py --mode finetune --augment --name finetune_aug      # khoảng 24 phút trên GTX 1650
# ảnh ghép mặt kiểu Deep-Live-Cam (inswapper) và FaceFusion (hyperswap), cần mô hình trong models/swap/
python -m src.data.make_swaps --split Train --count 4000                     # lặp lại cho Validation và Test, --count 1000
python -m src.data.make_swaps --model hyperswap --seed 43 --split Train --count 4000
python src/model/train.py --mode finetune --augment --swap --init finetune_aug --epochs 3 --name finetune_swap
python src/model/train.py --mode finetune --augment --swap --hyperswap --init finetune_swap --epochs 3 --name finetune_hyperswap   # khoảng 20 phút
python -m src.model.evaluate --name finetune_hyperswap --split Validation --recrop --save-threshold   # chọn ngưỡng cảnh báo
python -m src.model.export_onnx --name finetune_hyperswap                    # xuất models/detector.onnx cho API
```

Mô hình đang phục vụ là `finetune_hyperswap` (ngưỡng 0,9797). Các thí nghiệm bên dưới vẫn ghi `finetune_aug`, bản trước đó, để khớp với số trong báo cáo.

Train bị ngắt thì chạy lại với `--resume`. Baseline để so sánh: `--mode frozen`.

### 2. Chạy ứng dụng

```bash
cd web
npm run build
cd ..
uvicorn src.api:app
```

Mở http://127.0.0.1:8000 bằng Chrome hoặc Edge. Có ba trang: **Cuộc gọi** (chia sẻ tab, webcam, hoặc phát một file video), **Đánh giá** (bảng kết quả thí nghiệm) và **Giám sát** (số liệu vận hành).

Hoặc chạy bằng Docker (cần có thư mục `models/` trước khi build; ảnh nặng khoảng 2,8 GB):

```bash
docker build -t deepfake-call .
docker run -p 8000:8000 --env-file .env deepfake-call
```

Khi sửa giao diện: chạy `uvicorn` như trên, rồi chạy `npm run dev` trong `web/`.

#### Thử bằng video mẫu

`data/samples/video-test.mp4` là một đoạn quay dọc 11 giây, khuôn mặt đã bị ghép. Dùng nó để thử mà không cần webcam hay cuộc gọi thật:

1. Chạy ứng dụng như trên, mở trang **Cuộc gọi**.
2. Bấm **Phát một clip** (trên điện thoại: **Chọn video cuộc gọi đã quay**), chọn `data/samples/video-test.mp4`.
3. Sau vài giây, khung mặt chuyển đỏ, hiện heatmap và dòng cảnh báo "khuôn mặt có thể bị làm giả".

Chạy mô hình `finetune_hyperswap` trên một khung hình mỗi nửa giây: điểm giả phần lớn từ 0,85 đến 0,998, 8 trên 23 khung vượt ngưỡng 0,9797. Khoảng giữa video có vài khung chỉ 0,22–0,49 (lúc mặt nghiêng), nên cảnh báo có thể đến chậm hơn đôi chút.

#### Deploy lên Hugging Face Spaces

Space dựng ảnh từ `Dockerfile` ngay trên máy của Hugging Face (gói CPU miễn phí là đủ). Lấy token có quyền ghi ở huggingface.co/settings/tokens, rồi chạy từ thư mục gốc (thay `TEN/deepfake-call` bằng tên Space của bạn):

```bash
hf auth login
hf repo create TEN/deepfake-call --repo-type space --space_sdk docker --private
hf upload TEN/deepfake-call deploy/hf_space_readme.md README.md --repo-type space
hf upload TEN/deepfake-call . . --repo-type space \
  --include Dockerfile .dockerignore requirements.txt "src/**" "results/**" "web/**" \
    models/detector.json models/detector.onnx models/face_detection_yunet_2023mar.onnx \
    models/detector_finetune_hyperswap_best.pt \
  --exclude "web/node_modules/**" "web/dist/**" "**/__pycache__/**"
```

- File `.pt` phải trùng tên mô hình đang phục vụ, ghi trong `models/detector.json`. Đổi mô hình thì đổi dòng đó.
- `OPENAI_API_KEY` thêm ở Settings → Variables and secrets của Space, dạng Secret. Không đưa `.env` lên.
- Để Space ở chế độ riêng tư: API không có đăng nhập, ai có link cũng tiêu được key OpenAI. Muốn mở trên điện thoại thì đăng nhập Hugging Face trên trình duyệt điện thoại.
- Log trang Giám sát nằm trong container, mất mỗi lần Space khởi động lại.

### 3. Chạy lại các thí nghiệm

```bash
python src/data/stats.py                                                          # thống kê dữ liệu
python -m src.model.evaluate --name finetune_aug --split Test                     # chấm trên test
python -m src.model.evaluate --name finetune_aug --split Validation --degrade 96,30   # ảnh thu nhỏ và nén JPEG
python -m src.eval.error_analysis --name finetune_aug                             # phân tích ca sai
python -m src.eval.skin_tone                                                      # sai số theo nhóm màu da
python -m src.model.quantize                                                      # thử nén mô hình xuống 8 bit
python -m src.scam.evaluate --split test                                          # từ khóa so với LLM (cần khóa OpenAI)
```

Kết quả ghi vào thư mục `results/`.

### 4. Kiểm tra

```bash
pytest
cd web && npm run lint
```

## Cấu trúc thư mục

```
src/data/         thống kê dữ liệu, tìm ảnh trùng
src/model/        train, đánh giá, Grad-CAM, xuất ONNX, nén 8 bit
src/eval/         phân tích ca sai, sai số theo màu da
src/scam/         sinh câu thoại, phân loại lời nói, đánh giá
src/detector.py   tìm mặt và chấm điểm khi chạy thật
src/api.py        API, phục vụ luôn web đã build
web/              giao diện React
tests/            test Python
results/          kết quả thí nghiệm
docs/             báo cáo, sơ đồ kiến trúc, slide
```

## Nguồn dữ liệu

OpenForensics (Le và cộng sự), giấy phép CC BY 4.0, DOI [10.5281/zenodo.5528418](https://doi.org/10.5281/zenodo.5528418).
