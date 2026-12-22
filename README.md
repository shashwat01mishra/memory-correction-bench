# memory-correction-bench

Does an agent memory accept a correction? This repo measures **read-time entrenchment** in open-source
[Mem0](https://github.com/mem0ai/mem0) 2.2.1: `add()` keeps a stale memory alongside its update, and search
ranks them by relevance alone.

## Main result

**When a fact changes, the outdated memory often ranks above its update.** On the 56 LongMemEval questions that ask
for the current value, it does so in **59 %** (95 % CI 46–71 %). The preregistered set of 70 questions gives 57 % [46, 69];
the split to 56 was made after the run.

**But the update is rarely missing: it is in the top 5 for 98 %** of those 56 questions (95–100 %). The problem is the order,
not retrieval. It is the top result in only 21 %.

![Three bar charts: how often stale evidence outranks the update, the same for controlled swaps, and the cost for temporal questions](results/fig_headline.png)

*Left panel: the preregistered 70 questions. A recency term lowers the stale-first rate, but it has a cost: on the 9 questions
asking for an earlier value, that value stays in the top 5 for 56 % instead of 89 %.*

### Limits

- **Ranking only, not answers.** A model that sees both memories with their dates may still answer correctly. Study 2 (reader) status: run; the LLM judge failed its agreement gate, so no effect is reported.
- **Not Mem0's default setup.** Study 1 stores raw messages with `add(infer=False)` and links entities by calling a private Mem0 function. Default `add()` has an LLM extract facts and links entities itself; that path is untested here.
- **Small stores in the controlled swaps** (middle panel): 20–27 memories each, not the full corpus.
- **One embedder** (MiniLM) and one Mem0 version.

`RESULTS.md` has the full results, including four failed predictions and two dated corrections.

## Related work

**[mem0 issue #7535](https://github.com/mem0ai/mem0/issues/7535) (3 October 2026) reported this problem first**, before this
repo existed. It showed that `score_and_rank` has no recency term, with a three-question reproduction. It also measured
answers, which this repo does not: sorting the same retrieved memories by date, with a one-line note, raised correct answers from 59 to 68 of 76.

**What this repo adds:**

- **How often it happens in ranking:** a rate with confidence intervals, under decision rules preregistered before the run.
- **The effect of repeated stale copies:** going from one old copy to three lowers the chance that the correction reaches the top 5 by 9.3 points [4.3, 15.0].
- **The cost of a recency fix** on questions about the past (small sample, n = 9).
- **A negative result:** merging similar memories by embedding similarity works on controlled copies but hurts on real chat.
- **Every candidate and score, per query,** so the rankings can be rechecked.

**Proposed fixes in Mem0:**

- [#7538](https://github.com/mem0ai/mem0/pull/7538) adds a recency term scaled across the candidates.
- [#8016](https://github.com/mem0ai/mem0/pull/8016) uses a discount based on each memory's own age, continued in [#8022](https://github.com/mem0ai/mem0/pull/8022).

All three were closed unmerged as of 22 December 2026; Mem0's bot closes pull requests until a maintainer accepts the linked issue.
The discussion of #7538 showed that candidate-based scaling lets a memory that is never returned change the order of those that are.
The rank-based recency term tested here, and in `pr/`, has the same weakness.

This repo continues [hipporag-entrenchment](https://github.com/shashwat01mishra/hipporag-entrenchment), which found
that a graph retriever (HippoRAG 2) resists corrections as stale copies accumulate.

## Contents

- `PREREGISTRATION.md` — hypotheses and decision rules, committed before any run.
- `mcb/` — harness. Mem0's own code retrieves and scores. The harness stores raw messages with `add(infer=False)`, links entities by calling Mem0's private linker, and records the candidate pool through a pass-through hook on Mem0's scorer; arms re-rank that recorded pool offline.
- `RESULTS.md` — Study 1 (retrieval): PASS/FAIL against the preregistration, deviations, and the 2026-12-22 and 2026-12-11 corrections (read them first).
- `PREREGISTRATION_READER.md`, `mcb/reader.py`, `RUN_READER.md` — Study 2: do stale rankings turn into wrong answers? Status: run; the LLM judge failed its agreement gate, so no effect is reported.
- `results/` — figures and raw per-query outputs (`raw/*.jsonl.gz`: every candidate Mem0 scored, with its score components).
- `FIDELITY_PLAN.md`, `STUDY1_FIDELITY_NOTES.md`, `mcb/study1_fidelity.py`, `results/study1_fidelity/` — check of the offline ranking against Mem0's public `search()`: 947/947 queries match.
- `results/research_integrity_replay.md` — full Study 1 tables with the corrected D2 intervals beside the old ones.
- `DATA_ATTRIBUTION.md` — sources and licences of the LongMemEval (MIT) and MuSiQue (CC BY 4.0) text included here.
