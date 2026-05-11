"""HTTP smoke tests with stubbed OpenAI."""
import os
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("INSPECTOR_OPENAI_API_KEY", "test")
os.environ.setdefault("INSPECTOR_OPENAI_MODEL", "fake-model")


def _stub(text: str):
    c = MagicMock()
    choice = MagicMock()
    choice.message.content = text
    resp = MagicMock()
    resp.choices = [choice]
    c.chat.completions.create.return_value = resp
    return c


@pytest.fixture
def client():
    from inspector.app import _client, _settings, create_app
    _client.cache_clear()
    _settings.cache_clear()
    return TestClient(create_app())


def test_root(client):
    r = client.get("/")
    assert r.status_code == 200
    body = r.json()
    assert body["service"] == "inspector"
    assert "POST /inspect" in body["endpoints"]


def test_healthz(client):
    r = client.get("/healthz")
    assert r.status_code == 200


def test_inspect_happy_path(client):
    fake = _stub('[{"action": "strike", "confidence_level": "medium"}]')
    with patch("inspector.app._client", return_value=fake):
        r = client.post("/inspect", json={
            "obj": "a rusty iron sword",
            "perspective": "an apprentice blacksmith",
        })
    assert r.status_code == 200
    body = r.json()
    assert body["affordances"][0]["action"] == "strike"
    assert body["model"] == "fake-model"


def test_inspect_invalid_json_returns_502(client):
    fake = _stub("the model rambled in prose")
    with patch("inspector.app._client", return_value=fake):
        r = client.post("/inspect", json={"obj": "a sword"})
    assert r.status_code == 502
    assert "invalid JSON" in r.json()["detail"]


def test_inspect_model_override(client):
    fake = _stub("[]")
    with patch("inspector.app._client", return_value=fake):
        r = client.post("/inspect", json={
            "obj": "a coil of rope",
            "model": "anthropic/claude-opus-4-7",
        })
    assert r.status_code == 200
    assert r.json()["model"] == "anthropic/claude-opus-4-7"
