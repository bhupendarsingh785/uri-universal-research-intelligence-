"""Integrated URI runtime: Head Agent, research, evidence, claims and tools."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Mapping

from .acquisition import AcquisitionStatus, SourcePolicy
from .agent_tools import ToolDefinition
from .agents import ActionClass, AgentTask
from .head_runtime import HeadAgentRuntime, create_head_agent_runtime
from .health import HealthObservation
from .research_runtime import ResearchRuntime, create_research_runtime
from .service import EvidenceRegistry
from .source_policy import SourceAction, SourcePolicyRegistry
from .rate_limit import SQLiteRateLimiter
from .synthesis import ClaimRegistry, ClaimType, EvidenceRelation
from .language_dsl import execute_research_plan_dsl


@dataclass(frozen=True, slots=True)
class URISystemRuntime:
    head: HeadAgentRuntime
    research: ResearchRuntime
    evidence: EvidenceRegistry
    claims: ClaimRegistry
    source_policies: SourcePolicyRegistry
    rate_limiter: SQLiteRateLimiter | None


def _valid_search(args, kwargs) -> bool:
    return not args and set(kwargs) == {"query"} and isinstance(kwargs["query"], str)


def create_uri_system_runtime(
    *,
    database: str,
    model: str,
    acquisition_policy: SourcePolicy,
    discovery_email: str | None = None,
    openalex_api_key: str | None = None,
    pubmed_api_key: str | None = None,
    rate_limit_intervals: Mapping[str, float] | None = None,
    source_action: SourceAction = SourceAction.FULL_TEXT,
    resolver: Callable | None = None,
    executor_builder: Callable | None = None,
    approval_callback: Callable[[AgentTask], bool] | None = None,
    verifier: Callable[[AgentTask, object], bool] | None = None,
    api_key_env: str = "OPENAI_API_KEY",
) -> URISystemRuntime:
    """Build a single-database URI runtime with a central Head Agent.

    No model or research network request is made during construction. Every
    research fetch still passes through the SourcePolicyRegistry. Agent and
    evidence schemas use separate migration tables and can share this database.
    """
    if not isinstance(database, str) or not database.strip():
        raise ValueError("database must be a non-empty path")
    if rate_limit_intervals is not None and not isinstance(rate_limit_intervals, Mapping):
        raise TypeError("rate_limit_intervals must be a provider interval mapping or None")

    source_policies = SourcePolicyRegistry(database)
    evidence = EvidenceRegistry(database)
    claims = ClaimRegistry(evidence.store)
    limiter = (
        SQLiteRateLimiter(database, rate_limit_intervals)
        if rate_limit_intervals is not None else None
    )
    research = create_research_runtime(
        acquisition_policy=acquisition_policy,
        source_policy_registry=source_policies,
        source_action=source_action,
        resolver=resolver,
        discovery_email=discovery_email,
        openalex_api_key=openalex_api_key,
        pubmed_api_key=pubmed_api_key,
        rate_limiter=limiter,
    )
    head = create_head_agent_runtime(
        database=database,
        model=model,
        executor_builder=executor_builder,
        approval_callback=approval_callback,
        verifier=verifier,
        api_key_env=api_key_env,
    )

    def run_research_dsl(*, source: str):
        results = execute_research_plan_dsl(source, research.runner)
        persisted = evidence.ingest_research_results(results)
        return {
            "results": [{
                "topic": item.topic,
                "source_url": item.source_url,
                "status": item.acquisition.status.value,
                "http_status": item.acquisition.http_status,
                "content_type": item.acquisition.content_type,
                "bytes_received": item.acquisition.bytes_received,
                "detail": item.acquisition.detail,
            } for item in results],
            "persisted": persisted,
        }

    def health_report():
        head.head.inspect_health(head.health)
        report = head.health.run()
        return {
            "status": report.status.value,
            "generated_at": report.generated_at.isoformat(),
            "checks": [{
                "component": item.component,
                "status": item.status.value,
                "summary": item.summary,
                "details": item.details,
            } for item in report.results],
        }

    head.health.register(
        "evidence_store_integrity",
        lambda: HealthObservation(evidence.store.verify_integrity(), "SQLite evidence integrity check"),
    )

    head.tools.register(ToolDefinition(
        "research.execute_dsl",
        "Compile and execute a URI Research Plan DSL document through the policy-enforced research runner, then persist accepted evidence.",
        ActionClass.RESEARCH,
        run_research_dsl,
        input_validator=lambda args, kwargs: not args and set(kwargs) == {"source"}
            and isinstance(kwargs["source"], str) and bool(kwargs["source"].strip()),
        output_validator=lambda result: isinstance(result, dict) and "results" in result and "persisted" in result,
    ))
    head.tools.register(ToolDefinition(
        "evidence.versions",
        "Read the immutable version history for an evidence record.",
        ActionClass.READ,
        lambda *, record_id: evidence.versions(record_id),
        input_validator=lambda args, kwargs: not args and set(kwargs) == {"record_id"}
            and isinstance(kwargs["record_id"], int) and not isinstance(kwargs["record_id"], bool),
        output_validator=lambda result: isinstance(result, list),
    ))
    head.tools.register(ToolDefinition(
        "claims.search",
        "Search the lexical claim registry.",
        ActionClass.READ,
        lambda *, query: claims.search(query),
        input_validator=_valid_search,
        output_validator=lambda result: isinstance(result, tuple),
    ))
    head.tools.register(ToolDefinition(
        "claims.get",
        "Read one claim with its citations, verification history and conflicts.",
        ActionClass.READ,
        lambda *, claim_id: claims.get(claim_id),
        input_validator=lambda args, kwargs: not args and set(kwargs) == {"claim_id"}
            and isinstance(kwargs["claim_id"], int) and not isinstance(kwargs["claim_id"], bool),
        output_validator=lambda result: isinstance(result, dict),
    ))
    head.tools.register(ToolDefinition(
        "claims.create",
        "Create a typed, uncertainty-aware research claim.",
        ActionClass.CREATE_ARTIFACT,
        lambda *, text, claim_type="fact", confidence=None, uncertainty_note=None: claims.create_claim(
            text, claim_type=ClaimType(claim_type), confidence=confidence,
            uncertainty_note=uncertainty_note,
        ),
        input_validator=lambda args, kwargs: not args and "text" in kwargs and isinstance(kwargs["text"], str),
        output_validator=lambda result: isinstance(result, int) and result > 0,
    ))
    head.tools.register(ToolDefinition(
        "claims.link_evidence",
        "Link a claim to an exact immutable evidence version and optional exact quote span.",
        ActionClass.CREATE_ARTIFACT,
        lambda *, claim_id, evidence_record_id, evidence_version, relation="supports",
               quote=None, start_offset=None, end_offset=None: claims.link_evidence(
            claim_id, evidence_record_id, evidence_version,
            relation=EvidenceRelation(relation), quote=quote,
            start_offset=start_offset, end_offset=end_offset,
        ),
        input_validator=lambda args, kwargs: not args and {
            "claim_id", "evidence_record_id", "evidence_version"
        }.issubset(kwargs),
        output_validator=lambda result: isinstance(result, int) and result > 0,
    ))
    head.tools.register(ToolDefinition(
        "system.health",
        "Inspect registered URI subsystem health probes.",
        ActionClass.READ,
        health_report,
        input_validator=lambda args, kwargs: not args and not kwargs,
        output_validator=lambda result: isinstance(result, dict) and "status" in result,
    ))
    return URISystemRuntime(
        head=head, research=research, evidence=evidence, claims=claims,
        source_policies=source_policies, rate_limiter=limiter,
    )
