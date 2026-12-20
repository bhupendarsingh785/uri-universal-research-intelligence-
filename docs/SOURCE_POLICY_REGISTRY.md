# Source policy registry

## Security model

URI denies acquisition by default. Discovery metadata, a provider-reported license label, robots directives, and a source's public availability are not legal authorization.

An operator-reviewed policy record must identify the provider, exact normalized host, terms URL, review timestamp, expiry, reviewer, decision, narrowly scoped permitted actions, permission basis, attribution obligation, and the provider's license claim (stored separately from the reviewed permission).

Actions are deliberately distinct: `metadata`, `full_text`, and `dataset`. Approval for one action does not authorize another. Policies expire and can be revoked. A new review for the same exact host supersedes the previous active decision, including an earlier approval when the new decision is denied. The event history is append-only and protected against SQL UPDATE/DELETE by database triggers; current state is a projection used for evaluation. Evaluation is exact-host and HTTPS-only, and fails closed when there is no active, approved, unexpired policy for the requested action.

## Important limits

- The registry is an auditable operator decision record, not a legal opinion or automated license interpreter.
- `provider_license_claim` is retained as an untrusted source claim. It never grants permission.
- A terms URL must be reviewed by a responsible operator; the code does not scrape or infer terms.
- Host approval is only one gate. The acquisition transport must still enforce URL policy, DNS/IP validation, pinned connections, quotas, and redirect refusal.
- A deployment must additionally apply outbound network egress controls; application checks are not a substitute for network isolation.
- This first version stores registry data in SQLite. Multi-user identity, signed approvals, dual control, policy migration, and external audit export remain future controls before multi-tenant production use.

## Example

```python
from datetime import datetime, timedelta, timezone
from uri_core.source_policy import (
    ReviewDecision, SourceAction, SourcePolicyRecord, SourcePolicyRegistry,
)

now = datetime.now(timezone.utc)
registry = SourcePolicyRegistry("uri-policy.sqlite3")
policy_id = registry.add(SourcePolicyRecord(
    provider="Example scholarly provider",
    host="api.example.org",
    terms_url="https://example.org/terms",
    reviewed_at=now,
    expires_at=now + timedelta(days=90),
    reviewed_by="operator-id",
    decision=ReviewDecision.APPROVED,
    allowed_actions=frozenset({SourceAction.METADATA}),
    permission_basis="Operator reviewed applicable terms; metadata-only scope.",
    provider_license_claim=None,
))
decision = registry.evaluate(
    url="https://api.example.org/works",
    action=SourceAction.METADATA,
)
assert decision["allowed"]
```

Do not add a host to the fetcher's transport allow-list merely because it appears in discovery. First review its policy and create a scoped record.
