# Báo cáo đồ án: "Cuộc gọi của sếp là giả"

Hệ thống xem hình và nghe tiếng của một cuộc gọi video, rồi cảnh báo khi khuôn mặt có dấu hiệu bị làm giả hoặc khi người gọi yêu cầu chuyển tiền.

Kết quả ngắn gọn: phần nghe lời nói làm tốt (bắt 98,5% yêu cầu chuyển tiền trên bộ câu thoại giả lập). Phần nhìn khuôn mặt bắt được 77% khung hình giả trên validation khi báo nhầm 1%, nhưng chỉ 28–42% với ảnh ghép mặt trên test, nên tôi coi nó là tín hiệu phụ. Khi thử trong cuộc gọi thật, hệ thống bắt được cả khuôn mặt giả lẫn lời yêu cầu chuyển tiền; tôi chưa đo tỷ lệ bắt và báo nhầm trên nhiều cuộc gọi.

Số đo chi tiết của từng thí nghiệm nằm ở [TIEN_DO.md](../TIEN_DO.md), sơ đồ ở [kien_truc.md](kien_truc.md).

## 1. Bài toán

Dự án bắt đầu từ một vụ có thật. Tháng 1/2024, một nhân viên của Arup ở Hồng Kông nhận tin nhắn từ "giám đốc tài chính" về một giao dịch bí mật, và nghi là lừa đảo. Sau đó là một cuộc họp video có mặt sếp, và nhân viên hết nghi. Người này chuyển tiền 15 lần, tổng cộng khoảng 25 triệu USD (200 triệu đô la Hồng Kông), rồi hỏi lại trụ sở mới biết mọi người khác trong cuộc họp đều là giả ([SCMP](https://scmp.com/news/hong-kong/law-and-crime/article/3263151/uk-multinational-arup-confirmed-victim-hk200-million-deepfake-scam-used-digital-version-cfo-dupe), [Fortune](https://fortune.com/europe/2024/05/17/arup-deepfake-fraud-scam-victim-hong-kong-25-million-cfo/)).

Nhân viên đó đã nghi ngờ đúng; chính khuôn mặt trên màn hình làm họ bỏ qua nghi ngờ. Một cuộc gọi lại qua kênh khác trước khi chuyển tiền có thể đã chặn được. Vì vậy tôi muốn làm một công cụ nhắc người dùng dừng lại và xác minh ngay trong lúc gọi.

Người bị nhắm tới là kế toán, tài chính, trợ lý. Hiện họ chỉ dựa vào mắt, tai và quy trình duyệt chi, trong khi kẻ lừa đảo luôn ép làm gấp, đòi giữ kín và bảo bỏ qua quy trình. Tôi không có số liệu khảo sát của một công ty cụ thể.

Hai loại lỗi không đắt như nhau. Hỏi thừa một lần chỉ tốn vài phút gọi lại. Bỏ sót một lần có thể mất cả khoản tiền. Ngược lại, báo nhầm nhiều thì người dùng sẽ tắt công cụ. Vì vậy tôi đặt mức "đủ tốt" như sau:

| Tiêu chí | Mức đặt ra | Đạt được |
|---|---|---|
| Báo nhầm trên khung hình người thật | ≤ 1% | 1,0% trên validation (ngưỡng chọn trên chính tập này) |
| Bắt yêu cầu chuyển tiền trong lời nói | ≥ 95% | 98,5% |
| Hỏi thừa trên lời nói bình thường | ≤ 5% | 2,4% |
| Độ trễ khung hình | < 1 giây | 21 ms |
| Độ trễ lời nói | < 15 giây | khoảng 1–2 giây sau khi nói hết câu |

## 2. Dữ liệu

**Ảnh mặt.** Bộ "Deepfake and Real Images" trên Kaggle (gốc là OpenForensics, giấy phép CC BY 4.0): 190.335 ảnh 256×256, thật và giả cân bằng, chia sẵn train 140.002 / validation 39.428 / test 10.905.

Khi kiểm tra, tôi thấy 19,5% ảnh validation trùng với ảnh train. Để nguyên thì điểm số sẽ đẹp giả, nên tôi loại các ảnh này: validation còn 31.723 ảnh, test còn 10.714. Trong train còn 423 nhóm ảnh giống nhau nhưng khác nhãn, tôi chưa xử lý.

**Ảnh ghép mặt.** Bộ trên không có kiểu ghép mặt trực tiếp mà kẻ lừa đảo dùng trong cuộc gọi, nên tôi tự tạo thêm: lấy ảnh thật trong bộ, ghép mặt người khác vào bằng mô hình của Deep-Live-Cam (inswapper) và của FaceFusion (hyperswap). Mỗi kiểu có 4.000 cặp thật/ghép để train, 1.000 cặp validation và 1.000 cặp test.

Tôi train trên 20.000 ảnh gốc cộng các cặp ghép này, chọn mô hình và ngưỡng trên validation, và chỉ chạy test để báo cáo.

**Câu thoại lừa đảo.** Không có dữ liệu cuộc gọi lừa đảo thật, nên tôi dùng gpt-4o-mini sinh 300 câu tiếng Việt giả lập, thuộc 5 nhóm: ép chuyển tiền, đòi OTP hoặc mật khẩu, yêu cầu chuyển tiền đúng quy trình, họp có nhắc tới tiền, họp bình thường. Nhãn do nhóm quyết định, không do mô hình gán. Chia đôi dev/test.

**Rủi ro.**

- Quyền riêng tư: hệ thống không lưu hình, tiếng hay lời nói. Nhưng tiếng có đi qua máy chủ OpenAI.
- Thiên lệch: ảnh gốc chỉ từ một nguồn và mô hình mới học ba kiểu giả, nên có thể không nhận ra công cụ mới. Tôi chưa xin được bộ video deepfake độc lập để kiểm tra.
- Câu thoại do chính loại mô hình sẽ chấm nó viết ra, nên điểm của LLM cao hơn thực tế.

## 3. Giải pháp

Trang web mở cạnh cuộc gọi. Mỗi giây nó gửi ba khung hình; tiếng được gửi liên tục tới OpenAI để chuyển thành chữ theo từng từ. Có hai lớp bảo vệ, chạy độc lập, lớp nào thấy dấu hiệu cũng làm dòng trạng thái báo đỏ:

1. **Khuôn mặt:** 4 trong 15 khung hình gần nhất (5 giây) vượt ngưỡng thì báo đỏ, kèm heatmap.
2. **Lời nói:** có yêu cầu chuyển tiền thì báo đỏ, bắt xác minh qua kênh khác, dù khuôn mặt trông thật tới đâu.

| Thành phần | Cách làm | Vì sao |
|---|---|---|
| Tìm mặt | YuNet có sẵn | Bài toán đã giải tốt, chạy vài ms |
| Phát hiện mặt giả | Tự fine-tune EfficientNet-B0 | Mô hình nhỏ, chạy được trên CPU |
| Heatmap | Grad-CAM tự viết | Vài chục dòng, không cần thư viện |
| Tiếng → văn bản | API OpenAI | Không có GPU để tự chạy cho tiếng Việt |
| Phân loại lời nói | LLM qua API, cùng từ khóa | Không có dữ liệu thật để train riêng |

**Thí nghiệm có kiểm soát.** Ba lần train trên cùng 20.000 ảnh, cùng seed, mỗi lần đổi một thứ:

| Lần chạy | AUC | Bắt ảnh giả khi báo nhầm 1% |
|---|---|---|
| Baseline: chỉ học lớp cuối | 0,866 | 25,8% |
| Fine-tune cả mạng | 0,995 | 90,5% |
| Fine-tune + augmentation | 0,995 | 92,0% |

Bản đang chạy (`finetune_hyperswap`) train tiếp từ bản thứ ba, thêm ảnh ghép mặt (mục 5).

Với lời nói, baseline là hai danh sách từ khóa (kết quả ở mục 4).

## 4. Đánh giá và phân tích lỗi

**Khuôn mặt, ba lần train ở mục 3, trên test (AUC):**

| Mô hình | Ảnh gốc | Nén nặng | Tìm mặt rồi cắt lại |
|---|---|---|---|
| Baseline | 0,832 | 0,756 | 0,722 |
| Fine-tune | 0,955 | 0,796 | 0,881 |
| Fine-tune + augmentation | 0,967 | 0,936 | 0,954 |

**Lời nói, trên 150 câu test (tỷ lệ bắt yêu cầu chuyển tiền):** từ khóa 72,3%, LLM 95,4%, gộp cả hai 98,5%.

**Bản đang chạy** (`finetune_hyperswap`), ảnh được tìm mặt rồi cắt lại như khi chạy thật:

| Tập | AUC | Bắt ảnh giả khi báo nhầm 1% |
|---|---|---|
| Validation, 31.723 ảnh | 0,985 | 77,5% |
| Test, ảnh ghép kiểu Deep-Live-Cam | 0,946 | 42,2% |
| Test, ảnh ghép kiểu FaceFusion | 0,897 | 27,6% |

Tôi chưa chấm bản này trên tập test gốc. Bản trước (`finetune_aug`) trên tập đó, đi qua cả đường chạy thật: báo nhầm 1,2%, bắt 56,1%.

**Thử cả hệ thống.** Trên trình duyệt, clip mặt ghép có cảnh báo, video gốc mặt thật của chính clip đó thì không bị báo khuôn mặt. Trong cuộc gọi thật, hệ thống bắt được cả khuôn mặt giả lẫn lời yêu cầu chuyển tiền. Đây là kết quả thử, chưa phải tỷ lệ đo được.

**Mô hình sai ở đâu.** Trên bản fine-tune chưa có augmentation, tôi đo độ nét, cỡ mặt, độ sáng, độ nghiêng của từng ảnh rồi so tỷ lệ sai giữa các nhóm:

- **Ảnh mờ.** Nhóm mờ nhất bị bỏ sót 24%, gấp 4 lần các nhóm khác. Nén ảnh giống video call làm AUC tụt từ 0,995 xuống 0,869. Cuộc gọi nào cũng bị nén, nên đây là lỗi nặng nhất.
- **Cỡ mặt.** Trong dữ liệu, mặt to phần lớn là ảnh giả, và mô hình học luôn mẹo đó. Hậu quả: khi cắt mặt lại như lúc chạy thật, báo nhầm tăng từ 1,0% lên 6,6%.
- **Kiểu giả chưa học.** Gọi thử qua Zoom với mặt ghép bằng Deep-Live-Cam, bản `finetune_aug` không cảnh báo lần nào: điểm cao nhất chỉ 0,08.
- **Từ khóa.** Báo nhầm 13% câu bình thường vì từ "gấp" ("gấp đôi", "chi phí gấp"), và bỏ sót câu nói vòng vo.

Grad-CAM cho thấy mô hình nhìn vào đâu. Nhờ nó tôi thấy một ca lạ: bộ tìm mặt nhận nhầm vùng tóc thành khuôn mặt, và mô hình chấm vùng đó là giả.

## 5. Cải tiến

**Augmentation kiểu video call.** Khi train, tôi cắt lệch khung mặt, thu nhỏ và nén JPEG một nửa số ảnh. AUC trên validation, trước → sau:

| Điều kiện | AUC |
|---|---|
| Ảnh gốc | 0,995 → 0,995 |
| Nén nặng | 0,869 → 0,961 |
| Tìm mặt rồi cắt lại | 0,949 → 0,982 |
| Nén nặng + cắt lại | 0,786 → 0,939 |

**Train thêm ảnh ghép mặt.** Sau khi mặt ghép lọt qua cuộc gọi Zoom, tôi train tiếp hai lần, mỗi lần thêm 4.000 cặp ảnh của một kiểu ghép. AUC trên validation đã cắt lại, ngay trước → ngay sau lần train đó:

| Kiểu ghép | AUC |
|---|---|
| Deep-Live-Cam | 0,438 → 0,977 |
| FaceFusion | 0,744 → 0,980 |

Bản ở giữa (`finetune_swap`, mới học kiểu Deep-Live-Cam) vẫn chưa dùng được: qua Zoom, nó chấm mặt thật và mặt ghép lẫn vào nhau. Bản cuối thì bắt được mặt giả trong cuộc gọi thật. Bài học là mô hình chỉ bắt được kiểu giả đã học; có công cụ mới thì phải đo lại và train thêm.

**Chọn lại ngưỡng.** Với bản `finetune_aug`, ngưỡng chọn trên ảnh gốc cho báo nhầm 5,2% khi chạy thật. Tôi chọn lại trên ảnh đã cắt giống lúc chạy thật: báo nhầm về 1,0%, nhưng tỷ lệ bắt giảm từ 92,6% còn 58,6%. Tôi chấp nhận, vì lớp lời nói đã lo phần bỏ sót. Bản đang chạy chọn ngưỡng theo cùng cách và bắt được 77,5%.

**Đếm khung hình thay vì lấy trung bình.** Với ngưỡng mới, cách lấy trung bình 5 khung hình không báo được clip toàn mặt giả. Đổi sang "3 trong 5 khung hình vượt ngưỡng" thì báo được. Sau đó hạ xuống 2 trong 5 để báo nhanh hơn. Cuối cùng chấm 3 khung mỗi giây với quy tắc 4 trong 15: vẫn xét 5 giây nhưng ít phụ thuộc may rủi chọn trúng khung nào, nên clip đổi mặt bị bắt sớm hơn mà khó báo nhầm hơn.

**Gộp từ khóa với LLM.** Tỷ lệ bắt yêu cầu chuyển tiền tăng từ 95,4% lên 98,5%, đổi lại hỏi thừa 2,4%.

## 6. Responsible AI

Tôi chia ảnh test thành 3 nhóm màu da (ước lượng từ điểm ảnh vùng má) và so tỷ lệ sai. Số này đo trên bản trước (`finetune_aug`), chưa đo lại trên bản đang chạy:

| Nhóm | Báo nhầm người thật | Bỏ sót mặt giả |
|---|---|---|
| Sáng | 1,49% | 38,2% |
| Trung bình | 1,33% | 42,1% |
| Tối | 0,65% | 54,6% |

Mô hình bỏ sót mặt giả của người da tối nhiều hơn hẳn, tức là nhóm này được bảo vệ kém hơn. Tôi chưa sửa được. Cách đo cũng có điểm yếu: nó không phân biệt được da tối với ảnh chụp thiếu sáng.

Con người luôn là người quyết định:

- Cảnh báo không ngắt cuộc gọi, và có nút "Cảnh báo sai".
- Có yêu cầu chuyển tiền thì người dùng phải tự gọi lại qua số đã biết.
- Khi không thấy mặt, không có tiếng hoặc LLM lỗi, trang nói rõ phần nào chưa được kiểm tra, không hiện "an toàn".

Heatmap có kèm lời nhắc: đó là vùng mô hình nhìn vào, không phải bằng chứng.

## 7. Triển khai và vận hành

API FastAPI kèm web React, đóng gói thành một Docker Image, chỉ cần CPU.

- **Độ trễ:** 21 ms mỗi khung hình (40 ms khi có heatmap); cảnh báo lời nói hiện khoảng 1–2 giây sau khi nói hết câu.
- **Chi phí:** khoảng 0,19 USD mỗi giờ gọi, phần lớn là chuyển giọng nói. Nếu một người gọi 2 giờ mỗi ngày thì khoảng 8,5 USD mỗi tháng. Đây là ước tính từ bảng giá, tính theo cách chuyển tiếng từng đoạn; tôi chưa tính lại cho cách Realtime đang dùng.
- **Tối ưu đã thử:** chuyển sang ONNX để không cần GPU. Tôi cũng thử nén mô hình (bản trước) xuống 8 bit, nhưng AUC tụt từ 0,996 xuống 0,918 mà chỉ nhanh hơn 0,6 ms, nên không dùng.

**Giám sát.** Trang Giám sát đã có: tỷ lệ khung hình vượt ngưỡng, phân bố điểm, độ trễ, số lần bấm "Cảnh báo sai". Khi chạy thật, tôi sẽ cảnh báo khi:

- Tỷ lệ vượt ngưỡng cao gấp 2–3 lần mức bình thường 1%, hoặc số lần "Cảnh báo sai" tăng. Đó là dấu hiệu dữ liệu đã khác lúc train (camera mới, nền ảo, bộ lọc làm đẹp).
- Tỷ lệ không thấy mặt tăng đột ngột.
- LLM lỗi nhiều hoặc lời nói trễ quá 15 giây.

Khi dữ liệu lệch, việc đầu tiên là xin phép người dùng để thu khung hình, rồi chọn lại ngưỡng; train lại là bước sau. Riêng deepfake kiểu mới thì không có tín hiệu tự động nào, phải chủ động thử định kỳ.

Chưa làm: CI, đo tải nhiều cuộc gọi cùng lúc, xác thực cho API.

## 8. Ý tưởng riêng và việc tiếp theo

**Ý tưởng riêng.**

1. Không đặt cược vào mô hình deepfake. Kẻ lừa đảo có thể làm mặt giả tốt hơn mô hình, nhưng muốn lấy tiền thì vẫn phải mở miệng yêu cầu chuyển tiền. Nghe được câu đó là đủ để bắt xác minh.
2. Chọn ngưỡng trên dữ liệu đã đi qua đúng đường chạy thật. Không làm vậy thì báo nhầm cao gấp 5 lần.
3. Đo công bằng ở cả hai phía. Nếu chỉ đo báo nhầm, tôi sẽ kết luận nhóm da tối được đối xử tốt hơn. Đo thêm bỏ sót mới thấy điều ngược lại.
4. Thử thách chủ động (chưa làm): khi nghi ngờ, đề nghị người gọi quay nghiêng hoặc lấy tay che mặt, vì deepfake thời gian thực thường vỡ hình ở các tư thế đó.

**Còn thiếu gì để dùng thật.**

- Đo tỷ lệ bắt và báo nhầm trên nhiều cuộc gọi thật, nhiều người. Hiện mới biết là bắt được, chưa biết bắt được bao nhiêu phần trăm.
- Đo trên bộ video deepfake độc lập.
- Phát hiện giọng nói giả. Hệ thống mới nghe nội dung, chưa biết giọng có bị nhái không.
- Sửa chênh lệch với khuôn mặt tối.
- Train trên cả 140.002 ảnh thay vì 20.000.
- Giữ tiếng trong công ty, không gửi qua OpenAI.
- Tích hợp sẵn vào Meet, Teams để người dùng không phải tự chia sẻ tab.

Nếu phải đề xuất ngay bây giờ: thí điểm quy tắc xác minh khi có yêu cầu chuyển tiền với nhóm tài chính, còn phần khuôn mặt thì chờ thêm bằng chứng.
