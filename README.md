# memory-correction-bench

Does an agent memory accept a correction? This repo measures **read-time entrenchment** in open-source
[Mem0](https://github.com/mem0ai/mem0) after its April-2026 ADD-only algorithm: stale memories and their
updates now coexist, and OSS search ranks them by relevance alone. Retrieval only, no LLM calls.

It continues [hipporag-entrenchment](https://github.com/shashwat01mishra/hipporag-entrenchment), which found
that a graph retriever (HippoRAG 2) resists corrections as stale copies accumulate.

- `PREREGISTRATION.md` — hypotheses and decision rules, committed before any run.
- `mcb/` — harness. All retrieval decisions are Mem0's own code; arms re-rank the exact candidate pool Mem0 scored.
- `RESULTS.md` — Study 1 (retrieval): PASS/FAIL against the preregistration, declared deviations, and the 2026-12-11 correction (read it first).
- `PREREGISTRATION_READER.md`, `mcb/reader.py`, `RUN_READER.md` — Study 2: do stale rankings turn into wrong answers? Preregistered; not yet run.
- `results/` — figures and raw per-query outputs (`raw/*.jsonl.gz`: every candidate Mem0 scored, with its score components).
