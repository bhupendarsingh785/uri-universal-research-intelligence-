# URI self-improvement and automatic pull-request policy

**Status:** Approved operating policy; workflow implementation is in this branch. It is not a claim that URI already has an autonomous reasoning or code-generation agent.

## User-approved behavior

URI may prepare code improvements on a dedicated branch and automatically open or update a GitHub Pull Request after the configured verification job succeeds. The user explicitly approved automatic PR creation without asking for permission on every PR.

## Required lifecycle

1. Inspect the current repository, requirements, relevant code, tests, and open PRs before proposing a change.
2. Record the target requirement, expected behavior, design, risks, and acceptance criteria.
3. Work only on a dedicated branch under `uri/`; never commit proposed self-improvements directly to `main`.
4. Add or update implementation, documentation, and regression tests together.
5. Run whitespace checks, source compilation, and the complete available test suite.
6. If any check fails, do not open a PR as verified. Diagnose the root cause, fix it, add regression coverage, and rerun the checks.
7. After successful checks, automatically open a PR or report the existing PR for that branch.
8. Keep the PR open for review. Never auto-merge, auto-deploy, alter repository permissions, or bypass branch protection.

## Mandatory review areas

PR creation is automatic, but changes affecting authentication, authorization, secrets, workflow permissions, dependencies, data deletion/retention, external communications, financial actions, or production deployment must be explicitly highlighted for human review. Tests passing does not authorize these actions.

## Failure and recovery

- A failed or cancelled workflow must be reported as failed or incomplete; it must not create a success-labelled PR.
- A network/API failure must be visible and must not be treated as successful verification.
- Existing PRs should be updated/reused rather than creating duplicates.
- Preserve logs and test evidence. Never remove or weaken a failing test to obtain a green result.
- Keep changes small enough to inspect and revert.

## Current implementation boundary

The GitHub workflow in `.github/workflows/self-improvement-pr.yml` verifies pushes to `uri/**` branches and creates/updates a PR only after the verification job succeeds. It currently runs Python 3.12 checks (install, `git diff --check`, `compileall`, and full `pytest`). The existing core CI matrix remains responsible for Python 3.11, 3.12, and 3.13 on main/PR events.

This workflow is the guarded PR-delivery mechanism. It does not itself create ideas, conduct research, write code autonomously, understand all project requirements, or prove that generated changes are correct. Those autonomous research, planning, coding, evaluation, and repair capabilities remain separate implementation work.
