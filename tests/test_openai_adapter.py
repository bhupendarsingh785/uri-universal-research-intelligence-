from __future__ import annotations

import json
from urllib.error import HTTPError
from io import BytesIO

import pytest

from uri_core.model_planner import StructuredPlanner, TASK_PLAN_SCHEMA
from uri_core.openai_adapter import ModelProviderError, OpenAIResponsesClient


def _response(payload):
    raw = json.dumps(payload).encode()
    class Response:
        def __enter__(self):
            return self
        def __exit__(self, *_):
            return False
        def read(self, size=-1):
            return raw[:size]
    return Response()


def _payload(text):
    return {
        "status": "completed",
        "output": [{
            "type": "message",
            "content": [{"type": "output_text", "text": json.dumps(text)}],
        }],
    }


def test_openai_adapter_sends_server_side_structured_request(monkeypatch):
    monkeypatch.setenv("URI_TEST_API_KEY", "secret-test-key")
    captured = {}
    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["headers"] = dict(request.header_items())
        captured["body"] = json.loads(request.data)
        captured["timeout"] = timeout
        return _response(_payload({"tasks": []}))
    monkeypatch.setattr("uri_core.openai_adapter._open_no_redirect", fake_urlopen)
    client = OpenAIResponsesClient(model="configured-model", api_key_env="URI_TEST_API_KEY")
    result = client("system", "user goal", TASK_PLAN_SCHEMA)
    assert result == {"tasks": []}
    assert captured["url"] == "https://api.openai.com/v1/responses"
    assert captured["headers"]["Authorization"] == "Bearer secret-test-key"
    assert captured["body"]["store"] is False
    assert captured["body"]["text"]["format"]["type"] == "json_schema"
    assert captured["body"]["text"]["format"]["strict"] is True


def test_openai_adapter_requires_key_and_model(monkeypatch):
    monkeypatch.delenv("MISSING_KEY", raising=False)
    client = OpenAIResponsesClient(model="model", api_key_env="MISSING_KEY")
    with pytest.raises(ModelProviderError, match="missing server-side credential"):
        client("system", "goal", TASK_PLAN_SCHEMA)
    with pytest.raises(ValueError, match="configured"):
        OpenAIResponsesClient(model="")


def test_openai_adapter_rejects_refusal_incomplete_and_oversized_response(monkeypatch):
    monkeypatch.setenv("URI_TEST_API_KEY", "secret")
    client = OpenAIResponsesClient(model="model", api_key_env="URI_TEST_API_KEY", max_response_bytes=300)
    monkeypatch.setattr("uri_core.openai_adapter._open_no_redirect", lambda *a, **k: _response({
        "status": "completed", "output": [{"type": "message", "content": [
            {"type": "refusal", "refusal": "not allowed"}
        ]}]
    }))
    with pytest.raises(ModelProviderError, match="refused"):
        client("system", "goal", TASK_PLAN_SCHEMA)
    monkeypatch.setattr("uri_core.openai_adapter._open_no_redirect", lambda *a, **k: _response({
        "status": "incomplete", "output": []
    }))
    with pytest.raises(ModelProviderError, match="not completed"):
        client("system", "goal", TASK_PLAN_SCHEMA)
    monkeypatch.setattr("uri_core.openai_adapter._open_no_redirect", lambda *a, **k: _response({
        "status": "completed", "output": [], "padding": "x" * 500
    }))
    with pytest.raises(ModelProviderError, match="byte limit"):
        client("system", "goal", TASK_PLAN_SCHEMA)


def test_openai_adapter_does_not_leak_provider_error_body(monkeypatch):
    monkeypatch.setenv("URI_TEST_API_KEY", "secret")
    def fail(*args, **kwargs):
        raise HTTPError("https://api.openai.com", 429, "rate limited", {}, BytesIO(b"secret response"))
    monkeypatch.setattr("uri_core.openai_adapter._open_no_redirect", fail)
    client = OpenAIResponsesClient(model="model", api_key_env="URI_TEST_API_KEY")
    with pytest.raises(ModelProviderError, match="HTTP error: 429") as error:
        client("system", "goal", TASK_PLAN_SCHEMA)
    assert "secret response" not in str(error.value)


def test_openai_adapter_can_drive_structured_planner(monkeypatch):
    monkeypatch.setenv("URI_TEST_API_KEY", "secret")
    task_plan = {"tasks": [{
        "task_id": "q1", "goal": "Research", "capability": "any_new_field",
        "action_class": "research", "depends_on": [], "context": [],
    }]}
    monkeypatch.setattr("uri_core.openai_adapter._open_no_redirect", lambda *a, **k: _response(_payload(task_plan)))
    planner = StructuredPlanner(OpenAIResponsesClient(model="model", api_key_env="URI_TEST_API_KEY"))
    tasks = planner("Research a new domain")
    assert tasks[0].capability == "any_new_field"


def test_openai_adapter_redirect_handler_refuses_redirects():
    from uri_core.openai_adapter import _NoRedirectHandler
    handler = _NoRedirectHandler()
    assert handler.redirect_request(None, None, 302, "Found", {}, "https://attacker.example") is None
