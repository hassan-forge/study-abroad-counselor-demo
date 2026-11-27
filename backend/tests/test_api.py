import json

from fastapi.testclient import TestClient

from app.main import create_app


def make_client(settings, counselor):
    return TestClient(create_app(settings, counselor))


def test_health(settings, counselor):
    with make_client(settings, counselor) as client:
        assert client.get("/health").json() == {"status": "ok", "provider": "fake"}


def test_chat_returns_session_and_profile(settings, counselor):
    with make_client(settings, counselor) as client:
        r = client.post("/chat", json={"message": "I want to study a masters in Australia"})
        body = r.json()
        assert r.status_code == 200
        assert body["session_id"]
        assert body["profile"]["destinations"] == ["australia"]

        r2 = client.post("/chat", json={"message": "Thanks", "session_id": body["session_id"]})
        assert r2.json()["profile"]["study_level"] == "masters"


def test_chat_validates_input(settings, counselor):
    with make_client(settings, counselor) as client:
        assert client.post("/chat", json={"message": ""}).status_code == 422


def test_stream_emits_steps_then_final(settings, counselor):
    with make_client(settings, counselor) as client:
        r = client.post("/chat/stream", json={"message": "How do I get a UK student visa?"})
        events = [
            json.loads(line[len("data: ") :])
            for line in r.text.splitlines()
            if line.startswith("data: ")
        ]
        assert events[-1]["type"] == "final"
        assert all(e["type"] == "step" for e in events[:-1])
        assert "Searching the knowledge base" in [e.get("label") for e in events]
        assert events[-1]["data"]["sources"]


def test_admin_endpoints_need_the_token(settings, counselor):
    with make_client(settings, counselor) as client:
        assert client.get("/admin/leads").status_code == 401
        ok = client.get("/admin/leads", headers={"x-admin-token": "test-admin"})
        assert ok.status_code == 200
        assert ok.json() == []


def test_admin_endpoints_are_hidden_without_a_configured_token(settings, counselor):
    no_admin = settings.model_copy(update={"admin_token": None})
    with make_client(no_admin, counselor) as client:
        assert client.get("/admin/leads").status_code == 404
