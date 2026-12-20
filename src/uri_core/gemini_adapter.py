"""Native Gemini GenerateContent adapter for structured URI planning."""
from __future__ import annotations
import json
import os
import re
from typing import Any,Mapping
from urllib.error import HTTPError,URLError
from urllib.parse import quote
from urllib.request import Request,urlopen
from .openai_adapter import ModelProviderError

_TYPE_MAP={"object":"OBJECT","array":"ARRAY","string":"STRING","integer":"INTEGER",
           "number":"NUMBER","boolean":"BOOLEAN"}

def _gemini_schema(schema:Mapping[str,Any])->dict[str,Any]:
    kind=schema.get("type")
    if kind not in _TYPE_MAP: raise ValueError("unsupported JSON schema type for Gemini")
    result={"type":_TYPE_MAP[kind]}
    if "description" in schema: result["description"]=str(schema["description"])
    if "enum" in schema: result["enum"]=list(schema["enum"])
    if kind=="object":
        props=schema.get("properties",{})
        if not isinstance(props,Mapping): raise ValueError("schema properties must be an object")
        result["properties"]={key:_gemini_schema(value) for key,value in props.items()}
        if "required" in schema: result["required"]=list(schema["required"])
    if kind=="array":
        if not isinstance(schema.get("items"),Mapping): raise ValueError("array schema requires items")
        result["items"]=_gemini_schema(schema["items"])
    return result

class GeminiGenerateContentClient:
    """Callable adapter matching the URI structured completion interface."""
    def __init__(self,*,model:str,api_key_env:str="GEMINI_API_KEY",
                 timeout_seconds:float=30,max_response_bytes:int=1024*1024):
        if not isinstance(model,str) or not re.fullmatch(r"[A-Za-z0-9._-]{1,128}",model):
            raise ValueError("model must be a bounded Gemini model identifier")
        if not isinstance(api_key_env,str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,127}",api_key_env):
            raise ValueError("api_key_env must be a valid environment variable name")
        if isinstance(timeout_seconds,bool) or not isinstance(timeout_seconds,(int,float)) or not 1<=timeout_seconds<=180:
            raise ValueError("timeout_seconds must be between 1 and 180")
        if isinstance(max_response_bytes,bool) or not isinstance(max_response_bytes,int) or not 1024<=max_response_bytes<=8*1024*1024:
            raise ValueError("max_response_bytes must be between 1 KiB and 8 MiB")
        self.model=model; self.api_key_env=api_key_env
        self.timeout_seconds=float(timeout_seconds); self.max_response_bytes=max_response_bytes

    def __call__(self,system_prompt:str,user_prompt:str,schema:Mapping[str,Any])->Mapping[str,Any]:
        api_key=os.environ.get(self.api_key_env)
        if not api_key: raise ModelProviderError(f"missing API credential in {self.api_key_env}")
        if not isinstance(system_prompt,str) or not system_prompt.strip():
            raise ValueError("system_prompt must be non-empty")
        if not isinstance(user_prompt,str) or not user_prompt.strip():
            raise ValueError("user_prompt must be non-empty")
        if not isinstance(schema,Mapping) or schema.get("type")!="object":
            raise ValueError("schema must be an object JSON Schema")
        payload={
            "systemInstruction":{"parts":[{"text":system_prompt}]},
            "contents":[{"role":"user","parts":[{"text":user_prompt}]}],
            "generationConfig":{"responseMimeType":"application/json",
                                "responseSchema":_gemini_schema(schema)},
        }
        encoded=json.dumps(payload,ensure_ascii=False,allow_nan=False).encode("utf-8")
        if len(encoded)>1024*1024: raise ValueError("Gemini request exceeds 1 MiB")
        url=("https://generativelanguage.googleapis.com/v1beta/models/"
             +quote(self.model,safe="") + ":generateContent")
        request=Request(url,data=encoded,headers={
            "Content-Type":"application/json","Accept":"application/json",
            "x-goog-api-key":api_key,
        },method="POST")
        try:
            # Fixed HTTPS Google endpoint; request scheme is not user-controlled.
            with urlopen(request,timeout=self.timeout_seconds) as response:  # nosec B310
                raw=response.read(self.max_response_bytes+1)
        except HTTPError as exc:
            raise ModelProviderError(
                f"Gemini HTTP error: {exc.code}",
                retryable=(exc.code==429 or 500<=exc.code<=599),
                provider_code=exc.code,
            ) from None
        except (URLError,TimeoutError,OSError) as exc:
            raise ModelProviderError(
                f"Gemini transport failure: {type(exc).__name__}",retryable=True
            ) from None
        if len(raw)>self.max_response_bytes:
            raise ModelProviderError("Gemini response exceeds configured size limit")
        try:
            body=json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError,json.JSONDecodeError):
            raise ModelProviderError("Gemini returned invalid JSON") from None
        feedback=body.get("promptFeedback",{})
        if isinstance(feedback,dict) and feedback.get("blockReason"):
            raise ModelProviderError("Gemini blocked the prompt under provider safety policy")
        candidates=body.get("candidates")
        if not isinstance(candidates,list) or not candidates:
            raise ModelProviderError("Gemini response contains no candidates")
        candidate=candidates[0]
        if not isinstance(candidate,dict):
            raise ModelProviderError("Gemini candidate is malformed")
        if candidate.get("finishReason") in {"SAFETY","RECITATION"}:
            raise ModelProviderError("Gemini stopped generation under safety or recitation policy")
        parts=candidate.get("content",{}).get("parts",[])
        text="".join(part.get("text","") for part in parts if isinstance(part,dict))
        try:
            result=json.loads(text)
        except (TypeError,json.JSONDecodeError):
            raise ModelProviderError("Gemini structured output is not valid JSON") from None
        if not isinstance(result,dict):
            raise ModelProviderError("Gemini structured output must be a JSON object")
        return result
