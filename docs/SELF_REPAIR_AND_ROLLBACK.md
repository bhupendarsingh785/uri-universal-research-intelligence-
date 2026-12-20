# Approval-gated self-repair and rollback

SelfRepairPipeline is a controlled validation/promotion coordinator, not an autonomous production deployer.

1. It creates an immutable checkpoint copy of the base workspace and a SHA-256 file manifest.
2. It rejects symlinks and enforces a workspace byte limit.
3. It runs each supplied command as an argument vector in the configured digest-pinned, network-disabled Docker sandbox; no host-shell fallback exists.
4. It stops at the first failed or timed-out validation.
5. It requires an explicit approval callback to return exactly true before invoking the promotion callback.
6. If promotion fails, an injected rollback callback is invoked. Rollback failure and missing rollback support are explicit non-success states.
7. The original workspace is never modified by this pipeline; promotion/rollback callbacks are host-controlled and must be separately reviewed and tested.

It does not merge pull requests, mutate protected branches, deploy production, or assume that a callback's success proves deployment health. The host must implement promotion as a reviewable artifact/PR or a separately gated release, and rollback against a known-good checkpoint. End-to-end deployment rollback, credential isolation, adversarial sandbox escape testing and production fault injection remain required.
