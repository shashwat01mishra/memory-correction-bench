# Upstream contribution to Mem0 — not yet filed

**Status:** prepared, not submitted. Nothing here has been posted to mem0ai/mem0.

## Mem0's rules (from its `AGENTS.md`), which decide the order

1. **Issue first.** A PR that does not link an issue carrying the `accepted` label is closed by a bot within a minute. So the first public step is the issue below, not the PR.
2. **CLA.** You must sign Mem0's Contributor License Agreement yourself (the bot links it on your first PR). Nobody can sign for you.
3. **AI disclosure.** The PR template asks how the code was written. This patch was written with Claude; say so.
4. **"You must be able to explain every line of your diff without asking an AI tool. This is the one rule that does not bend."** Read the patch until you can.

## Files

- `0001-feat-search-optional-recency_weight.patch` — against mem0 `50d6f44` (main, 2026-12-08). Apply with `git am`.
  - `mem0/utils/scoring.py`: `recency_scores()` + `recency_weight` argument to `score_and_rank` (default 0.0 = unchanged).
  - `mem0/configs/base.py`: `MemoryConfig.recency_weight` (default 0.0, must be ≥ 0).
  - `mem0/memory/main.py`: both sync and async search pass `self.config.recency_weight`.
  - `tests/utils/test_scoring.py`: 8 tests, written first and seen to fail.
  - `docs/open-source/configuration.mdx`: one accordion entry (Mem0 requires docs for public API changes).
- `ISSUE_DRAFT.md` — the issue to open first.

## Checks run (2026-12-11)

- `tests/utils/test_scoring.py`: 29 passed (21 existing + 8 new). `tests/utils`: all pass. `tests/test_main.py`: 44 passed.
- `tests/test_memory.py`: 57 passed, 5 failed — the same 5 fail on unpatched `50d6f44` in this environment (optional LangChain deps); not caused by the patch.
- `ruff check` / `ruff format --check` at line length 120: clean.
- End-to-end: patched `Memory(recency_weight=0.3).search(top_k=5)` returns exactly the experiment's A3 top-5 on 10/10 LongMemEval KU questions.

## Design choices you should be able to defend

- **Rank-based, not time-decay.** Recency is a memory's rank by `created_at` among the eligible candidates (newest = 1). It needs no half-life parameter and does not depend on how far apart in time memories are. Cost: a memory one second newer gets the full step over its neighbour.
- **Only eligible candidates are ranked** (semantic ≥ threshold). An irrelevant newer memory below the threshold cannot push the relevant update's recency below 1 (`test_below_threshold_candidates_do_not_shift_recency`).
- **`(combined + w·rec) / (1 + w)`** keeps scores in [0, 1], which other code and users may rely on, and gives exactly the ranking tested in the experiment.
- **Off by default.** Recency costs questions about the past: on the 9 knowledge-update questions that ask for an earlier value, w = 0.3 drops it from the top 5 in a third of cases (89 % → 56 %; see the correction in RESULTS.md). So it is opt-in.
- **Missing `created_at` counts as oldest**; timezone offsets are normalised to UTC; `Z` suffix handled for Python 3.9.
