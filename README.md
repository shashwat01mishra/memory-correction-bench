# memory-correction-bench

Does an agent memory accept a correction? This repo measures **read-time entrenchment** in open-source
[Mem0](https://github.com/mem0ai/mem0) after its April-2026 ADD-only algorithm: stale memories and their
updates now coexist, and OSS search ranks them by relevance alone. Retrieval only, no LLM calls.

It continues [hipporag-entrenchment](https://github.com/shashwat01mishra/hipporag-entrenchment), which found
that a graph retriever (HippoRAG 2) resists corrections as stale copies accumulate.

- `PREREGISTRATION.md` — hypotheses and decision rules, committed before any run.
- `mcb/` — harness. All retrieval decisions are Mem0's own code; arms re-rank the exact candidate pool Mem0 scored.
- `RESULTS.md` — PASS/FAIL against the preregistration, plus declared deviations and exploratory analyses.
- `results/` — figures and raw per-query outputs (`raw/*.jsonl.gz`: every candidate Mem0 scored, with its score components).
