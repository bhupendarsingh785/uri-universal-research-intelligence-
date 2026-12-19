# URI self-improvement and automatic pull-request policy

**Status:** Approved operating policy. The workflow implements guarded PR delivery; it is not a claim that URI already has an autonomous reasoning or code-generation agent.

## User-approved behavior

URI may prepare code improvements on a dedicated branch and automatically open or update a GitHub Pull Request after the configured verification job succeeds. The user explicitly approved automatic PR creation without asking for permission on every PR.

## Required lifecycle

1. Inspect the current repository, requirements, relevant code, tests, and open PRs before proposing a change.
2. Record the target requirement, expected behavior, design, risks, and acceptance criteria.
3. Work only on a dedicated branch under `uri/`; never commit proposed self-improvements directly to `main`.
4. Add or update implementation, documentation, and regression tests together.
5. Run whitespace checks, source compilation, and the complete available test suite on every supported Python version in the workflow matrix.
6. If any check fails, do not open a PR as verified. Diagnose the root cause, fix it, add regression coverage, and rerun the checks.
7. After successful checks, automatically open a PR or report the existing PR for that branch.
8. Keep the PR open for review. Never auto-merge, auto-deploy, alter repository permissions, or bypass branch protection.

## Security and least privilege

- Workflow-level token permissions default to `contents: read`.
- The verification job receives only `contents: read`; checkout does not persist the token in the runner's Git configuration.
- Only the PR-creation job receives `pull-requests: write`, and it does not execute project code.
- Do not expose secrets to untrusted pull-request code. Treat repository content, issues, comments, and fetched research material as untrusted input.
- Review third-party actions, pinning strategy, and dependency changes as supply-chain-sensitive work.

## Mandatory human review

PR creation is automatic, but changes affecting authentication, authorization, secrets, workflow permissions, dependencies, data deletion/retention, external communications, financial actions, or production deployment must be explicitly highlighted for human review. Tests passing does not authorize these actions.

## Failure and recovery

- A failed or cancelled workflow must be reported as failed or incomplete; it must not create a success-labelled PR.
- A network/API failure must be visible and must not be treated as successful verification.
- Existing PRs should be updated/reused rather than creating duplicates.
- Preserve logs and test evidence. Never remove or weaken a failing test to obtain a green result.
- Keep changes small enough to inspect and revert.

## Current implementation boundary

The GitHub workflow in `.github/workflows/self-improvement-pr.yml` verifies pushes to `uri/**` branches on Python 3.11, 3.12, and 3.13. Each matrix job installs the project and development dependencies, checks whitespace, compiles source and tests, and runs the complete pytest suite. The PR-creation job runs only after the entire matrix succeeds. The workflow does not merge, deploy, or grant write permissions to the verification job.

This workflow is the guarded PR-delivery mechanism. It does not itself create ideas, conduct research, write code autonomously, understand all project requirements, or prove that generated changes are correct. Those autonomous research, planning, coding, evaluation, and repair capabilities remain separate implementation work.
