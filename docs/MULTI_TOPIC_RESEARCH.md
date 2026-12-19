# Multi-topic research execution

`uri_core.research.MultiTopicResearchRunner` coordinates a batch of topics and configured source URLs.

## Behavior

- Accepts multiple research topics, each with one or more configured source URLs.
- Uses bounded concurrency (one to sixteen workers).
- Fetches a URL once per batch even when several topics refer to it.
- Preserves topic/source input order in its returned results.
- Isolates a failed source as a visible `NETWORK_ERROR` result; other sources continue.
- Delegates all network policy enforcement to the injected fetcher. Use `TextSourceFetcher` with an explicit `SourcePolicy`; this coordinator is not a crawler and does not authorize sources.

## Example

```python
from uri_core.acquisition import SourcePolicy, TextSourceFetcher
from uri_core.research import MultiTopicResearchRunner

policy = SourcePolicy(
    allowed_hosts=frozenset({"example.org"}),
    terms_reviewed_hosts=frozenset({"example.org"}),
)
runner = MultiTopicResearchRunner(TextSourceFetcher(policy), max_workers=2)
results = runner.run({
    "semiconductor materials": ["https://example.org/materials"],
    "robotics": ["https://example.org/robotics"],
})
```

Each returned item contains its topic, original source URL, and complete acquisition outcome. This is a coordination primitive, not yet a complete research planner, parser, evidence synthesizer, learning system, or creation workbench.
