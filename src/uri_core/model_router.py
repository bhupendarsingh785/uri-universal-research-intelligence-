"""Provider-neutral structured model routing with conservative failover."""
from __future__ import annotations
from dataclasses import dataclass
import time
from collections.abc import Mapping
from typing import Any, Callable, Sequence
from .openai_adapter import ModelProviderError

class ModelRoutingError(RuntimeError):
    """No eligible model route completed the request."""

@dataclass(frozen=True, slots=True)
class ModelRoute:
    name: str
    adapter: Callable[[str,str,Mapping[str,Any]],Mapping[str,Any]]
    capabilities: tuple[str,...] = ("structured_json",)
    data_classes: tuple[str,...] = ("public",)
    priority: int = 100

    def __post_init__(self):
        if not isinstance(self.name,str) or not self.name.strip():
            raise ValueError("route name must be non-empty")
        if not callable(self.adapter):
            raise TypeError("route adapter must be callable")
        for field in ("capabilities","data_classes"):
            values=getattr(self,field)
            if not isinstance(values,tuple) or not values or any(not isinstance(x,str) or not x.strip() for x in values):
                raise ValueError(f"{field} must be a non-empty tuple of strings")
        if isinstance(self.priority,bool) or not isinstance(self.priority,int):
            raise ValueError("priority must be an integer")

class ModelRouter:
    """Ordered routes, transient-only failover and per-route circuit breakers.

    This is request-level stateless inference routing. It does not migrate
    conversations, tool sessions, or already-committed external side effects.
    """
    def __init__(self,routes:Sequence[ModelRoute],*,capability:str="structured_json",
                 data_class:str="public",failure_threshold:int=2,cooldown_seconds:float=30,
                 clock:Callable[[],float]=time.monotonic):
        if not isinstance(routes,(tuple,list)) or not routes or any(not isinstance(r,ModelRoute) for r in routes):
            raise ValueError("routes must be a non-empty sequence of ModelRoute values")
        if len({r.name.casefold() for r in routes})!=len(routes):
            raise ValueError("route names must be unique")
        if not isinstance(capability,str) or not capability.strip() or not isinstance(data_class,str) or not data_class.strip():
            raise ValueError("capability and data_class must be non-empty")
        if isinstance(failure_threshold,bool) or not isinstance(failure_threshold,int) or not 1<=failure_threshold<=20:
            raise ValueError("failure_threshold must be between 1 and 20")
        if isinstance(cooldown_seconds,bool) or not isinstance(cooldown_seconds,(int,float)) or not 0<cooldown_seconds<=3600:
            raise ValueError("cooldown_seconds must be between 0 and 3600")
        if not callable(clock): raise TypeError("clock must be callable")
        self.routes=tuple(sorted(routes,key=lambda r:(r.priority,r.name.casefold())))
        self.capability=capability.strip(); self.data_class=data_class.strip()
        self.failure_threshold=failure_threshold; self.cooldown_seconds=float(cooldown_seconds)
        self.clock=clock; self._health={r.name:{"failures":0,"opened_until":0.0,"last_error":None} for r in routes}
        self.last_route: str|None=None

    @staticmethod
    def _is_transient(exc:BaseException)->bool:
        return isinstance(exc,(TimeoutError,ConnectionError)) or (
            isinstance(exc,ModelProviderError) and exc.retryable
        )

    def health(self)->dict[str,dict[str,Any]]:
        now=self.clock()
        return {name:{"failures":item["failures"],"circuit_open":item["opened_until"]>now,
                      "last_error":item["last_error"]}
                for name,item in self._health.items()}

    def __call__(self,system_prompt:str,user_prompt:str,schema:Mapping[str,Any])->Mapping[str,Any]:
        if not isinstance(system_prompt,str) or not system_prompt.strip():
            raise ValueError("system_prompt must be non-empty")
        if not isinstance(user_prompt,str) or not user_prompt.strip():
            raise ValueError("user_prompt must be non-empty")
        if not isinstance(schema,Mapping) or schema.get("type")!="object":
            raise ValueError("schema must be an object JSON Schema")
        eligible=[r for r in self.routes if self.capability in r.capabilities and self.data_class in r.data_classes]
        if not eligible: raise ModelRoutingError("no route satisfies capability and data-class policy")
        now=self.clock()
        available=[r for r in eligible if self._health[r.name]["opened_until"]<=now]
        if not available: raise ModelRoutingError("all eligible model route circuits are open")
        failures=[]
        for index,route in enumerate(available):
            try:
                result=route.adapter(system_prompt,user_prompt,schema)
                if not isinstance(result,Mapping):
                    raise ModelProviderError("provider adapter returned a non-object result")
                health=self._health[route.name]
                health.update(failures=0,opened_until=0.0,last_error=None)
                self.last_route=route.name
                return result
            except Exception as exc:
                transient=self._is_transient(exc)
                health=self._health[route.name]
                health["last_error"]=type(exc).__name__
                if transient:
                    health["failures"]+=1
                    if health["failures"]>=self.failure_threshold:
                        health["opened_until"]=self.clock()+self.cooldown_seconds
                failures.append((route.name,type(exc).__name__))
                # Never route around refusals, invalid requests, schema/business
                # errors, or unknown exceptions; only known transient outages.
                if not transient:
                    raise
                if index==len(available)-1:
                    break
        summary=", ".join(f"{name}:{kind}" for name,kind in failures)
        raise ModelRoutingError("all eligible routes failed transiently ("+summary+")")

