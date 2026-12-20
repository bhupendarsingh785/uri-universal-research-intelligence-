from __future__ import annotations
import pytest
from uri_core.model_router import ModelRoute,ModelRouter,ModelRoutingError
from uri_core.openai_adapter import ModelProviderError

SCHEMA={"type":"object","properties":{"ok":{"type":"boolean"}}}

def test_primary_route_success_and_health_reset():
    router=ModelRouter((ModelRoute("primary",lambda *a:{"ok":True},priority=1),))
    assert router("sys","user",SCHEMA)=={"ok":True}
    assert router.last_route=="primary"
    assert router.health()["primary"]["failures"]==0

def test_transient_failure_falls_back_to_secondary():
    calls=[]
    def down(*args): calls.append("primary"); raise TimeoutError("timeout")
    def up(*args): calls.append("secondary"); return {"ok":True}
    router=ModelRouter((ModelRoute("p",down,priority=1),ModelRoute("s",up,priority=2)))
    assert router("sys","user",SCHEMA)=={"ok":True}
    assert calls==["primary","secondary"] and router.last_route=="s"

def test_permanent_failure_does_not_fail_over():
    calls=[]
    def bad(*args): calls.append("bad"); raise ValueError("invalid schema")
    def spare(*args): calls.append("spare"); return {"ok":True}
    router=ModelRouter((ModelRoute("a",bad,priority=1),ModelRoute("b",spare,priority=2)))
    with pytest.raises(ValueError): router("sys","user",SCHEMA)
    assert calls==["bad"]

def test_provider_error_retryability_controls_failover():
    router=ModelRouter((ModelRoute("a",lambda *a:(_ for _ in ()).throw(
        ModelProviderError("429",retryable=True,provider_code=429)),priority=1),
        ModelRoute("b",lambda *a:{"ok":True},priority=2)))
    assert router("sys","user",SCHEMA)=={"ok":True}

def test_circuit_breaker_opens_after_transient_threshold():
    now=[0.0]
    def down(*args): raise ConnectionError("down")
    router=ModelRouter((ModelRoute("a",down),),failure_threshold=1,cooldown_seconds=10,clock=lambda:now[0])
    with pytest.raises(ModelRoutingError): router("sys","user",SCHEMA)
    assert router.health()["a"]["circuit_open"] is True
    with pytest.raises(ModelRoutingError,match="circuits are open"): router("sys","user",SCHEMA)
    now[0]=11
    with pytest.raises(ModelRoutingError): router("sys","user",SCHEMA)

def test_data_class_policy_excludes_unapproved_routes():
    router=ModelRouter((ModelRoute("public-only",lambda *a:{"ok":True},data_classes=("public",)),),
                       data_class="confidential")
    with pytest.raises(ModelRoutingError,match="data-class"): router("sys","user",SCHEMA)

def test_no_fallback_on_provider_non_retryable_error():
    calls=[]
    def refused(*args): calls.append("a"); raise ModelProviderError("refused")
    def secondary(*args): calls.append("b"); return {"ok":True}
    router=ModelRouter((ModelRoute("a",refused,priority=1),ModelRoute("b",secondary,priority=2)))
    with pytest.raises(ModelProviderError): router("sys","user",SCHEMA)
    assert calls==["a"]
