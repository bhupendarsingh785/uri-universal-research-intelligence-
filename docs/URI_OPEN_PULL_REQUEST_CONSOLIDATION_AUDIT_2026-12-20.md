# URI Open Pull Request Consolidation Audit — 2026-12-20

**Audited candidate:** `uri/head-agent-orchestration-v1`  
**Candidate head at audit:** `1e62a5401b6400228fc9ac2a5cd16dbcefa625d9`  
**Primary integration PR:** [#9](https://github.com/bhupendarsingh785/uri-universal-research-intelligence-/pull/9)

## Why this audit exists

Several earlier URI pull requests remain open. Before further implementation or merge, their scope must be reconciled to prevent lost requirements, duplicate implementations and accidental closure of unreviewed work.

## PR inventory

| PR | Scope | Live state | Candidate-branch relationship |
|---|---|---|---|
| #1 | Initial guarded self-improvement PR workflow | Open, not merged; based on older main commit `b88572e...` | Superseded by the hardened opt-in PR-delivery job now integrated into PR #9's CI workflow. |
| #2 | Hardened self-improvement PR workflow and policy | Open, not merged; based on older main commit `b88572e...`; GitHub reports mergeability state `dirty` | Its guarded PR-delivery behavior is now integrated into PR #9's CI as an opt-in final job. |
| #4 | Master execution-control plan, requirements and language workbench | Open draft, not merged | All file paths from its PR tree are present in PR #9's candidate tree; many are subsequently changed/extended. |
| #5 | Redirect hardening for scholarly discovery | Open draft, not merged | All file paths from its PR tree are present in PR #9's candidate tree; discovery code/tests have later changes. |
| #6 | CI quality and supply-chain hardening | Open draft, not merged | Its CI path is present but superseded by the newer CI workflow in PR #9. |
| #7 | Evidence immutability and SQLite migrations | Open draft, not merged | All file paths from its PR tree are present in PR #9's candidate tree; several source/docs/tests have later changes. |
| #8 | Mandatory source-policy runtime and scientific ingestion | Open draft, not merged | All file paths from its PR tree are present in PR #9's candidate tree; several files have later changes. |
| #9 | Head Agent, durable tasks, workers, routing, evidence and repair | Open draft, not merged | Primary integration candidate; includes the current additive work. |

## Verification method and interpretation

- Queried live metadata for PRs #1, #2 and #4–#9, including base/head refs and mergeability.
- Retrieved changed-file lists for PRs #1, #2 and #4–#8.
- Compared the complete Git trees for PR #4–#8 head commits with the PR #9 candidate tree.
- No file path from PR #4–#8 was absent from the PR #9 candidate tree. Some files have identical blob IDs; many are later revisions. This is path-level coverage, not proof that every earlier PR's intent is semantically identical or that its old PR should be merged.
- PR #1 and #2 contain separate self-improvement workflow paths absent from the old PR #9 snapshot. Their guarded PR-delivery concept has now been ported into PR #9 as a job that runs only when `URI_AUTO_PR_ENABLED=true` and only after all verification jobs succeed.

## Required governance

- Do not merge PR #1–#9 automatically.
- Do not close older PRs merely because their file paths appear in PR #9. Close them only after the primary integration PR is reviewed and merged, or after explicit maintainer approval.
- Keep PR #9 draft until the owner approves review/merge readiness.
- The automatic PR-creation job is disabled by default. It requires the repository variable `URI_AUTO_PR_ENABLED=true` and the GitHub setting that permits Actions to create PRs.
- Live repository inspection found `main` branch protection disabled and no repository rulesets. Configure required checks and review before production-bound merge.

## Open questions that require repository-owner action

1. Enable main-branch protection/rulesets and select required checks.
2. Decide whether PR #9 is the intended consolidation target for PR #4–#8; current tree inspection indicates broad path coverage but does not replace code review.
3. After PR #9 is merged, close PRs #4–#8 as superseded only if their requirements are confirmed included.
4. Decide whether to enable the opt-in automatic PR-creation setting after reviewing the permission model.
5. Review the old-base PRs #1 and #2 and close as superseded only after confirming the integrated workflow is accepted.

No PR was merged, closed, or force-updated during this audit.
