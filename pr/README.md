# Upstream contribution to Mem0 — not yet filed

**Status:** prepared, not submitted. Nothing here has been posted to mem0ai/mem0.

**AI disclosure:** this patch was written with Claude.

**Related:** [issue #7535](https://github.com/mem0ai/mem0/issues/7535) already reports the problem, and [#7538](https://github.com/mem0ai/mem0/pull/7538), [#8016](https://github.com/mem0ai/mem0/pull/8016) and [#8022](https://github.com/mem0ai/mem0/pull/8022) propose other fixes. Mem0 reviews a pull request only if it links an issue labelled `accepted`.

## Files

- `0001-feat-search-optional-recency_weight.patch` — against mem0 `50d6f44` (main, 2026-12-08). Apply with `git am`.
  - `mem0/utils/scoring.py`: `recency_scores()` + `recency_weight` argument to `score_and_rank` (default 0.0 = unchanged).
  - `mem0/configs/base.py`: `MemoryConfig.recency_weight` (default 0.0, must be ≥ 0).
  - `mem0/memory/main.py`: both sync and async search pass `self.config.recency_weight`.
  - `tests/utils/test_scoring.py`: 8 tests, written first and seen to fail.
  - `docs/open-source/configuration.mdx`: one accordion entry (Mem0 requires docs for public API changes).

## Checks run (2026-12-11)

- `tests/utils/test_scoring.py`: 29 passed (21 existing + 8 new). `tests/utils`: all pass. `tests/test_main.py`: 44 passed.
- `tests/test_memory.py`: 57 passed, 5 failed — the same 5 fail on unpatched `50d6f44` in this environment (optional LangChain deps); not caused by the patch.
- `ruff check` / `ruff format --check` at line length 120: clean.
- End-to-end: patched `Memory(recency_weight=0.3).search(top_k=5)` returns exactly the experiment's A3 top-5 on 10/10 LongMemEval KU questions.

## Design choices

- **Rank-based, not time-decay.** Recency is a memory's rank by `created_at` among the eligible candidates (newest = 1). It needs no half-life parameter and does not depend on how far apart in time memories are. Cost: a memory one second newer gets the full step over its neighbour. The term also depends on the candidate set: an extra candidate that is never returned can change the order of those that are.
- **Only eligible candidates are ranked** (semantic ≥ threshold). An irrelevant newer memory below the threshold cannot push the relevant update's recency below 1 (`test_below_threshold_candidates_do_not_shift_recency`).
- **`(combined + w·rec) / (1 + w)`** keeps scores in [0, 1], which other code and users may rely on, and gives exactly the ranking tested in the experiment.
- **Off by default.** Recency costs questions about the past: on the 9 knowledge-update questions that ask for an earlier value, w = 0.3 drops it from the top 5 in a third of cases (89 % → 56 %; see the correction in RESULTS.md). So it is opt-in.
- **Missing `created_at` counts as oldest**; timezone offsets are normalised to UTC; `Z` suffix handled for Python 3.9.
