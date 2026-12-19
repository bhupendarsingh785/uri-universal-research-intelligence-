# Research plan contract

`uri_core.research_plan` provides immutable, validated plan objects for a human-reviewable research request.

A `ResearchPlan` requires a goal, one or more uniquely named `ResearchTopic` entries, and a bounded worker count. Each topic requires explicit sub-questions and candidate HTTPS source URLs. URLs with credentials, non-standard ports, or non-HTTPS schemes are rejected.

`sources_by_topic()` returns a fresh mapping that can be passed to `MultiTopicResearchRunner`.

**Important boundary:** a candidate URL is not an approved source. The injected acquisition fetcher must independently enforce its operator-reviewed host and terms policy. This contract does not fetch, crawl, parse, synthesize evidence, or claim that the research task is complete.
