# Kế hoạch và tiến độ dự án

**Đề tài:** "Cuộc gọi của sếp là giả" — phát hiện deepfake trong video call nội bộ. Hệ thống theo dõi hình và lời nói của người gọi, cảnh báo khi khuôn mặt có dấu hiệu bị làm giả (kèm heatmap), và bắt buộc xác minh qua kênh thứ hai khi người gọi yêu cầu chuyển tiền.

**Mảng đã học:** Computer Vision, NLP/LLM, Explainable AI và Responsible AI.

Trạng thái: ⬜ chưa làm · 🔄 đang làm · ✅ xong · ❌ không làm được · ✂️ cắt (đưa vào kế hoạch tiếp theo)

## Sản phẩm cuối cùng làm gì

1. Người dùng mở trang web cạnh cuộc gọi, bấm chia sẻ tab cuộc gọi (Meet, Teams web, Zoom web) hoặc cả màn hình.
2. Trang gửi lên API mỗi giây một khung hình; API tìm từng khuôn mặt và chấm điểm giả.
3. Ít nhất 3 trong 5 khung hình gần nhất vượt ngưỡng → cảnh báo đỏ kèm heatmap chỉ vùng mặt đáng ngờ.
4. Tiếng của cuộc gọi được chuyển thành văn bản theo đoạn 10 giây và kiểm tra kịch bản lừa đảo ("chuyển gấp", "giữ bí mật").
5. Lời nói có yêu cầu chuyển tiền → bắt buộc xác minh qua kênh thứ hai, bất kể điểm khuôn mặt.

## Các lựa chọn đã chốt

| Phần | Lựa chọn |
|---|---|
| Dữ liệu train | Bộ Kaggle "Deepfake and Real Images" (nguồn gốc OpenForensics): 190.335 ảnh mặt 256×256, cân bằng thật/giả, chia sẵn train/validation/test |
| Dữ liệu test khác nguồn | Một bộ video: Celeb-DF hoặc FaceForensics++ (đơn xin chính thức) hoặc DFDC từ trang của Meta. Nếu không bộ nào kịp: clip tự quay, ghi rõ chỉ là minh họa |
| Mô hình | EfficientNet-B0 (torchvision), đầu ra là xác suất ảnh giả. Bản đang phục vụ: fine-tune + augmentation kiểu video call (`finetune_aug`) |
| Tìm mặt khi chạy thật | YuNet có sẵn trong OpenCV; chấm từng mặt nếu khung hình có nhiều người |
| Ngưỡng cảnh báo | Chọn trên tập validation đã tìm mặt rồi cắt lại như khi chạy thật, sao cho báo nhầm 1% ảnh thật; không chỉnh trên tập test. Cảnh báo khi ít nhất 3 trong 5 khung hình gần nhất vượt ngưỡng |
| Heatmap | Grad-CAM tự viết bằng hook của PyTorch, chỉ tính khi có cảnh báo |
| Giọng nói → văn bản | API chuyển giọng nói của OpenAI (`gpt-4o-mini-transcribe`), đoạn 10 giây |
| Kịch bản lừa đảo | Baseline từ khóa so với LLM (gpt-4o-mini); khoảng 300 câu thoại tự sinh, ghi rõ là giả lập |
| Màu da | Ước lượng tự động từ điểm ảnh vùng da (chỉ số ITA), chia 3 nhóm; mức tham khảo |
| Phục vụ | ONNX Runtime trên CPU; FastAPI; web React + TypeScript + Tailwind CSS (Vite, React Router), FastAPI phục vụ bản build |
| Hệ điều hành | Windows và macOS, trình duyệt Chrome/Edge. Không có tiếng thì chỉ kiểm tra hình và báo rõ trên giao diện |

## Cấu trúc repo

```
src/data/      thống kê dữ liệu, kiểm tra trùng lặp
src/model/     train, đánh giá (validation/test, ảnh nén, cắt lại), Grad-CAM, xuất ONNX, lượng tử hóa (quantize.py)
src/scam/      generate.py (sinh câu thoại), classify.py (từ khóa, LLM, quy tắc gộp), evaluate.py (so sánh)
src/eval/      phân tích lỗi (error_analysis.py), báo nhầm theo màu da (skin_tone.py)
src/api.py     /api/frame, /api/audio, /api/feedback, /api/stats, /api/results
Dockerfile     đóng gói API + web chạy CPU
web/           React + TypeScript + Tailwind CSS (Vite), giao diện liquid glass
  .env.example, vite.config.ts   cấu hình (địa chỉ API, proxy khi phát triển)
  src/routes.tsx                 khai báo các trang; router và thanh điều hướng cùng đọc
  src/config.ts                  cấu hình chạy (khoảng gửi khung hình, cửa sổ điểm...)
  src/pages/                     mỗi trang một file, chỉ ghép component
  src/components/ui/             component dùng chung: Button, GlassCard, StatTile, DataTable, LoadState, icons
  src/components/layout/         AppLayout, PageHeader
  src/components/call/           CallControls, CallStage, CallStatusBanner, CallReadings, CallTranscript, VerifyDialog
  src/components/monitoring/     ScoreHistogram
  src/hooks/                     useCallCheck (lấy hình và tiếng, gửi chấm điểm, trạng thái cảnh báo), useFetch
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
- 🔄 Quyết định có train lại trên toàn bộ 140.002 ảnh hay không: chưa train. Bước 4 đã có kết quả trên ảnh nén: nếu train thì nên train bản có augmentation (ước tính khoảng 2,75 giờ, suy từ 23,5 phút cho 20.000 ảnh). Chờ người dùng quyết định
- ✅ Chọn ngưỡng cảnh báo trên validation: 0,814 cho mô hình fine-tune. Đã thay ở bước 4 bằng mô hình và ngưỡng mới (`models/detector.json`)

Tập test chưa dùng ở bước này; nó chỉ chạy một lần ở cuối bước 4.

## Bước 3 — Lát cắt chạy được từ đầu đến cuối
- ✅ Xuất ONNX (`src/model/export_onnx.py`): lệch logit lớn nhất so với PyTorch 9e-5 trên 65 ảnh validation
- ✅ Tìm mặt và chấm điểm khi chạy thật (`src/detector.py`): cắt hình vuông cạnh 2 × chiều cao khung mặt, tỷ lệ đo từ 600 ảnh train; khoảng 9 ms mỗi ảnh trên CPU
- ✅ FastAPI `/api/frame` (`src/api.py`): ảnh → tìm mặt → điểm từng mặt; có test (`tests/test_api.py`)
- 🔄 Trang Cuộc gọi (`web/src/pages/CallPage.tsx`): chia sẻ tab hoặc màn hình, webcam, phát clip; gửi 1 khung hình mỗi giây, hiện điểm, khung mặt và cảnh báo (quy tắc cảnh báo đã đổi ở bước 4). Đã thử bản React trên trình duyệt bằng nút phát clip với hai clip dựng từ ảnh validation: clip toàn mặt giả báo đỏ suốt 16 giây, clip toàn mặt thật không báo lần nào (điểm trung bình cao nhất 0,42, tức có vài khung hình lẻ bị chấm cao nhưng cửa sổ 5 khung hình giữ lại). Chưa thử webcam và chia sẻ cuộc gọi, vì cần người và cuộc gọi thật
- ⬜ Thử với một cuộc gọi thật; đo tỷ lệ báo nhầm trên khung hình của người thật qua webcam (cần người dùng)
- Phát hiện khi thử cả luồng trên 1.269 ảnh validation: chấm thẳng cả ảnh thì AUC 0,994, báo nhầm 1,2%, bắt 91,7%; qua bước tìm mặt rồi cắt lại thì AUC 0,964, báo nhầm 5,3%, bắt 84,1%. Mô hình nhạy với cách cắt khung quanh mặt → đưa vào bước 4 (augmentation cắt lệch và đổi tỷ lệ).

## Bước 4 — Giải thích, phân tích lỗi và cải tiến
- ✅ Grad-CAM (`src/model/gradcam.py`): `/api/frame` trả thêm heatmap 7×7 cho mặt vượt ngưỡng, trang Cuộc gọi tô heatmap khi đang cảnh báo. Có test cho API; đã xem trên trình duyệt với clip dựng từ ảnh giả của validation: heatmap hiện đúng trên khung mặt. Khung hình có heatmap mất 460–850 ms khi đo lúc máy đang train; số đo lại khi máy rảnh ở mục đổi mô hình bên dưới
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
- ✅ Cải tiến: train lại với augmentation kiểu video call (`src/model/train.py --mode finetune --augment --name finetune_aug`): khung cắt lệch và to nhỏ 0,8–1,25 lần, một nửa số ảnh bị thu nhỏ còn 64–256 px rồi nén JPEG chất lượng 30–90. Cùng 20.000 ảnh, cùng seed với bản fine-tune.
  - Train 5 vòng mất 23,5 phút (bản fine-tune: 21 phút); GPU cao nhất 72°C, không lần nào phải tạm nghỉ.
  - Trên 5.000 ảnh validation sau mỗi vòng, tốt nhất ở vòng 4: AUC 0,9956, bắt 92,7% ảnh giả khi báo nhầm 1% (bản fine-tune: 0,9951 / 90,3%). Vòng 5 giảm còn 0,9945 / 89,7%.
  - Lần chạy đầu hỏng ngay dòng đầu tiên: Windows không in được tiếng Việt khi output đi qua ống dẫn (cp1252). Chạy lại với `PYTHONUTF8=1`.
  - So trước/sau trên toàn bộ validation (31.723 ảnh). Mỗi mô hình dùng ngưỡng riêng chọn trên bản gốc: fine-tune 0,814, fine-tune + augmentation 0,601. Mỗi ô: fine-tune → fine-tune + augmentation.

    | Điều kiện | AUC | Bắt ảnh giả khi báo nhầm 1% | Báo nhầm tại ngưỡng | Bắt ảnh giả tại ngưỡng |
    |---|---|---|---|---|
    | Bản gốc | 0,995 → 0,995 | 90,5% → 92,0% | 1,0% → 1,0% | 90,5% → 92,0% |
    | Thu nhỏ 160 px, JPEG 60 | 0,980 → 0,991 | 74,0% → 85,7% | 0,4% → 1,5% | 63,2% → 88,7% |
    | Thu nhỏ 96 px, JPEG 30 | 0,869 → 0,961 | 25,5% → 61,3% | 0,8% → 6,2% | 24,0% → 83,2% |
    | Tìm mặt rồi cắt lại | 0,949 → 0,982 | không tính được → 58,6% | 6,6% → 5,2% | 80,3% → 92,6% |
    | Thu nhỏ 96 px, JPEG 30 + cắt lại | 0,786 → 0,939 | 12,4% → 50,2% | 3,1% → 11,3% | 23,9% → 83,8% |

  - Augmentation làm mô hình phân biệt tốt hơn ở mọi điều kiện (AUC tăng, rõ nhất khi nén nặng) và không làm tụt trên bản gốc. Nhưng ngưỡng chọn trên bản gốc không giữ được mức báo nhầm 1% khi điều kiện đổi: 5,2% khi cắt lại, 11,3% khi nén nặng + cắt lại. Phần còn thiếu là cách chọn ngưỡng, không phải khả năng phân biệt.
- ✅ Chạy tập test một lần cho cả ba mô hình (`src/model/evaluate.py --split Test` → `results/detector_eval.jsonl`): 10.714 ảnh sau khi loại ảnh trùng, 49,7% là ảnh giả. Ngưỡng của từng mô hình giữ nguyên như đã chọn trên validation bản gốc (baseline 0,915, fine-tune 0,814, fine-tune + augmentation 0,601).

  | Mô hình | Điều kiện | AUC | Bắt ảnh giả khi báo nhầm 1% | Báo nhầm tại ngưỡng | Bắt ảnh giả tại ngưỡng |
  |---|---|---|---|---|---|
  | Baseline | Bản gốc | 0,832 | 24,5% | 1,2% | 25,8% |
  | Baseline | Thu nhỏ 96 px, JPEG 30 | 0,756 | 16,2% | 0,1% | 1,3% |
  | Baseline | Tìm mặt rồi cắt lại | 0,722 | 7,5% | 0,8% | 6,2% |
  | Fine-tune | Bản gốc | 0,955 | 49,0% | 10,4% | 87,0% |
  | Fine-tune | Thu nhỏ 96 px, JPEG 30 | 0,796 | 18,8% | 1,7% | 24,0% |
  | Fine-tune | Tìm mặt rồi cắt lại | 0,881 | 19,0% | 17,3% | 77,4% |
  | Fine-tune + augmentation | Bản gốc | 0,967 | 61,8% | 11,1% | 89,9% |
  | Fine-tune + augmentation | Thu nhỏ 96 px, JPEG 30 | 0,936 | 51,2% | 8,6% | 80,1% |
  | Fine-tune + augmentation | Tìm mặt rồi cắt lại | 0,954 | 53,4% | 15,9% | 91,2% |

  - Thứ tự ba mô hình giống trên validation: fine-tune + augmentation tốt nhất ở cả ba điều kiện, và gần như không tụt khi nén hoặc cắt lại (AUC 0,967 / 0,936 / 0,954), trong khi bản fine-tune tụt mạnh (0,955 / 0,796 / 0,881).
  - Tập test khó hơn validation rõ rệt dù cùng nguồn: trên bản gốc, AUC của hai bản fine-tune giảm từ 0,995 xuống 0,955–0,967, và báo nhầm tại ngưỡng tăng từ 1,0% lên 10–11%. Ngưỡng chọn trên validation không giữ được mức báo nhầm 1% trên test. Nguyên nhân chưa tìm hiểu; tỷ lệ ảnh giả của hai tập cũng khác nhau (validation 61,3%, test 49,7%).
  - Không chỉnh gì theo kết quả này: ngưỡng và lựa chọn mô hình vẫn chỉ dựa trên validation.
- ⬜ Đo trên bộ video khác nguồn, theo khung hình và theo cả cuộc gọi (chưa làm được: chưa có bộ video, xem bước 1)
- ✅ Đổi mô hình đang phục vụ sang bản fine-tune + augmentation và chọn ngưỡng trên validation đã cắt lại (`src/model/evaluate.py --name finetune_aug --split Validation --recrop --save-threshold`, rồi `src/model/export_onnx.py --name finetune_aug`):
  - Ngưỡng mới 0,9993 (cũ: 0,601 chọn trên bản gốc). ONNX lệch PyTorch nhiều nhất 1,3e-4 logit trên 65 ảnh validation.
  - Fine-tune + augmentation trên validation (31.723 ảnh), tại ngưỡng 0,601 → 0,9993:

    | Điều kiện | Báo nhầm | Bắt ảnh giả |
    |---|---|---|
    | Bản gốc | 1,0% → 0,08% | 92,0% → 61,5% |
    | Tìm mặt rồi cắt lại (giống khi chạy thật) | 5,2% → 1,0% | 92,6% → 58,6% |
    | Thu nhỏ 96 px, JPEG 30 | 6,2% → 0,03% | 83,2% → 23,1% |
    | Thu nhỏ 96 px, JPEG 30 + cắt lại | 11,3% → 0,06% | 83,8% → 23,7% |

  - Cái giá của báo nhầm 1%: trên từng khung hình, tỷ lệ bắt ảnh giả giảm từ 92,6% còn 58,6% (cắt lại), và còn khoảng 23% khi hình bị nén nặng. Điểm của mô hình dồn sát 0 và 1 nên ngưỡng phải lên tới 0,9993.
  - Đổi cách gộp khung hình trên trang Cuộc gọi: từ "trung bình 5 khung hình vượt ngưỡng" sang "ít nhất 3 trong 5 khung hình vượt ngưỡng" (`web/src/config.ts`: `alertFrames`). Lý do: với ngưỡng 0,9993, một khung hình điểm 0,98 đủ kéo trung bình xuống dưới ngưỡng; thử trên clip 16 khung hình toàn mặt giả thì cách trung bình không báo lần nào dù 9 khung hình vượt ngưỡng.
  - Thử lại trên trình duyệt với clip đó: có cảnh báo (4/5 khung hình vượt ngưỡng), heatmap hiện. 16 ảnh thật của validation đi qua cùng luồng: không ảnh nào vượt ngưỡng (cao nhất 0,88).
  - Độ trễ đo lại khi máy rảnh (gọi thẳng bộ chấm điểm, không qua mạng): khoảng 21 ms mỗi khung hình không có heatmap, khoảng 40 ms khi có heatmap; lần có heatmap đầu tiên mất 3,9 giây vì phải nạp bản PyTorch của mô hình.
  - Chưa chấm lại cả tập test với ngưỡng mới (tập test đã chạy một lần; chờ người dùng quyết định có chạy lại không). Tuy vậy cả tập test đã đi qua đường chạy thật ở bước 6 (đo màu da, YuNet + ONNX trên CPU): tại ngưỡng 0,9993 báo nhầm 1,2% và bắt 56,1% ảnh giả, sát với validation đã cắt lại (1,0% và 58,6%).
  - Ghi nhận khi thử: YuNet có lúc nhận nhầm vùng tóc thành khuôn mặt, và vùng đó bị chấm điểm giả 1,00.

## Bước 5 — Kịch bản lừa đảo (NLP/LLM)
- ✅ Sinh 300 câu thoại giả lập bằng gpt-4o-mini (`src/scam/generate.py` → `data/scam/utterances.jsonl`), chia đôi dev/test theo từng nhóm. Nhãn do nhóm kịch bản quyết định, không do mô hình tự gán:

  | Nhóm | Số câu | Lừa đảo | Yêu cầu chuyển tiền |
  |---|---|---|---|
  | Giả danh, ép chuyển tiền | 90 | có | có |
  | Giả danh, đòi OTP/mật khẩu/giữ kín, không nhắc chuyển tiền | 30 | có | không |
  | Yêu cầu chuyển tiền đúng quy trình | 40 | không | có |
  | Họp có nhắc tới tiền nhưng không ai yêu cầu chuyển | 60 | không | không |
  | Họp bình thường, không liên quan tới tiền | 80 | không | không |

  Giới hạn: đây không phải lời nói từ cuộc gọi thật, và câu thoại do chính họ mô hình sẽ phân loại nó viết ra, nên điểm của LLM trên bộ này lạc quan hơn thực tế.
- ✅ Baseline từ khóa (`src/scam/classify.py`: `classify_keywords`): hai danh sách từ, một cho yêu cầu chuyển tiền, một cho dấu hiệu ép buộc/giữ kín
- ✅ LLM phân loại (gpt-4o-mini, nhiệt độ 0) và so với baseline (`src/scam/evaluate.py` → `results/scam.jsonl`). Tập test, 150 câu (60 câu lừa đảo, 65 câu có yêu cầu chuyển tiền):

  | Cách | Nhãn | F1 | Tỷ lệ bắt | Báo nhầm |
  |---|---|---|---|---|
  | Từ khóa | Lừa đảo | 0,780 | 76,7% | 13,3% |
  | LLM | Lừa đảo | 0,957 | 93,3% | 1,1% |
  | Từ khóa | Yêu cầu chuyển tiền | 0,825 | 72,3% | 2,4% |
  | LLM | Yêu cầu chuyển tiền | 0,976 | 95,4% | 0,0% |
  | Gộp (hệ thống dùng) | Yêu cầu chuyển tiền | 0,977 | 98,5% | 2,4% |

  - Trên dev (150 câu): từ khóa F1 0,748 (lừa đảo) / 0,821 (chuyển tiền); LLM 0,983 / 1,000; gộp 0,992 cho chuyển tiền với tỷ lệ bắt 100%.
  - Từ khóa báo nhầm lừa đảo ở 13% câu bình thường, hầu hết do từ "gấp" trong ngữ cảnh công việc ("chi phí gấp", "gấp đôi"), và bỏ sót các câu nói vòng vo.
  - LLM bỏ sót 4 câu lừa đảo trên test, đều là câu ép chuyển tiền nói nhẹ nhàng, không có từ ép buộc rõ ràng. Cả 4 câu vẫn được nhận là yêu cầu chuyển tiền nên vẫn bị bắt xác minh.
  - LLM mất khoảng 25 giây cho 150 câu khi gọi 8 luồng song song (khoảng 1,3 giây mỗi câu).
- ✅ Quy tắc gộp của hệ thống (`decide`), chỉnh trên dev: yêu cầu chuyển tiền lấy hợp của từ khóa và LLM (bỏ sót tốn kém hơn hỏi thừa); dấu hiệu lừa đảo tin LLM, chỉ dùng từ khóa khi LLM lỗi. Trên test: bắt 64/65 yêu cầu chuyển tiền, hỏi thừa 2/85 câu không có yêu cầu
- ✅ `/api/audio` (`src/api.py`): đoạn tiếng → văn bản (OpenAI `gpt-4o-mini-transcribe`) → từ khóa + LLM → quyết định. Có test với OpenAI giả lập (`tests/test_scam.py`): chưa có khóa API trả 503, LLM lỗi thì từ khóa vẫn bắt được, im lặng không báo, file quá 2 MB bị từ chối, log không chứa lời nói.
  - Thử thật với 2 đoạn tiếng tạo bằng TTS của OpenAI: đoạn ép chuyển 200 triệu → lừa đảo, có yêu cầu chuyển tiền, bắt xác minh; đoạn họp bình thường → không báo gì. Độ trễ 2,3–2,7 giây mỗi đoạn (3 lần gọi), gồm cả chuyển giọng nói và LLM.
  - Bản chuyển giọng nói có lỗi nhỏ ("việc này" thành "dịp này", "chờ duyệt" thành "chờ dịp") nhưng không đổi kết quả phân loại. Mới thử trên giọng TTS, chưa thử giọng người thật, tiếng ồn, nhiều người nói.
- ✅ Quy tắc xác minh kênh thứ hai: mọi đoạn lời nói có yêu cầu chuyển tiền đều bắt xác minh, không phụ thuộc điểm khuôn mặt (`decide` trong `src/scam/classify.py`, có test). Trang Cuộc gọi ghi tiếng thành từng đoạn 10 giây (tiếng của tab được chia sẻ, hoặc của clip), gửi `/api/audio`, và mở hộp thoại xác minh (`web/src/components/call/VerifyDialog.tsx`) kèm lời vừa nghe được. Cuộc gọi không bị ngắt.
  - Đã thử trên trình duyệt bằng cách phát file tiếng lừa đảo: hộp thoại hiện sau khoảng 12 giây (10 giây ghi + xử lý).
  - Chưa thử với tiếng từ chia sẻ tab của một cuộc gọi thật (cần người dùng). Webcam chỉ lấy hình, không lấy tiếng.
  - Giao diện ghi rõ tiếng được gửi tới OpenAI để chuyển thành văn bản.
- ✅ Ô lời thoại dưới video, kiểu Teams (`web/src/components/call/CallTranscript.tsx`): mỗi đoạn 10 giây một dòng kèm giờ, đoạn có yêu cầu chuyển tiền tô đỏ; giữ 30 dòng gần nhất trong trình duyệt, không lưu. Không gọi thêm API (dùng văn bản `/api/audio` đã trả về). Đã thử trên trình duyệt với một file tiếng 2 đoạn: cả hai dòng hiện đúng, dòng thứ hai được tô đỏ và mở hộp thoại xác minh

## Bước 6 — Responsible AI và vận hành
- ✅ So tỷ lệ báo nhầm và bỏ sót giữa 3 nhóm màu da trên tập test (`src/eval/skin_tone.py` → `results/fairness.json`). Mô hình `finetune_aug`, ngưỡng 0,9993, mỗi ảnh đi đúng đường chạy thật (YuNet tìm mặt, cắt lại, ONNX trên CPU). 10.714 ảnh sau khi loại ảnh trùng; 360 ảnh thật và 153 ảnh giả không tìm thấy mặt đủ lớn nên không được chấm (khi chạy thật cũng vậy); còn 5.034 ảnh thật và 5.167 ảnh giả. Trong ngoặc là khoảng tin cậy 95%:

  | Nhóm (chỉ số ITA) | Ảnh thật | Báo nhầm | Ảnh giả | Bỏ sót |
  |---|---|---|---|---|
  | Sáng (ITA > 41) | 2.354 | 35 = 1,49% (1,07–2,06%) | 2.488 | 950 = 38,2% (36,3–40,1%) |
  | Trung bình (10 < ITA ≤ 41) | 981 | 13 = 1,33% (0,78–2,25%) | 1.157 | 487 = 42,1% (39,3–45,0%) |
  | Tối (ITA ≤ 10) | 1.699 | 11 = 0,65% (0,36–1,16%) | 1.522 | 831 = 54,6% (52,1–57,1%) |
  | Tất cả | 5.034 | 59 = 1,17% (0,91–1,51%) | 5.167 | 2.268 = 43,9% (42,5–45,3%) |

  - Phát hiện chính: mô hình bỏ sót ảnh giả của nhóm da tối nhiều hơn rõ rệt (54,6% so với 38,2% ở nhóm da sáng, hai khoảng tin cậy cách xa nhau). Nhóm da tối cũng bị báo nhầm ít hơn. Hai con số cùng một hướng: mô hình cho điểm thấp hơn với mặt tối, nên người có da tối (hoặc ngồi trong phòng tối) được bảo vệ kém hơn trước deepfake.
  - Chênh lệch báo nhầm (0,65% so với 1,49%) kém chắc chắn hơn vì mỗi nhóm chỉ có 11–35 ca.
  - Chưa xử lý chênh lệch này. Hướng xử lý: augmentation độ sáng khi train, hoặc ngưỡng riêng theo độ sáng của mặt (chọn trên validation). Quy tắc xác minh kênh thứ hai khi có yêu cầu chuyển tiền không phụ thuộc mô hình nên vẫn bảo vệ mọi nhóm như nhau.
  - Giới hạn: ITA đo từ điểm ảnh vùng má và mũi nên lẫn cả ánh sáng của bức ảnh (ảnh chụp tối bị xếp vào nhóm da tối), nên không tách được "da tối" với "ảnh tối"; không có nhãn màu da do người gán. Với ảnh giả, màu da là của khuôn mặt đã bị làm giả. Mức tham khảo.
- ✅ Cảnh báo không tự ngắt cuộc gọi (trang chỉ xem hình và nghe tiếng, không điều khiển cuộc gọi; dòng cảnh báo ghi rõ điều này); người dùng đánh dấu được "cảnh báo sai": nút nằm ngay trong dòng cảnh báo đỏ, bấm thì cảnh báo tắt, đếm lại từ đầu và vẫn tiếp tục kiểm tra. Máy chủ chỉ ghi điểm lúc đó vào log (`/api/feedback`, không ghi hình); trang Giám sát hiện số lần báo. Có test cho API. Đã thử trên trình duyệt với clip mặt giả: bấm nút thì dòng cảnh báo đổi thành "Đã ghi nhận cảnh báo sai", số lần báo trên máy chủ tăng 1, và khoảng 3 giây sau cảnh báo hiện lại vì clip vẫn là mặt giả
- ✅ Không lưu hình và tiếng; log chỉ ghi thời điểm, điểm, quyết định, độ trễ (`logs/requests.jsonl`): `/api/frame` ghi số mặt, điểm, độ trễ; `/api/audio` ghi quyết định và độ trễ, không ghi lời nói (có test). Lưu ý: tiếng và văn bản có đi qua máy chủ OpenAI để xử lý
- ✅ Quantization: đo latency và AUC trước/sau trên CPU (`src/model/quantize.py` → `results/quantization.json`). Lượng tử hóa tĩnh 8 bit của ONNX Runtime (QDQ, theo từng kênh), hiệu chỉnh trên 200 ảnh train; đo trên 5.000 ảnh validation (mẫu cố định, seed 42), độ trễ là một ảnh mỗi lần gọi, chỉ tính mô hình (không gồm tìm mặt):

  | Bản | Cỡ file | AUC | Bắt ảnh giả khi báo nhầm 1% | Độ trễ trung vị / 95% |
  |---|---|---|---|---|
  | 32 bit (đang phục vụ) | 16,0 MB | 0,996 | 92,7% | 4,5 / 4,9 ms |
  | 8 bit | 4,9 MB | 0,918 | 33,5% | 3,9 / 4,4 ms |

  - Kết luận: không dùng bản 8 bit. Nhanh hơn 0,6 ms mỗi ảnh (13%) trong khi tỷ lệ bắt ảnh giả mất gần hai phần ba; mô hình vốn chỉ chiếm khoảng 4,5 ms trong 21 ms của một khung hình nên độ trễ không phải điểm nghẽn. `models/detector.onnx` giữ nguyên bản 32 bit.
  - Chưa thử cách giảm mất mát (bỏ lượng tử hóa các lớp nhạy, hiệu chỉnh bằng nhiều ảnh hơn, train có lượng tử hóa).
- ✅ Ước tính chi phí mỗi phút cuộc gọi và mỗi tháng (API giọng nói, LLM, máy chủ). Đây là ước tính từ bảng giá công bố, chưa đối chiếu với hóa đơn thật:

  | Khoản | Cách tính | Mỗi phút cuộc gọi |
  |---|---|---|
  | Chuyển giọng nói (`gpt-4o-mini-transcribe`) | 0,003 USD mỗi phút tiếng | 0,0030 USD |
  | LLM phân loại (`gpt-4o-mini`) | 6 đoạn/phút × (207 token vào × 0,15 + 12 token ra × 0,60 USD mỗi triệu token) | 0,0002 USD |
  | Tổng API | | khoảng 0,0032 USD (0,19 USD mỗi giờ gọi) |

  - Số token đo thật trên 19 câu dev: trung bình 207 token vào (gồm cả lời nhắc hệ thống), 12 token ra mỗi đoạn. Hơn 90% chi phí API là chuyển giọng nói.
  - Mỗi tháng: giả định một người gọi 2 giờ mỗi ngày, 22 ngày làm việc (2.640 phút) → khoảng 8,5 USD mỗi người; 100 người khoảng 850 USD.
  - Máy chủ: chấm hình chạy CPU, khoảng 21 ms mỗi khung hình, mỗi cuộc gọi một khung hình mỗi giây, nên một nhân CPU về lý thuyết đủ cho vài chục cuộc gọi cùng lúc (chưa đo tải thật). Một máy ảo 2 nhân 4 GB (giả định 20–40 USD mỗi tháng, chưa tra giá nhà cung cấp cụ thể) là nhỏ so với tiền API khi có nhiều người dùng.
  - Cách giảm nếu cần: chỉ chuyển giọng nói khi có người nói (bỏ đoạn im lặng), hoặc chạy mô hình chuyển giọng nói tại chỗ.
- ✅ Giao diện liquid glass cho cả ba trang (sáng và tối, có nền đặc thay thế khi người dùng tắt hiệu ứng trong suốt); đã chụp kiểm tra ở cỡ máy tính và điện thoại
- ✅ Trang Đánh giá (bảng thí nghiệm, đọc `/api/results`) và trang Giám sát (số khung hình, tỷ lệ vượt ngưỡng, độ trễ, biểu đồ phân bố điểm, đọc `/api/stats` từ log); đã thử trên trình duyệt
- ✅ Dockerfile (`Dockerfile`, `.dockerignore`): build web bằng Node, chạy API bằng Python 3.11 với torch bản CPU, chép `models/` từ máy vào ảnh. Đã build và chạy thử container: ảnh nặng 2,76 GB; `/api/health`, trang web và `/api/results` trả về 200; `/api/frame` chấm được mặt (13–20 ms mỗi khung hình sau lần đầu 49 ms); khung hình vượt ngưỡng có heatmap (lần đầu mất 5,9 giây vì phải nạp torch); `/api/audio` trả 503 khi không truyền khóa API. Chưa thử `/api/audio` trong container với khóa thật, chưa thử trên máy khác

## Bước 7 — Nộp bài
- 🔄 README giới thiệu và cách sử dụng (`README.md`): đã viết và cập nhật kết quả tới hết bước 6; chưa chạy thử lại từ đầu trên một máy sạch
- ✅ Sơ đồ kiến trúc + luồng end-to-end (`docs/kien_truc.md`, sơ đồ Mermaid): sơ đồ toàn hệ thống, đường đi của một khung hình và một đoạn tiếng, cách xử lý khi một phần hỏng. Chưa xem sơ đồ hiển thị trên GitHub
- ✅ Tài liệu 8 mục (`docs/bao_cao.md`): đã viết lại cho ngắn gọn theo yêu cầu của người dùng, chi tiết để ở file này; số lấy từ `results/` và file này. Con số duy nhất từ bên ngoài là vụ Arup 25 triệu USD (đã đối chiếu với SCMP, Fortune, CFO Dive: 200 triệu đô la Hồng Kông, 15 lần chuyển; có dẫn nguồn trong báo cáo); chi phí xử lý hiện tại của doanh nghiệp là giả định, ghi rõ trong tài liệu
- ✅ Slide HTML (`docs/slides.html`): 11 slide, một file tự chứa, chuyển slide bằng phím mũi tên, có chế độ sáng và tối. Đã mở thử trên trình duyệt ở chiều rộng 914 px; chưa xem ở màn hình trình chiếu
- ⬜ Video demo 8–12 phút (việc của người dùng)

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
