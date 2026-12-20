# Provider-neutral model routing and failover

## Contract
ModelRoute wraps a provider adapter implementing the same structured request contract. ModelRouter selects routes by explicit capability and data-class policy, ordered by priority. A successful route resets its in-memory circuit state.

Failover is intentionally conservative:
- Only TimeoutError, ConnectionError and ModelProviderError with retryable=True can fall through to another route.
- OpenAI HTTP 429 and 5xx responses and transport failures are marked retryable; non-retryable provider responses, refusals, malformed structured output and business/schema errors do not fail over.
- Per-route circuit breakers open after a configurable number of transient failures and recover after a cooldown.
- No route may be used unless its configured data_classes explicitly include the router's data_class.

## Limitations
The router handles stateless structured inference requests only. It does not resume provider-specific conversations, tool sessions, streaming responses or side effects. Circuit state is in-memory and not shared between processes. It does not yet implement token/cost budgets, latency-aware routing, provider-specific adapters other than the existing OpenAI adapter, live provider contract tests, or regional/data-residency certification. Route policy labels are operator configuration, not a legal/compliance certification.

## Runtime integration

The Head Agent composition root accepts an explicitly configured callable through `model_complete`. A `ModelRouter` can be injected there so planner and specialist-creator requests share the same route policy. The default remains the existing OpenAI adapter; no provider is silently selected and no credentials are inferred.
