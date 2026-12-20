from __future__ import annotations
import json
import pytest
from urllib.error import HTTPError
from uri_core.gemini_adapter import GeminiGenerateContentClient,_gemini_schema
from uri_core.openai_adapter import ModelProviderError

SCHEMA={"type":"object","required":["tasks"],"properties":{"tasks":{"type":"array","items":{
    "type":"object","required":["name"],"properties":{"name":{"type":"string"}}}}}}

class FakeResponse:
    def __init__(self,payload): self.payload=payload
    def __enter__(self): return self
    def __exit__(self,*args): return None
    def read(self,n=-1): return self.payload[:n]

def response(text):
    return json.dumps({"candidates":[{"content":{"parts":[{"text":text}]}}]}).encode()

def test_gemini_adapter_builds_native_structured_request(monkeypatch):
    monkeypatch.setenv("URI_GEMINI_TEST_KEY","secret-value")
    seen={}
    def fake(request,timeout):
        seen["url"]=request.full_url
        seen["headers"]=dict(request.header_items())
        seen["payload"]=json.loads(request.data)
        seen["timeout"]=timeout
        return FakeResponse(response('{"tasks":[{"name":"ok"}]}'))
    monkeypatch.setattr("uri_core.gemini_adapter.urlopen",fake)
    client=GeminiGenerateContentClient(model="gemini-test",api_key_env="URI_GEMINI_TEST_KEY")
    assert client("system","user",SCHEMA)=={"tasks":[{"name":"ok"}]}
    assert seen["url"].endswith("/models/gemini-test:generateContent")
    assert seen["headers"]["X-goog-api-key"]=="secret-value"
    assert seen["payload"]["generationConfig"]["responseMimeType"]=="application/json"

def test_gemini_schema_translates_json_schema_types():
    translated=_gemini_schema(SCHEMA)
    assert translated["type"]=="OBJECT"
    assert translated["properties"]["tasks"]["type"]=="ARRAY"

def test_gemini_http_429_is_retryable_and_400_is_not(monkeypatch):
    monkeypatch.setenv("URI_GEMINI_TEST_KEY","key")
    def fail(code):
        def inner(*args,**kwargs):
            raise HTTPError("https://example.invalid",code,"failed",{},None)
        return inner
    client=GeminiGenerateContentClient(model="gemini-test",api_key_env="URI_GEMINI_TEST_KEY")
    monkeypatch.setattr("uri_core.gemini_adapter.urlopen",fail(429))
    with pytest.raises(ModelProviderError) as exc: client("s","u",SCHEMA)
    assert exc.value.retryable is True and exc.value.provider_code==429
    monkeypatch.setattr("uri_core.gemini_adapter.urlopen",fail(400))
    with pytest.raises(ModelProviderError) as exc: client("s","u",SCHEMA)
    assert exc.value.retryable is False

def test_gemini_safety_block_is_not_routed_around(monkeypatch):
    monkeypatch.setenv("URI_GEMINI_TEST_KEY","key")
    body={"promptFeedback":{"blockReason":"SAFETY"},"candidates":[]}
    monkeypatch.setattr("uri_core.gemini_adapter.urlopen",lambda *a,**k:FakeResponse(json.dumps(body).encode()))
    client=GeminiGenerateContentClient(model="gemini-test",api_key_env="URI_GEMINI_TEST_KEY")
    with pytest.raises(ModelProviderError) as exc: client("s","u",SCHEMA)
    assert exc.value.retryable is False
