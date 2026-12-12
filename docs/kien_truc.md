# Kiến trúc và luồng xử lý

## Toàn hệ thống

```mermaid
flowchart LR
    subgraph browser["Trình duyệt (React)"]
        call["Tab cuộc gọi"] --> page["Trang Cuộc gọi"]
        alert["Cảnh báo đỏ + heatmap"]
        verify["Lời thoại tô đỏ + nhắc xác minh"]
    end

    subgraph server["Máy chủ (FastAPI, CPU)"]
        frame["/api/frame"] --> yunet["YuNet tìm mặt"] --> effnet["EfficientNet-B0 chấm điểm"] --> cam["Grad-CAM nếu vượt ngưỡng"]
        token["/api/realtime-token"]
        text["/api/text"] --> decide["Từ khóa + LLM"]
        log[("Log: chỉ số liệu")]
    end

    subgraph openai["OpenAI"]
        stt["Realtime: tiếng → chữ theo từng từ"]
        llm["LLM phân loại"]
    end

    page -- "3 khung hình mỗi giây" --> frame
    cam -- "điểm, heatmap" --> alert
    page -- "xin khóa tạm thời" --> token
    page -- "tiếng liên tục (WebRTC)" --> stt
    stt -- "chữ" --> page
    page -- "mỗi câu" --> text
    decide --> llm
    decide -- "có yêu cầu chuyển tiền" --> verify
    frame --> log
    text --> log
    log --> monitor["Trang Giám sát"]
```

## Một khung hình đi như thế nào

1. Trang chụp một khung hình từ tab đang chia sẻ và gửi lên `/api/frame`.
2. YuNet tìm các khuôn mặt, bỏ mặt thấp hơn 40 pixel.
3. Mỗi mặt được cắt thành hình vuông rồi đưa qua EfficientNet-B0, ra điểm giả từ 0 đến 1.
4. Mặt nào vượt ngưỡng (0,9797 với mô hình đang phục vụ `finetune_hyperswap`, ghi trong `models/detector.json`) thì tính thêm heatmap.
5. Trang đếm: 4 trong 15 khung hình gần nhất (5 giây) vượt ngưỡng thì báo đỏ, giữ cảnh báo tới khi dừng kiểm tra hoặc người dùng bấm "Cảnh báo sai".

Mất khoảng 21 ms, hoặc 40 ms khi có heatmap.

## Một đoạn tiếng đi như thế nào

1. Trang xin server một khóa tạm thời (`/api/realtime-token`, sống 60 giây; khóa thật không ra khỏi server), rồi mở kết nối WebRTC thẳng tới OpenAI Realtime và gửi tiếng của tab liên tục.
2. OpenAI (`gpt-live-transcribe`) gửi chữ về theo từng từ trong lúc nói. Trang hiện câu đang nói dở và tự cắt câu ở dấu câu hoặc khi 1,2 giây không có chữ mới.
3. Mỗi câu xong được gửi lên `/api/text` và kiểm tra bằng từ khóa và bằng LLM. Chỉ cần một trong hai thấy yêu cầu chuyển tiền là tính.
4. Trang thêm câu đó vào ô lời thoại. Nếu có yêu cầu chuyển tiền, dòng đó được tô đỏ và dòng trạng thái chuyển sang cảnh báo, giữ như cảnh báo khuôn mặt. Văn bản có chữ không phải Latin (Hàn, Thái…) bị bỏ vì là lời bịa từ đoạn ít tiếng.

Chữ hiện chậm khoảng 0,2–0,5 giây so với tiếng; cảnh báo bật khoảng 1–2 giây sau khi nói hết câu (chờ ngừng nói và LLM). Không mở được kết nối hoặc rớt giữa chừng thì trang quay về cách cũ: ghi từng đoạn 5 giây, gửi `/api/audio` để chuyển thành văn bản rồi kiểm tra, chậm khoảng 6–7 giây.

## Khi một phần hỏng

| Sự cố | Hệ thống làm gì |
|---|---|
| Không có khóa OpenAI, hoặc tab không có tiếng | Chỉ kiểm tra hình, và ghi rõ điều đó trên trang |
| LLM lỗi | Dùng từ khóa |
| Không thấy khuôn mặt | Ghi rõ, không hiện "an toàn" |
| Mô hình bỏ sót mặt giả | Yêu cầu chuyển tiền vẫn bị bắt xác minh |

## Dữ liệu đi đâu

Khung hình chỉ tới máy chủ, chấm xong thì bỏ. Tiếng tới máy chủ rồi tới OpenAI, không nơi nào trong hệ thống lưu lại. Log chỉ ghi thời điểm, điểm, quyết định và độ trễ.

Lý do chọn từng thành phần nằm ở mục 3 của [bao_cao.md](bao_cao.md).
