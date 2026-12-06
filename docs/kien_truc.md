# Kiến trúc và luồng xử lý

## Toàn hệ thống

```mermaid
flowchart LR
    subgraph browser["Trình duyệt (React)"]
        call["Tab cuộc gọi"] --> page["Trang Cuộc gọi"]
        alert["Cảnh báo đỏ + heatmap"]
        verify["Hộp thoại xác minh"]
    end

    subgraph server["Máy chủ (FastAPI, CPU)"]
        frame["/api/frame"] --> yunet["YuNet tìm mặt"] --> effnet["EfficientNet-B0 chấm điểm"] --> cam["Grad-CAM nếu vượt ngưỡng"]
        audio["/api/audio"] --> decide["Từ khóa + LLM"]
        log[("Log: chỉ số liệu")]
    end

    subgraph openai["OpenAI"]
        stt["Tiếng → văn bản"]
        llm["LLM phân loại"]
    end

    page -- "1 khung hình mỗi giây" --> frame
    cam -- "điểm, heatmap" --> alert
    page -- "10 giây tiếng" --> audio
    audio --> stt --> llm --> decide
    decide -- "có yêu cầu chuyển tiền" --> verify
    frame --> log
    audio --> log
    log --> monitor["Trang Giám sát"]
```

## Một khung hình đi như thế nào

1. Trang chụp một khung hình từ tab đang chia sẻ và gửi lên `/api/frame`.
2. YuNet tìm các khuôn mặt, bỏ mặt thấp hơn 40 pixel.
3. Mỗi mặt được cắt thành hình vuông rồi đưa qua EfficientNet-B0, ra điểm giả từ 0 đến 1.
4. Mặt nào vượt ngưỡng 0,9993 thì tính thêm heatmap.
5. Trang đếm: 3 trong 5 khung hình gần nhất vượt ngưỡng thì báo đỏ.

Mất khoảng 21 ms, hoặc 40 ms khi có heatmap.

## Một đoạn tiếng đi như thế nào

1. Trang ghi 10 giây tiếng của tab và gửi lên `/api/audio`.
2. OpenAI chuyển tiếng thành văn bản.
3. Văn bản được kiểm tra bằng từ khóa và bằng LLM. Chỉ cần một trong hai thấy yêu cầu chuyển tiền là tính.
4. Trang thêm câu đó vào ô lời thoại. Nếu có yêu cầu chuyển tiền, trang mở hộp thoại bắt xác minh qua kênh khác.

Mất 2,3–2,7 giây; tính cả lúc ghi thì khoảng 12 giây kể từ khi câu nói bắt đầu.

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
