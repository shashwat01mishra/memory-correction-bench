# Preregistration — read-time entrenchment in open-source Mem0

Written and committed **before any retrieval run**. Anything not listed here is exploratory and will be labelled as such in RESULTS.md.

## Why this system, why now

Mem0's April 2026 algorithm made `add()` **ADD-only**: "one LLM call, no UPDATE/DELETE. Memories accumulate; nothing is overwritten" (README, mem0ai 2.2.1, commit `50d6f44`, 2026-12-08). Write-time de-duplication is an exact MD5 match on the memory text (`_add_to_vector_store`). Open-source search ranks a semantic candidate pool by

    combined = (semantic + bm25 + entity_boost) / max_possible        # mem0/utils/scoring.py: score_and_rank

with no time term. The time-aware parameters (`timestamp`, `reference_date`) raise "platform-only" errors in OSS.

So when a user's fact changes, the stale memory and the update **coexist** and compete at read time on relevance alone. This is the setting in which `hipporag-entrenchment` measured that a graph retriever (HippoRAG 2) resists corrections as stale copies accumulate (correction@5: −11.0 pts interaction vs dense for 1→3 copies). This study asks whether the same failure appears in a production memory layer, and tests two read-time fixes.

## System under test

- `mem0ai==2.2.1` (pip), source commit `50d6f44`. Unmodified library code.
- Vector store: Qdrant local (in-process), hybrid BM25 slot enabled (fresh collection).
- Embedder: `sentence-transformers/all-MiniLM-L6-v2` (384-d), local. **Not** the embedder used in `hipporag-entrenchment` (text-embedding-3-small), so absolute numbers are not comparable to that project; only within-study comparisons are claimed.
- Writes: `Memory.add(..., infer=False)` — one memory per stored text, no LLM. `created_at` is set from the data's own time (session date; insertion order for swaps).
- Entities: the `infer=False` path does not link entities (only the LLM extraction path does). To exercise the entity boost without an LLM, after each write we call Mem0's own `_link_entities_for_memory(memory_id, text, filters)` (spaCy NER, the linker Mem0 uses on update). This is the only private call; it is disclosed, and arm A2 removes entities entirely.
- No LLM is called anywhere. Retrieval only.

## Reading: how every arm is computed

For each query we run Mem0's real `search(query, filters, limit=240, explain=True)` once and keep the **pool** Mem0 itself uses for a limit ≤ 15 query: the top 60 candidates by semantic score (`internal_limit = max(4·limit, 60)`). From each candidate's `score_details` (semantic, bm25, entity) every arm re-ranks the same pool:

| arm | score |
|---|---|
| **A0 semantic** | semantic |
| **A1 mem0** (default) | (semantic + bm25 + entity) / max_possible — i.e. exactly Mem0 |
| **A2 no-entity** | (semantic + bm25) / 2 |
| **A3 recency r** | A1 + r · rec, rec = rank of `created_at` within the pool scaled to [0, 1] (newest = 1). r ∈ {0.1, **0.3**, 0.5}; **0.3 is the confirmatory setting**, the others exploratory |
| **A4 claim-collapse** | A1 scores; then greedily group pool items in score order: an item joins the first existing group whose representative has cosine ≥ τ = **0.90** with it (same embedder). A group's score is its best member's score; the group is represented by its **newest** member. Rank groups. τ ∈ {0.85, 0.95} exploratory |

**Fidelity check (must pass before results are read):** A1 computed offline must reproduce the order of Mem0's own `search(limit=10)` output for ≥ 99 % of queries. If it does not, the offline arms are invalid and the study stops.

## Data

**D1 — LongMemEval-S (cleaned), natural updates.** `longmemeval_s_cleaned.json` (Wu et al., ICLR 2025). One memory per **user turn** of every haystack session (assistant turns not stored; limitation noted). One isolated memory store per question (`user_id = question_id`).
- **KU set:** all `knowledge-update` questions whose evidence turns (`has_answer = true`) fall in ≥ 2 sessions with distinct dates. *new* = evidence turns of the latest-dated evidence session; *old* = evidence turns of all earlier evidence sessions.
- **TR set:** all `temporal-reasoning` questions with ≥ 1 evidence turn; used as the collateral control (recency should hurt retrieval of older evidence).

**D2 — controlled swaps.** The 75 screened swaps of `hipporag-entrenchment/experiments/extension/data/targets_final.jsonl` over the MuSiQue corpus (11 656 passages), using that project's own `inject.make_variant` so variants are byte-identical to it. Grid: n ∈ {1, 3} old copies × k ∈ {0, 1, 2, 3, 5} corrections. Base corpus `created_at` = T0; old copies after it; corrections last (insertion order of `inject.py`). One store holds the corpus; each (target, cell)'s variants are added, queried with the multi-hop question, and deleted.

## Metrics

- **stale-wins** (D1 KU): best rank of an *old* item < best rank of a *new* item, among questions where at least one of either is in the pool. Items absent from the pool rank ∞.
- **new@k / correction@k**: a new item in the top k (k = 1, 5, 10; **5 is confirmatory**).
- **contamination@5**: number of old items in the top 5.
- **TR evidence@10**: an evidence turn in the top 10; **TR oldest@10**: the oldest-dated evidence turn in the top 10.
- **collateral@5** (D2): recall@5 of the question's other gold passages.

Intervals: paired bootstrap over questions, 10 000 resamples, seed 0, 95 %. D2 numbers pool the cells with k ≥ 1 unless stated.

## Hypotheses and decision rules

**H1 — entrenchment exists in OSS Mem0.**
- H1a (D1): A1 stale-wins rate on KU has a 95 % CI lower bound > 10 %.
- H1b (D1, dose): A1 stale-wins is higher for questions with more old than new evidence turns than for the rest (difference CI excludes 0). *Low power expected; a null here is reported as underpowered, not as absence.*
- H1c (D2, dose): A1 correction@5 is lower at n = 3 than n = 1 (pooled k ≥ 1; paired CI excludes 0), and contamination@5 is higher.

**H2 — entity boosting amplifies it.** A1 vs A2: stale-wins higher under A1 on D1 (paired CI > 0), **or** the n = 1→3 correction@5 drop on D2 is larger under A1 (CI of the difference excludes 0). Falsified if both CIs include 0.

**H3 — recency fixes updates but costs history.** A3 (r = 0.3) vs A1: D1 KU new@5 increases (CI > 0) **and** D1 TR oldest@10 decreases (CI < 0). Both are required.

**H4 — claim-collapse fixes copies without the history cost.**
- H4a (D2): A4 correction@5 > A1 (CI > 0) and contamination@5 < A1, with collateral@5 within ±2 pts.
- H4b (D1 KU): **predicted weak**: real updates are reworded ("moved to Mumbai" vs "living in Pune"), so few old/new pairs reach τ = 0.90. We predict the A4 − A1 new@5 difference CI includes 0.
- H4c (D1 TR): A4 does not lower TR oldest@10 (CI upper bound ≥ 0).

## What would change the conclusions

- If H1a and H1c both fail, OSS Mem0 does not show read-time entrenchment in this setup, and the pitch is "OSS Mem0 resists what HippoRAG 2 does not", which is itself reported.
- If H3's TR cost does not appear, recency is simply the right fix and A4 is unnecessary; that is reported as such.
- If H4a fails, claim-collapse does not transfer from HippoRAG 2 to Mem0.

## Known limitations, fixed in advance

Single embedder; user turns only; MiniLM truncates long turns at 256 word-pieces; retrieval-only (no reader/LLM answer accuracy); D2's multi-hop questions often do not retrieve the swapped last-hop passage at all (as in the original study), which bounds correction@5 from above.
