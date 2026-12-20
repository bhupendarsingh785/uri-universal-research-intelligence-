"""URI core: source-grounded research evidence primitives."""

from .models import EvidenceRecord, EvidenceStatus
from .service import EvidenceRegistry
from .quality import EvidenceCompleteness, assess_completeness
from .acquisition import AcquisitionResult, AcquisitionStatus, SourcePolicy, TextSourceFetcher
from .research_plan import ResearchPlan, ResearchTopic
from .research import MultiTopicResearchRunner, TopicSourceResult
from .plan_runner import ResearchPlanRunner
from .research_runtime import ResearchRuntime, create_research_runtime
from .scientific_ingest import (DatasetManifest, IngestionLimits, IngestionResult, IngestionStatus, ScientificIngestor)
from .discovery import (
    DiscoveredSource, CrossrefProvider, ArxivProvider, EuropePMCProvider,
    OpenAlexProvider, PubMedProvider, SourceDiscovery,
)
from .source_policy import SourceAction, ReviewDecision, SourcePolicyRecord, SourcePolicyRegistry
from .rate_limit import SQLiteRateLimiter
from .discovery_gateway import DiscoveryGateway, create_policy_enforced_discovery
from .agents import (ActionClass, AgentFactory, AgentRecord, AgentRegistry, AgentResult, AgentSpec, AgentState, AgentTask, ApprovalRequired, Capability, HeadAgent, TaskCancellationToken, TaskCancelled)
from .agent_store import SQLiteAgentStore
from .agent_tools import ToolDefinition, ToolRegistry
from .model_planner import StructuredPlanner, TASK_PLAN_SCHEMA
from .agent_creator import StructuredAgentCreator, AGENT_SPEC_SCHEMA
from .sandbox import DockerSandboxRunner, SandboxConfig, SandboxResult, SandboxUnavailable
from .health import HealthMonitor, HealthObservation, HealthReport, HealthResult, HealthStatus
from .openai_adapter import ModelProviderError, OpenAIResponsesClient
from .head_runtime import HeadAgentRuntime, create_head_agent_runtime
from .synthesis import ClaimRegistry, ClaimType, EvidenceRelation, VerificationStatus
from .language_dsl import LANGUAGE_GRAMMAR, LANGUAGE_NAME, LANGUAGE_VERSION, LanguageSyntaxError, compile_research_plan, execute_research_plan_dsl, tokenize
from .parallel import ParallelHeadAgent
from .run_status import TaskRunSummary, summarize_task_run
from .worker_queue import LeaseLost, PersistentWorker, SQLiteWorkerQueue, WorkerLease
from .model_router import ModelRoute, ModelRouter, ModelRoutingError
from .semantic_verifier import SemanticAssessment, SemanticClaimVerifier
from .repair import RepairResult, SelfRepairPipeline
from .acceptance import AcceptanceCheck, AcceptanceReport, ProductionAcceptance
from .postgres_queue import PostgresWorkerQueue
from .gemini_adapter import GeminiGenerateContentClient

__all__ = [
    "EvidenceRecord", "EvidenceStatus", "EvidenceRegistry",
    "EvidenceCompleteness", "assess_completeness", "AcquisitionResult",
    "AcquisitionStatus", "SourcePolicy", "TextSourceFetcher", "ResearchPlan",
    "ResearchTopic", "MultiTopicResearchRunner", "TopicSourceResult",
    "ResearchPlanRunner", "ResearchRuntime", "create_research_runtime",
    "DatasetManifest", "IngestionLimits", "IngestionResult", "IngestionStatus",
    "ScientificIngestor", "DiscoveredSource", "CrossrefProvider", "ArxivProvider",
    "EuropePMCProvider", "OpenAlexProvider", "PubMedProvider", "SourceDiscovery",
    "SourceAction", "ReviewDecision", "SourcePolicyRecord", "SourcePolicyRegistry",
    "SQLiteRateLimiter", "DiscoveryGateway", "create_policy_enforced_discovery",
    "ActionClass", "AgentFactory", "AgentRecord", "AgentRegistry", "AgentResult",
    "AgentSpec", "AgentState", "AgentTask", "ApprovalRequired", "Capability",
    "HeadAgent", "TaskCancellationToken", "TaskCancelled", "SQLiteAgentStore",
    "ToolDefinition", "ToolRegistry", "StructuredPlanner", "TASK_PLAN_SCHEMA",
    "StructuredAgentCreator", "AGENT_SPEC_SCHEMA", "DockerSandboxRunner",
    "SandboxConfig", "SandboxResult", "SandboxUnavailable", "HealthMonitor",
    "HealthObservation", "HealthReport", "HealthResult", "HealthStatus",
    "ModelProviderError", "OpenAIResponsesClient", "HeadAgentRuntime",
    "create_head_agent_runtime", "ClaimRegistry", "ClaimType", "EvidenceRelation",
    "VerificationStatus", "LANGUAGE_GRAMMAR", "LANGUAGE_NAME", "LANGUAGE_VERSION",
    "LanguageSyntaxError", "compile_research_plan", "execute_research_plan_dsl",
    "tokenize", "ParallelHeadAgent", "TaskRunSummary", "summarize_task_run",
    "LeaseLost", "PersistentWorker", "SQLiteWorkerQueue", "WorkerLease",
    "ModelRoute", "ModelRouter", "ModelRoutingError",
    "SemanticAssessment", "SemanticClaimVerifier",
    "RepairResult", "SelfRepairPipeline",
    "AcceptanceCheck", "AcceptanceReport", "ProductionAcceptance",
    "PostgresWorkerQueue", "GeminiGenerateContentClient",
]
