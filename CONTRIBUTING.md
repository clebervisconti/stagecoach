# Contributing to stagecoach

## Flow

1. **Open an issue first.** GitHub Issues are the source of truth. Use one of the issue templates (bug, feature or user story, chore). Do not start a pull request without a linked issue.
2. **Branch from the latest `main`.** Create a fresh, short-lived branch for the issue. Do not reuse long-lived branches that are open for other work, and do not touch unrelated open branches.
3. **Use conventional commits:** `feat:`, `fix:`, `docs:`, `chore:`, `ci:`, `refactor:`, `test:`, etc.
4. **Open a pull request** that fills in the PR template and links the issue with `Closes #N`.
5. **Wait for CI** on GitHub-hosted runners (this repository does not use LION). See the CI workflow for details.
6. **Do not merge until Cleber says go.** Green CI is necessary, not sufficient.

## Labels

Apply the standard labels to issues and PRs:

- Type: `type:bug`, `type:feature`, `type:chore`, `type:docs`, `type:security`
- Priority: `priority:P0` (most urgent) to `priority:P3`
- Status: `status:blocked`, `status:needs-decision`
- Area: `area:ci`, `area:ui`
- `needs-visual-approval`

Existing repository labels stay in place and can be used alongside these.

## UI changes

Link the Paper frame in the PR. If a visual check is required, add the `needs-visual-approval` label and wait for that approval before merging.

## Secrets

Never put secrets, tokens, credentials, or private keys in issues, PRs, commits, or the tree. If one leaks, report it so it can be rotated; removing it from the code is not enough.
