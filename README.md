# memory-correction-bench

Does an agent memory accept a correction? This repo measures **read-time entrenchment** in open-source
[Mem0](https://github.com/mem0ai/mem0) after its April-2026 ADD-only algorithm: stale memories and their
updates now coexist, and OSS search ranks them by relevance alone. Retrieval only, no LLM calls.

It continues [hipporag-entrenchment](https://github.com/shashwat01mishra/hipporag-entrenchment), which found
that a graph retriever (HippoRAG 2) resists corrections as stale copies accumulate.

- `PREREGISTRATION.md` — hypotheses and decision rules, committed before any run.
- `mcb/` — harness. Mem0's own code retrieves and scores. The harness stores raw messages with `add(infer=False)`, links entities by calling Mem0's private linker, and records the candidate pool through a pass-through hook on Mem0's scorer; arms re-rank that recorded pool offline.
- `RESULTS.md` — Study 1 (retrieval): PASS/FAIL against the preregistration, deviations, and the 2026-12-22 and 2026-12-11 corrections (read them first).
- `PREREGISTRATION_READER.md`, `mcb/reader.py`, `RUN_READER.md` — Study 2: do stale rankings turn into wrong answers? Status: run; the LLM judge failed its agreement gate, so no effect is reported.
- `results/` — figures and raw per-query outputs (`raw/*.jsonl.gz`: every candidate Mem0 scored, with its score components).
- `FIDELITY_PLAN.md`, `STUDY1_FIDELITY_NOTES.md`, `mcb/study1_fidelity.py`, `results/study1_fidelity/` — check of the offline ranking against Mem0's public `search()`: 947/947 queries match.
- `results/research_integrity_replay.md` — full Study 1 tables with the corrected D2 intervals beside the old ones.
- `DATA_ATTRIBUTION.md` — sources and licences of the LongMemEval (MIT) and MuSiQue (CC BY 4.0) text included here.

**Limits.** Study 1 is not Mem0's default setup: default `add()` has an LLM extract facts and links entities itself. The controlled swaps use small stores (20–27 memories), not the full corpus. See the limits in `RESULTS.md`.
