import pytest

from uri_core.research_plan import ResearchPlan, ResearchTopic


def topic(name="AI", questions=("What is new?",), urls=("https://example.org/paper",)):
    return ResearchTopic(name=name, subquestions=questions, source_urls=urls)


def test_plan_preserves_goal_topics_questions_and_candidate_sources():
    plan = ResearchPlan(
        goal="Compare current AI safety methods",
        topics=(
            topic("AI", ("What methods exist?", "What are their limits?")),
            topic("Robotics", ("Which safety controls apply?",),
                  ("https://robotics.example/spec",)),
        ),
        max_workers=3,
    )

    assert plan.goal == "Compare current AI safety methods"
    assert plan.max_workers == 3
    assert plan.sources_by_topic() == {
        "AI": ("https://example.org/paper",),
        "Robotics": ("https://robotics.example/spec",),
    }


@pytest.mark.parametrize("kwargs", [
    {"name": "", "subquestions": ("Q?",), "source_urls": ("https://a.example",)},
    {"name": "AI", "subquestions": (), "source_urls": ("https://a.example",)},
    {"name": "AI", "subquestions": ("Q?",), "source_urls": ()},
    {"name": "AI", "subquestions": ("Q?", " q? "), "source_urls": ("https://a.example",)},
    {"name": "AI", "subquestions": ("Q?",), "source_urls": ("http://a.example",)},
    {"name": "AI", "subquestions": ("Q?",), "source_urls": ("https://user:pass@a.example",)},
    {"name": "AI", "subquestions": ("Q?",), "source_urls": ("https://a.example:8443",)},
])
def test_topic_rejects_invalid_or_unsafe_fields(kwargs):
    with pytest.raises((TypeError, ValueError)):
        ResearchTopic(**kwargs)


def test_plan_rejects_empty_goal_topics_duplicate_names_and_invalid_worker_count():
    with pytest.raises(ValueError, match="goal"):
        ResearchPlan(" ", (topic(),))
    with pytest.raises(ValueError, match="topics"):
        ResearchPlan("Research", ())
    with pytest.raises(ValueError, match="unique"):
        ResearchPlan("Research", (topic("AI"), topic(" ai ", urls=("https://b.example",))))
    with pytest.raises(ValueError, match="between 1 and 16"):
        ResearchPlan("Research", (topic(),), max_workers=17)
    with pytest.raises(TypeError, match="integer"):
        ResearchPlan("Research", (topic(),), max_workers=True)


def test_plan_returns_fresh_source_mapping():
    plan = ResearchPlan("Research", (topic(),))
    mapping = plan.sources_by_topic()
    mapping["Injected"] = ("https://evil.example",)
    assert "Injected" not in plan.sources_by_topic()
