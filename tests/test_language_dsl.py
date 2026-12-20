from __future__ import annotations

import pytest

from uri_core.language_dsl import (
    LANGUAGE_GRAMMAR, LANGUAGE_NAME, LANGUAGE_VERSION, LanguageSyntaxError,
    compile_research_plan, tokenize,
)


VALID = r'''
# URI Research Plan example
plan "Quantum foundations review" {
  workers 4;
  topic "Quantum entanglement" {
    ask "How is entanglement experimentally verified?";
    ask "What are the main loopholes in Bell tests?";
    source "https://arxiv.org";
    source "https://api.crossref.org";
  }
  topic "Quantum information" {
    ask "How is quantum information quantified?";
    source "https://europepmc.org";
  }
}
'''


def test_research_plan_dsl_compiles_to_validated_plan():
    plan = compile_research_plan(VALID)
    assert plan.goal == "Quantum foundations review"
    assert plan.max_workers == 4
    assert len(plan.topics) == 2
    assert plan.topics[0].subquestions[1].startswith("What are")
    assert plan.topics[0].source_urls == ("https://arxiv.org", "https://api.crossref.org")
    assert LANGUAGE_NAME == "URI Research Plan DSL"
    assert LANGUAGE_VERSION == "0.1.0"
    assert "program" in LANGUAGE_GRAMMAR


def test_dsl_supports_json_string_escapes_and_comments():
    source = r'''
    plan "Test \"quotes\"" {
      workers 1;
      topic "Topic" {
        ask "Line one\nline two";
        source "https://example.org";
      }
    }
    '''
    plan = compile_research_plan(source)
    assert plan.goal == 'Test "quotes"'
    assert plan.topics[0].subquestions == ("Line one\nline two",)


def test_dsl_rejects_invalid_syntax_with_line_and_column():
    with pytest.raises(LanguageSyntaxError, match="line"):
        compile_research_plan('plan "x" { workers 1; topic "x" { ask "q" source "https://a.org"; } }')


def test_dsl_rejects_invalid_source_urls_and_missing_required_fields():
    with pytest.raises(LanguageSyntaxError, match="HTTPS"):
        compile_research_plan('plan "x" { workers 1; topic "x" { ask "q"; source "http://example.org"; } }')
    with pytest.raises(LanguageSyntaxError, match="at least one sub-question"):
        compile_research_plan('plan "x" { workers 1; topic "x" { source "https://example.org"; } }')
    with pytest.raises(LanguageSyntaxError, match="at least one candidate source"):
        compile_research_plan('plan "x" { workers 1; topic "x" { ask "q"; } }')


def test_dsl_enforces_worker_topic_source_and_token_limits():
    with pytest.raises(LanguageSyntaxError, match="max_workers"):
        compile_research_plan('plan "x" { workers 99; topic "x" { ask "q"; source "https://example.org"; } }')
    with pytest.raises(ValueError, match="topic count"):
        compile_research_plan(VALID, max_topics=1)
    with pytest.raises(ValueError, match="character limit"):
        tokenize("x" * 100001)
    with pytest.raises(ValueError, match="token count"):
        tokenize('plan "x" { workers 1; }', max_tokens=2)


def test_dsl_never_evaluates_code_or_executes_network():
    malicious = 'plan "__import__(\\"os\\").system(\\"id\\")" { workers 1; topic "t" { ask "q"; source "https://example.org"; } }'
    plan = compile_research_plan(malicious)
    assert "__import__" in plan.goal


def test_dsl_executes_only_through_injected_policy_aware_runner():
    from uri_core.acquisition import AcquisitionResult, AcquisitionStatus
    from uri_core.language_dsl import execute_research_plan_dsl
    from uri_core.plan_runner import ResearchPlanRunner

    class Fetcher:
        def __init__(self):
            self.urls = []
        def fetch(self, url):
            self.urls.append(url)
            return AcquisitionResult(url=url, status=AcquisitionStatus.SUCCESS, text="metadata")

    fetcher = Fetcher()
    runner = ResearchPlanRunner(fetcher)
    results = execute_research_plan_dsl(VALID, runner)
    assert len(results) == 3
    assert len(fetcher.urls) == 3
    with pytest.raises(TypeError, match="ResearchPlanRunner"):
        execute_research_plan_dsl(VALID, object())
