# ScarTissue main guide

## Purpose

ScarTissue helps engineers diagnose simulated outages, retain verified operational lessons and evaluate deployments against approved rules. This guide defines how to work in this repository. The [project guide](docs/PROJECT_GUIDE.md) explains the implementation and its limitations.

## Before starting

1. Read [AGENTS.md](AGENTS.md), this guide and each folder's `agent.md` along the path you will change. Check the team agreement in [docs/TEAM_PROMPT.md](docs/TEAM_PROMPT.md) and the applicable ownership guidance in [CLAUDE.md](CLAUDE.md).
2. Inspect the branch, remote and current changes. This checkout has Part A under `backend/` and Part B under `Part-B/`. Other branches can place Part A under `Part-A/`. Confirm the layout before using commands or moving between branches.
3. Pick **one part** and state the intended result, affected files and verification. Split larger requests into independent, reviewable checkpoints. Finish one before starting the next.

## Work by part

| Part | Scope | Check before handing off |
|---|---|---|
| A · Memory and diagnosis | [backend](backend/agent.md) and [eval](eval/agent.md) | Check fixture validity, prompt evidence, provider boundaries and citations. Distinguish fake results from live results. |
| B · API and prevention | [Part B backend](Part-B/backend/agent.md) | Check persisted state, retry behavior, human approval and safe and risky deployments using an isolated test database. |
| B · Web workspace | [Part B frontend](Part-B/frontend/agent.md) | Check the API contract, type checking and affected user flows. |
| Shared documentation or contracts | `docs/`, root guidance and interfaces used by both parts | Check both sides for compatibility. Contract changes need joint review under the team agreement. |

Keep the two Python packages isolated. Both are called `app`. When another part needs work, record the dependency in the affected guide and handle it in a separate checkpoint. A jointly reviewed contract change can span the two implementations as one focused task.

## Every checkpoint

A checkpoint is a completed, reviewable unit of work on the selected part. Apply this checklist to documentation and implementation alike.

1. **Verify the result.** Run the relevant checks. Record what ran, what failed and what remains unverified. Never infer live behavior from a fake service.
2. **Update every affected guide.** Maintain the root `agent.md` and one `agent.md` in every project-owned folder, including new folders. Update the guide for each changed folder and any parent, dependent or overview guide whose instructions or behavior changed. Include the purpose, key files, constraints, verification steps and a brief current checkpoint note. Update [the project guide](docs/PROJECT_GUIDE.md) when the shared picture changes. Keep unrelated guides untouched.
3. **Review the commit.** Stage only the selected work and its guides by path. Inspect the staged diff, run `git diff --cached --check` and confirm that the checkpoint contains no secrets, generated dependencies, databases or unrelated edits.
4. **Commit and push every checkpoint.** Use a descriptive commit message and push the current feature branch to `origin`, setting its upstream on first push. The project owner has authorized routine checkpoint pushes. Keep `main` for reviewed merges. Never force-push or rewrite shared history to complete a checkpoint.
5. **Confirm the push.** Compare `git rev-parse HEAD` with the branch returned by `git ls-remote origin refs/heads/<branch>`. Report the branch, commit, checks and outstanding work. If a push fails, preserve the local commit, resolve the cause safely and retry. Report any remaining blocker and the unpushed commit explicitly.

Guides describe maintained project directories. Skip Git and tool internals, dependency trees, virtual environments, caches, installation metadata and generated build output. When moving a folder, move its guide and repair relative links.

Use synthetic incidents only. Keep keys in the server environment. Do not read or publish local secrets. The checkpoint instruction covers routine Git pushes only. Bulk provider spending, deleting remote banks or documents and destructive changes still require separate authorization.

## Current checkpoint

Phase 1.1 preserved the Part A sources, test configuration and existing evaluation report. Next, reconcile the two repository layouts.

Folder guides cover Part A, the Part B backend and the Part B frontend. The [project guide](docs/PROJECT_GUIDE.md) documents the local working tree, including implementation files that are still untracked on this branch. The two Python applications remain independent.
