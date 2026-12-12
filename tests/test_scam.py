import json

from fastapi.testclient import TestClient
from openai import OpenAIError

from src.scam.classify import classify_keywords, decide
from src.scam.evaluate import metrics
from src.scam.generate import split_rows

SCAM = "Em chuyển khoản ngay 50 triệu vào số tài khoản này, giữ kín đừng nói với ai."


def test_keywords():
    assert classify_keywords(SCAM) == {"scam": True, "money_request": True}
    assert classify_keywords("Tuần sau mình họp review sprint nhé.") == {"scam": False, "money_request": False}
    assert classify_keywords("Gửi anh mã OTP NGAY LẬP TỨC") == {"scam": True, "money_request": False}


def test_any_money_request_requires_second_channel():
    no, yes = {"scam": False, "money_request": False}, {"scam": False, "money_request": True}
    assert decide(no, no)["verify_required"] is False
    assert decide(yes, no)["verify_required"] is True  # chỉ từ khóa thấy
    assert decide(no, yes)["verify_required"] is True  # chỉ LLM thấy
    assert decide(yes, None)["verify_required"] is True  # LLM lỗi
    # dấu hiệu lừa đảo: tin LLM, chỉ dùng từ khóa khi LLM lỗi
    pressure = {"scam": True, "money_request": False}
    assert decide(pressure, no)["scam"] is False and decide(pressure, None)["scam"] is True


def test_metrics_and_split():
    result = metrics([True, True, False, False], [True, False, True, False])
    assert (result["precision"], result["recall"], result["f1"], result["false_alarm_rate"]) == (0.5, 0.5, 0.5, 0.5)
    rows = split_rows([{"group": g} for g in "aaaabb"], seed=0)
    assert sorted(r["split"] for r in rows if r["group"] == "a") == ["dev", "dev", "test", "test"]


def test_audio_endpoint(monkeypatch, tmp_path):
    import src.api as api

    monkeypatch.setattr(api, "LOG_PATH", tmp_path / "requests.jsonl")
    monkeypatch.setattr(api, "transcribe", lambda client, data, filename: SCAM)
    monkeypatch.setattr(api, "classify_llm", lambda client, text: {"scam": True, "money_request": True})
    upload = {"file": ("chunk.webm", b"tieng", "audio/webm")}
    with TestClient(api.app) as client:
        monkeypatch.setitem(api.state, "openai", None)
        assert client.post("/api/audio", files=upload).status_code == 503  # chưa có khóa API

        monkeypatch.setitem(api.state, "openai", object())
        body = client.post("/api/audio", files=upload).json()
        assert body["verify_required"] and body["scam"] and body["llm_ok"] and body["text"] == SCAM
        # log chỉ có quyết định, không có lời nói
        logged = (tmp_path / "requests.jsonl").read_text(encoding="utf-8")
        assert json.loads(logged)["verify_required"] is True and "chuyển khoản" not in logged and "text" not in logged

        def broken_llm(client, text):
            raise OpenAIError("mất mạng")

        monkeypatch.setattr(api, "classify_llm", broken_llm)
        body = client.post("/api/audio", files=upload).json()
        assert body["verify_required"] and not body["llm_ok"]  # LLM lỗi: từ khóa vẫn bắt được

        monkeypatch.setattr(api, "transcribe", lambda client, data, filename: "")
        assert client.post("/api/audio", files=upload).json()["verify_required"] is False  # im lặng
        too_big = {"file": ("chunk.webm", b"0" * (api.MAX_AUDIO_BYTES + 1), "audio/webm")}
        assert client.post("/api/audio", files=too_big).status_code == 413


def test_text_and_realtime_token_endpoints(monkeypatch, tmp_path):
    import src.api as api

    monkeypatch.setattr(api, "LOG_PATH", tmp_path / "requests.jsonl")
    monkeypatch.setattr(api, "classify_llm", lambda client, text: {"scam": True, "money_request": True})
    with TestClient(api.app) as client:
        monkeypatch.setitem(api.state, "openai", None)
        assert client.post("/api/text", json={"text": SCAM}).status_code == 503
        assert client.post("/api/realtime-token").status_code == 503

        monkeypatch.setitem(api.state, "openai", object())
        body = client.post("/api/text", json={"text": SCAM}).json()
        assert body["verify_required"] and body["text"] == SCAM
        assert "chuyển khoản" not in (tmp_path / "requests.jsonl").read_text(encoding="utf-8")
        # chữ Hàn là lời bịa của đoạn tiếng ít lời: bỏ, không báo
        body = client.post("/api/text", json={"text": "진짜 고마워요."}).json()
        assert body["text"] == "" and body["verify_required"] is False
        assert client.post("/api/text", json={"text": "a" * 2001}).status_code == 422
