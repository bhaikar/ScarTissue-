# Shared documentation

## Purpose

`TEAM_PROMPT.md` records the team's target architecture, ownership and shared contracts. `PROJECT_GUIDE.md` describes the reviewed working tree, setup, API and known limitations. Use the [main guide](../agent.md) for the standing workflow.

## Checkpoint

Phase 1.4 verified a separate `.venv` in each backend with Python 3.12.10. Each interpreter imports its own `app`. Both dependency checks passed.

Check headings, relative links, commands and route descriptions against the implementation. Update affected guides in the same commit, then push and verify the checkpoint.
