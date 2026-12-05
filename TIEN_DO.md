# Kế hoạch và tiến độ dự án

**Đề tài:** "Cuộc gọi của sếp là giả" — phát hiện deepfake trong video call nội bộ. Hệ thống theo dõi hình và lời nói của người gọi, cảnh báo khi khuôn mặt có dấu hiệu bị làm giả (kèm heatmap), và bắt buộc xác minh qua kênh thứ hai khi người gọi yêu cầu chuyển tiền.

**Mảng đã học:** Computer Vision, NLP/LLM, Explainable AI và Responsible AI.

Trạng thái: ⬜ chưa làm · 🔄 đang làm · ✅ xong · ❌ không làm được · ✂️ cắt (đưa vào kế hoạch tiếp theo)

## Sản phẩm cuối cùng làm gì

1. Người dùng mở trang web cạnh cuộc gọi, bấm chia sẻ tab cuộc gọi (Meet, Teams web, Zoom web) hoặc cả màn hình.
2. Trang gửi lên API mỗi giây một khung hình; API tìm từng khuôn mặt, chấm điểm giả, gộp điểm 5 khung hình gần nhất.
3. Điểm vượt ngưỡng → cảnh báo đỏ kèm heatmap chỉ vùng mặt đáng ngờ.
4. Tiếng của cuộc gọi được chuyển thành văn bản theo đoạn 10 giây và kiểm tra kịch bản lừa đảo ("chuyển gấp", "giữ bí mật").
5. Lời nói có yêu cầu chuyển tiền → bắt buộc xác minh qua kênh thứ hai, bất kể điểm khuôn mặt.

## Các lựa chọn đã chốt

| Phần | Lựa chọn |
|---|---|
| Dữ liệu train | Bộ Kaggle "Deepfake and Real Images" (nguồn gốc OpenForensics): 190.335 ảnh mặt 256×256, cân bằng thật/giả, chia sẵn train/validation/test |
| Dữ liệu test khác nguồn | Một bộ video: Celeb-DF hoặc FaceForensics++ (đơn xin chính thức) hoặc DFDC từ trang của Meta. Nếu không bộ nào kịp: clip tự quay, ghi rõ chỉ là minh họa |
| Mô hình | EfficientNet-B0 (torchvision), đầu ra là xác suất ảnh giả |
| Tìm mặt khi chạy thật | YuNet có sẵn trong OpenCV; chấm từng mặt nếu khung hình có nhiều người |
| Ngưỡng cảnh báo | Chọn trên tập validation sao cho báo nhầm 1% ảnh thật; không chỉnh trên tập test |
| Heatmap | Grad-CAM tự viết bằng hook của PyTorch, chỉ tính khi có cảnh báo |
| Giọng nói → văn bản | API chuyển giọng nói của OpenAI |
| Kịch bản lừa đảo | Baseline từ khóa so với LLM (gpt-4o-mini); khoảng 300 câu thoại tự sinh, ghi rõ là giả lập |
| Màu da | Ước lượng tự động từ điểm ảnh vùng da (chỉ số ITA), chia 3 nhóm; mức tham khảo |
| Phục vụ | ONNX Runtime trên CPU; FastAPI; web React + TypeScript + Tailwind CSS (Vite, React Router), FastAPI phục vụ bản build |
| Hệ điều hành | Windows và macOS, trình duyệt Chrome/Edge. Không có tiếng thì chỉ kiểm tra hình và báo rõ trên giao diện |

## Cấu trúc repo

```
src/data/      thống kê dữ liệu, kiểm tra trùng lặp
src/model/     train, đánh giá (validation/test, ảnh nén, cắt lại), Grad-CAM, xuất ONNX
src/scam/      sinh câu thoại, từ khóa, LLM
src/eval/      phân tích lỗi (error_analysis.py), màu da
src/api.py     /api/frame, /api/audio, /api/stats, /api/results
web/           React + TypeScript + Tailwind CSS (Vite), giao diện liquid glass
  .env.example, vite.config.ts   cấu hình (địa chỉ API, proxy khi phát triển)
  src/routes.tsx                 khai báo các trang; router và thanh điều hướng cùng đọc
  src/config.ts                  cấu hình chạy (khoảng gửi khung hình, cửa sổ điểm...)
  src/pages/                     mỗi trang một file, chỉ ghép component
  src/components/ui/             component dùng chung: Button, GlassCard, StatTile, DataTable, LoadState, icons
  src/components/layout/         AppLayout, PageHeader
  src/components/call/           CallControls, CallStage, CallStatusBanner, CallReadings
  src/components/monitoring/     ScoreHistogram
  src/hooks/                     useCallCheck (lấy hình, gửi chấm điểm, trạng thái cảnh báo), useFetch
  src/lib/, src/types/           gọi API, định dạng số, vẽ khung mặt; kiểu dữ liệu
tests/
results/       mỗi thí nghiệm một dòng JSON
```

## Thứ tự làm

Làm một lát cắt chạy được từ đầu đến cuối trước (bước 1 → 2 → 3), rồi mới đào sâu từng phần (bước 4 → 7). Như vậy lúc nào cũng có bản demo chạy được, và nếu thiếu thời gian thì chỉ mất phần đào sâu.

## Bước 1 — Dữ liệu
- ✅ Chốt đề tài và phạm vi
- ✅ Dựng môi trường, cài gói
- ✅ Tải và thống kê bộ "Deepfake and Real Images" (`src/data/stats.py` → `data/processed/stats.json`): train 140.002 / validation 39.428 / test 10.905, không có ảnh hỏng trong mẫu kiểm tra
- ❌ Tải DFDC qua Kaggle: cuộc thi đã đóng, không chấp nhận được điều khoản
- ✅ Kiểm tra ảnh trùng giữa các tập (`src/data/find_duplicates.py` → `data/processed/duplicates.json`): 7.705 trên 39.428 ảnh validation (19,5%) trùng với ảnh train; tập test có 191 ảnh trùng (50 với train, 141 với validation). Kiểm tra mẫu 300 cặp: 98% gần như giống hệt từng điểm ảnh, không cặp nào khác nhãn. Các ảnh này bị loại khỏi validation và test khi chấm điểm.
  - Ghi nhận thêm: trong tập train có 16.498 ảnh có bản sao, và 423 nhóm ảnh giống nhau nhưng mang cả nhãn thật lẫn giả (nhãn nhiễu hoặc ảnh giả gần như không đổi so với ảnh gốc). Chưa xử lý.
- ✅ Xác nhận giấy phép gốc: OpenForensics trên Zenodo (DOI 10.5281/zenodo.5528418) là CC BY 4.0, truy cập mở; được dùng, cần ghi nguồn
- ⬜ Xin một bộ video cho test khác nguồn (việc của người dùng)

## Bước 2 — Mô hình phát hiện mặt giả (thí nghiệm có kiểm soát)
Cùng dữ liệu, cùng seed, mỗi lần đổi một biến; kết quả ghi vào `results/detector.jsonl`.
- ✅ Script train (`src/model/train.py`): lưu điểm khôi phục sau mỗi vòng học, chạy tiếp bằng `--resume`; đã chạy thử trên mẫu nhỏ, có test cho cách tính metric. Mỗi lần train ghi log có giờ vào `results/train_logs/`, kèm nhiệt độ GPU, và tự tạm nghỉ nếu GPU lên 85°C
- ✅ Baseline: thân mạng đóng băng, chỉ học lớp cuối (20.000 ảnh, 5 vòng) — train 8 phút
- ✅ Fine-tune cả mạng (cùng 20.000 ảnh, cùng seed) — train 21 phút, tốt nhất ở vòng 4, vòng 5 bắt đầu giảm; GPU cao nhất 71°C
- ✅ So hai lần chạy trên toàn bộ validation đã loại ảnh trùng (31.723 ảnh, `src/model/evaluate.py` → `results/detector_eval.jsonl`), AUC / tỷ lệ bắt ảnh giả khi báo nhầm 1%:
  - Baseline 0,866 / 25,8%
  - Fine-tune 0,995 / 90,5%
- 🔄 Quyết định có train lại trên toàn bộ 140.002 ảnh hay không: chưa train; chờ kết quả trên ảnh nén ở bước 4 (mỗi lần train toàn bộ mất khoảng 2,5 giờ)
- ✅ Chọn ngưỡng cảnh báo trên validation: 0,814 cho mô hình fine-tune (`models/detector.json`)

Tập test chưa dùng ở bước này; nó chỉ chạy một lần ở cuối bước 4.

## Bước 3 — Lát cắt chạy được từ đầu đến cuối
- ✅ Xuất ONNX (`src/model/export_onnx.py`): lệch logit lớn nhất so với PyTorch 9e-5 trên 65 ảnh validation
- ✅ Tìm mặt và chấm điểm khi chạy thật (`src/detector.py`): cắt hình vuông cạnh 2 × chiều cao khung mặt, tỷ lệ đo từ 600 ảnh train; khoảng 9 ms mỗi ảnh trên CPU
- ✅ FastAPI `/api/frame` (`src/api.py`): ảnh → tìm mặt → điểm từng mặt; có test (`tests/test_api.py`)
- 🔄 Trang Cuộc gọi (`web/src/pages/CallPage.tsx`): chia sẻ tab hoặc màn hình, webcam, phát clip; gửi 1 khung hình mỗi giây, hiện điểm, khung mặt và cảnh báo. Đã thử bản React trên trình duyệt bằng nút phát clip với hai clip dựng từ ảnh validation: clip toàn mặt giả báo đỏ suốt 16 giây, clip toàn mặt thật không báo lần nào (điểm trung bình cao nhất 0,42, tức có vài khung hình lẻ bị chấm cao nhưng cửa sổ 5 khung hình giữ lại). Chưa thử webcam và chia sẻ cuộc gọi, vì cần người và cuộc gọi thật
- ⬜ Thử với một cuộc gọi thật; đo tỷ lệ báo nhầm trên khung hình của người thật qua webcam (cần người dùng)
- Phát hiện khi thử cả luồng trên 1.269 ảnh validation: chấm thẳng cả ảnh thì AUC 0,994, báo nhầm 1,2%, bắt 91,7%; qua bước tìm mặt rồi cắt lại thì AUC 0,964, báo nhầm 5,3%, bắt 84,1%. Mô hình nhạy với cách cắt khung quanh mặt → đưa vào bước 4 (augmentation cắt lệch và đổi tỷ lệ).

## Bước 4 — Giải thích, phân tích lỗi và cải tiến
- ✅ Grad-CAM (`src/model/gradcam.py`): `/api/frame` trả thêm heatmap 7×7 cho mặt vượt ngưỡng, trang Cuộc gọi tô heatmap khi đang cảnh báo. Có test cho API; đã xem trên trình duyệt với clip dựng từ ảnh giả của validation: heatmap hiện đúng trên khung mặt. Khung hình có heatmap mất 460–850 ms (so với khoảng 9 ms khi chỉ chấm điểm), đo lúc máy đang train nên CPU bị chia sẻ; cần đo lại khi máy rảnh
- ✅ Đo trên validation bị thu nhỏ và nén JPEG để mô phỏng Zoom/Meet/Teams, và trên ảnh được tìm mặt rồi cắt lại như khi chạy thật (`src/model/evaluate.py --degrade CẠNH,CHẤT_LƯỢNG --recrop` → `results/detector_eval.jsonl`). Mô hình fine-tune, 31.723 ảnh, ngưỡng 0,814 giữ nguyên:

  | Điều kiện | AUC | Bắt ảnh giả khi báo nhầm 1% | Báo nhầm tại ngưỡng | Bắt ảnh giả tại ngưỡng |
  |---|---|---|---|---|
  | Bản gốc | 0,995 | 90,5% | 1,0% | 90,5% |
  | Thu nhỏ 160 px, JPEG 60 | 0,980 | 74,0% | 0,4% | 63,2% |
  | Thu nhỏ 96 px, JPEG 30 | 0,869 | 25,5% | 0,8% | 24,0% |
  | Tìm mặt rồi cắt lại | 0,949 | không tính được | 6,6% | 80,3% |
  | Thu nhỏ 96 px, JPEG 30 + cắt lại | 0,786 | 12,4% | 3,1% | 23,9% |

  Nén nặng làm mô hình gần như không bắt được ảnh giả; cắt lại làm báo nhầm tăng hơn 6 lần. Ở dòng "cắt lại", hơn 1% ảnh thật bị chấm đúng 1,0 nên không đặt được ngưỡng báo nhầm 1%.
- ✅ Phân tích ca sai trên validation (`src/eval/error_analysis.py` → `results/error_analysis.json`): mô hình fine-tune, ngưỡng 0,814, toàn tập báo nhầm 1,0%, bỏ sót 9,5%. Mỗi thuộc tính chia 4 nhóm ảnh đều nhau, từ thấp đến cao (báo nhầm / bỏ sót):

  | Thuộc tính | Nhóm 1 (thấp nhất) | Nhóm 2 | Nhóm 3 | Nhóm 4 (cao nhất) |
  |---|---|---|---|---|
  | Độ nét | 0,4% / 24,0% | 0,8% / 5,8% | 1,5% / 5,2% | 1,9% / 7,3% |
  | Cỡ mặt so với ảnh | 0,4% / 18,8% | 0,6% / 11,6% | 2,1% / 9,7% | 5,8% / 4,7% |
  | Độ sáng | 0,7% / 9,0% | 0,8% / 7,6% | 1,3% / 8,4% | 1,2% / 12,7% |
  | Độ nghiêng mặt | 1,1% / 8,6% | 0,7% / 7,9% | 1,0% / 8,9% | 1,3% / 10,6% |

  - Ảnh mờ là chỗ yếu nhất: nhóm mờ nhất bỏ sót 24% ảnh giả, gấp 4 lần các nhóm còn lại. Khớp với kết quả trên ảnh nén.
  - Cỡ mặt lệch theo nhãn ngay trong dữ liệu: nhóm mặt nhỏ nhất có 6.106 ảnh thật và 1.713 ảnh giả, nhóm mặt to nhất có 552 ảnh thật và 7.267 ảnh giả. Mô hình có dấu hiệu dựa vào cỡ mặt: mặt càng to càng dễ bị báo giả (báo nhầm 0,4% → 5,8%), mặt càng nhỏ càng dễ lọt (bỏ sót 4,7% → 18,8%). Đây là lời giải thích hợp lý cho việc báo nhầm tăng khi cắt lại khung mặt, chưa kiểm chứng riêng.
  - Độ sáng và độ nghiêng ảnh hưởng ít. 448 ảnh YuNet không tìm thấy mặt (50 thật, 398 giả): bỏ sót 29,6%.
- ⬜ Cải tiến: train lại với augmentation nén JPEG, giảm độ phân giải, cắt lệch và đổi tỷ lệ khung mặt; so trước/sau trên tập validation
- ⬜ Chạy tập test một lần cho cả ba mô hình (baseline, fine-tune, fine-tune + augmentation), bản gốc và bản nén → số liệu cuối
- ⬜ Đo trên bộ video khác nguồn, theo khung hình và theo cả cuộc gọi

## Bước 5 — Kịch bản lừa đảo (NLP/LLM)
- ⬜ Sinh khoảng 300 câu thoại (lừa đảo và họp bình thường), chia dev/test
- ⬜ Baseline từ khóa
- ⬜ LLM phân loại; so F1, tỷ lệ bắt và báo nhầm với baseline → `results/scam.jsonl`
- ⬜ `/api/audio`: đoạn tiếng → văn bản → nhãn
- ⬜ Quy tắc xác minh kênh thứ hai khi có yêu cầu chuyển tiền, có test; hộp thoại trên trang Cuộc gọi

## Bước 6 — Responsible AI và vận hành
- ⬜ So tỷ lệ báo nhầm giữa 3 nhóm màu da trên ảnh thật của tập test → `results/fairness.json`
- ⬜ Cảnh báo không tự ngắt cuộc gọi; người dùng đánh dấu được "cảnh báo sai"
- 🔄 Không lưu hình và tiếng; log chỉ ghi thời điểm, điểm, quyết định, độ trễ: phần hình đã làm trong `/api/frame` (`logs/requests.jsonl`); phần tiếng chờ bước 5
- ⬜ Quantization: đo latency và AUC trước/sau trên CPU
- ⬜ Ước tính chi phí mỗi phút cuộc gọi và mỗi tháng (API giọng nói, LLM, máy chủ)
- ✅ Giao diện liquid glass cho cả ba trang (sáng và tối, có nền đặc thay thế khi người dùng tắt hiệu ứng trong suốt); đã chụp kiểm tra ở cỡ máy tính và điện thoại
- ✅ Trang Đánh giá (bảng thí nghiệm, đọc `/api/results`) và trang Giám sát (số khung hình, tỷ lệ vượt ngưỡng, độ trễ, biểu đồ phân bố điểm, đọc `/api/stats` từ log); đã thử trên trình duyệt
- ⬜ Dockerfile

## Bước 7 — Nộp bài
- ⬜ README chạy lại từ đầu
- ⬜ Sơ đồ kiến trúc + luồng end-to-end
- ⬜ Tài liệu 8 mục
- ⬜ Slide HTML
- ⬜ Video demo

## Rủi ro đã biết

| Rủi ro | Cách xử lý |
|---|---|
| Mô hình tụt mạnh khi gặp loại deepfake chưa thấy lúc train | Đo và trình bày như một phát hiện chính; quy tắc kênh thứ hai không phụ thuộc mô hình |
| Ảnh train được cắt mặt theo cách của tác giả bộ dữ liệu, khác cách YuNet cắt khi chạy thật | Bước 3 đo báo nhầm trên khung hình cuộc gọi thật; chỉnh lề cắt nếu lệch |
| Bộ train là ảnh tĩnh, không có bộ video nào kịp về | Dùng clip tự quay, ghi rõ phần đo theo cuộc gọi chỉ là minh họa |
| Tập chia sẵn có thể lọt ảnh trùng giữa train và test | Bước 1 kiểm tra bằng mã băm ảnh |
| GTX 1650 chỉ có 4 GB | Đã đo: fine-tune batch 32 dùng khoảng 3 GB, 20.000 ảnh mất khoảng 17 phút, 140.002 ảnh khoảng 2 giờ. Chế độ nửa độ chính xác cho ra NaN trên GPU này nên tắt mặc định |

## Thứ tự cắt nếu thiếu thời gian
1. So báo nhầm theo màu da
2. Dockerfile
3. Chuyển giọng nói thành văn bản trực tiếp (demo kịch bản lừa đảo bằng cách dán văn bản)

## Kế hoạch tiếp theo (ngoài phạm vi)
- ✂️ Bot tự tham gia cuộc họp qua SDK của Zoom/Teams, để không phải bấm chia sẻ mỗi cuộc gọi
- ✂️ Phát hiện giọng nói nhân bản
- ✂️ Thử thách chủ động: yêu cầu người gọi quay nghiêng mặt hoặc che tay (ý riêng, mục 8)
