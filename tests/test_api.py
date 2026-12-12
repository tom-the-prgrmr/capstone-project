import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from src.detector import ONNX_PATH, crop_face

SAMPLE = "data/raw/deepfake_real_images/Dataset/Test/Real/real_1.jpg"


def test_crop_face_is_square_even_at_image_edge():
    image = np.zeros((100, 200, 3), np.uint8)
    crop = crop_face(image, (0, 0, 30, 40))  # mặt ở sát góc ảnh
    assert crop.shape == (80, 80, 3)


@pytest.mark.skipif(not ONNX_PATH.exists(), reason="chưa xuất mô hình ONNX")
def test_frame_endpoint_scores_faces_and_rejects_bad_input(monkeypatch):
    from src.api import app, state

    with TestClient(app) as client:
        # phóng to ảnh mẫu để mặt đủ lớn cho bộ tìm mặt
        image = cv2.resize(cv2.imread(SAMPLE), (512, 512))
        ok, encoded = cv2.imencode(".jpg", image)
        response = client.post("/api/frame", files={"file": ("frame.jpg", encoded.tobytes(), "image/jpeg")})
        assert response.status_code == 200
        body = response.json()
        assert body["faces"] and all(0 <= face["score"] <= 1 for face in body["faces"])
        assert 0 < body["threshold"] < 1

        # hạ ngưỡng để mặt nào cũng bị nghi: phải có heatmap 7x7 trong khoảng 0..1 (mặt thật có thể ra toàn 0)
        monkeypatch.setattr(state["detector"], "threshold", 0.0)
        suspect = client.post("/api/frame", files={"file": ("frame.jpg", encoded.tobytes(), "image/jpeg")}).json()["faces"][0]
        heatmap = np.array(suspect["heatmap"])
        assert heatmap.shape == (7, 7) and heatmap.min() >= 0 and heatmap.max() <= 1
        assert "heatmap" not in body["faces"][0] or body["faces"][0]["score"] >= body["threshold"]
        monkeypatch.undo()

        bad = client.post("/api/frame", files={"file": ("frame.jpg", b"not an image", "image/jpeg")})
        assert bad.status_code == 400

        before = client.get("/api/stats").json()["false_alarm_reports"]
        assert client.post("/api/feedback", json={"score": 0.99}).status_code == 200
        stats = client.get("/api/stats").json()
        assert stats["false_alarm_reports"] == before + 1
        assert stats["requests"] >= 1 and sum(stats["histogram"]) == stats["requests"] - stats["no_face"]
        assert "training" in client.get("/api/results").json()
        assert client.get("/api/khong-co").status_code == 404
        # route của web trả về index.html nếu web đã build, nếu chưa thì báo rõ
        assert client.get("/monitoring").status_code in (200, 503)


def test_is_latin_text_drops_hallucinated_other_scripts():
    from src.api import is_latin_text
    assert is_latin_text("Xin chào, bạn có thể chuyển cho tôi hai tỷ không? 2.000.000đ")
    assert is_latin_text("")
    assert not is_latin_text("진짜 고마워요.")
    assert not is_latin_text("มันเขม")


def test_web_serves_only_listed_public_files():
    import src.api as api

    if not (api.WEB_DIR / "sw.js").is_file():
        pytest.skip("chưa build web")
    client = TestClient(api.app)
    sw = client.get("/sw.js")
    assert sw.status_code == 200 and sw.headers["cache-control"] == "no-cache" and "share-target" in sw.text
    assert client.get("/manifest.json").json()["share_target"]["action"] == "/share-target"
    # file ngoài danh sách chỉ nhận về trang web, không đọc được file khác trên máy
    assert "<div id=\"root\">" in client.get("/../.env").text
