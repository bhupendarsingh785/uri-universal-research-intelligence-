from __future__ import annotations
import pytest
from uri_core.service import EvidenceRegistry
from uri_core.head_runtime import create_head_agent_runtime
from uri_core.acceptance import ProductionAcceptance

def setup(tmp_path,monkeypatch):
    monkeypatch.setenv("URI_ACCEPTANCE_KEY","test-key")
    agent_db=tmp_path/"agents.sqlite"
    evidence_db=tmp_path/"evidence.sqlite"
    runtime=create_head_agent_runtime(database=str(agent_db),model="acceptance-model",
        api_key_env="URI_ACCEPTANCE_KEY",executor_builder=lambda spec:lambda task:task.goal)
    EvidenceRegistry(evidence_db)
    return runtime,evidence_db

def test_production_acceptance_requires_live_model_and_sandbox_probes(tmp_path,monkeypatch):
    runtime,evidence=setup(tmp_path,monkeypatch)
    report=ProductionAcceptance(runtime,evidence_database=evidence).run(
        output_directory=tmp_path/"backups")
    assert not report.release_eligible
    assert len(report.skipped)==2
    assert all(x.status=="passed" for x in report.checks if x.name not in {"live_model_inference","sandbox_runtime"})
    assert report.backup_path is not None

def test_production_acceptance_passes_only_when_all_required_probes_pass(tmp_path,monkeypatch):
    runtime,evidence=setup(tmp_path,monkeypatch)
    report=ProductionAcceptance(runtime,evidence_database=evidence).run(
        output_directory=tmp_path/"backups",live_model_probe=lambda:True,sandbox_probe=lambda:True)
    assert report.release_eligible
    assert not report.failed and not report.skipped

def test_production_acceptance_fails_closed_on_failed_probe(tmp_path,monkeypatch):
    runtime,evidence=setup(tmp_path,monkeypatch)
    report=ProductionAcceptance(runtime,evidence_database=evidence).run(
        output_directory=tmp_path/"backups",live_model_probe=lambda:True,sandbox_probe=lambda:False)
    assert not report.release_eligible
    assert report.failed[0].name=="sandbox_runtime"

def test_production_acceptance_rejects_invalid_runtime(tmp_path):
    with pytest.raises(TypeError):
        ProductionAcceptance(object(),evidence_database=tmp_path/"evidence.sqlite")
