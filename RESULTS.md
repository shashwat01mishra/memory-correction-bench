# Results — read-time entrenchment in open-source Mem0

Preregistration: commit `3d30832` (pushed 2026-12-10 21:48 IST, before any data was loaded). Run 2026-12-10/11. `mem0ai 2.2.1` (source `50d6f44`), Qdrant local, `all-MiniLM-L6-v2`, no LLM calls. Every number below is from `work/lme.jsonl` (197 questions) and `work/swaps.jsonl` (750 query cells), produced by `mcb/run_lme.py` and `mcb/run_swaps.py` and summarised by `mcb/report.py`. Intervals: paired bootstrap over questions, 10 000 resamples, seed 0.

> ## Correction — 2026-12-11 (read this first)
>
> **The preregistered stale-wins metric was mis-specified for 14 of the 70 knowledge-update questions.** It treated the latest-dated evidence as the answer for every question, but LongMemEval's knowledge-update category also contains questions that ask for the **earlier** value ("What was my *previous* personal best?", "*before* I got the Air Fryer": 9 questions) or need **both** values ("How often previously? How often now?": 5). For those, the older evidence ranking first is not a failure. The error was found while designing the reader study, not by inspecting rankings.
>
> **Fix:** every KU question was labelled CURRENT / PAST / BOTH from its wording and gold answer only, and the labels were committed and pushed (`95ccd8b`, `results/ku_labels.json`) **before** re-analysis. The tables below are unchanged as originally run; the corrected numbers are these:
>
> | arm | CURRENT (n = 56): stale-wins | CURRENT: update at top-1 | CURRENT: update in top-5 | PAST (n = 9): earlier value in top-5 |
> |---|---|---|---|---|
> | A0 semantic | 58.9 [46.4, 71.4] | 17.9 [8.9, 28.6] | 73.2 [60.7, 83.9] | 55.6 [22.2, 88.9] |
> | **A1 Mem0** | **58.9 [46.4, 71.4]** | **21.4 [10.7, 32.1]** | 98.2 [94.6, 100.0] | **88.9 [66.7, 100.0]** |
> | A2 no entity | 58.9 [46.4, 71.4] | 17.9 [8.9, 28.6] | 89.3 [80.4, 96.4] | 88.9 [66.7, 100.0] |
> | A3 recency 0.1 | 30.4 [17.9, 42.9] | 37.5 [25.0, 50.0] | 98.2 [94.6, 100.0] | 88.9 [66.7, 100.0] |
> | **A3 recency 0.3** | **12.5 [5.4, 21.4]** | **50.0 [37.5, 62.5]** | 98.2 [94.6, 100.0] | **55.6 [22.2, 88.9]** |
> | A3 recency 0.5 | 7.1 [1.8, 14.3] | 50.0 [37.5, 62.5] | 98.2 [94.6, 100.0] | 44.4 [11.1, 77.8] |
> | A4 collapse 0.90 | 58.9 [46.4, 71.4] | 21.4 [10.7, 32.1] | 94.6 [87.5, 100.0] | 88.9 [66.7, 100.0] |
>
> Paired, A3 (0.3) − A1: CURRENT stale-wins −46.4 pts [−58.9, −33.9]; CURRENT top-1 +28.6 [+16.1, +41.1]; **PAST earlier-value-in-top-5 −33.3 [−66.7, 0.0]**. Entity boost on CURRENT: 0.0 [−5.4, +5.4].
>
> **What changes in the conclusions.** H1a (entrenchment exists) holds and slightly strengthens: 58.9 % on the questions where it is the right metric. H2 is unchanged (fail). **The cost of recency was understated.** The temporal-reasoning control (−3.9 pts) was the wrong place to look; on the knowledge-update questions that ask for the earlier value, recency 0.3 drops it from Mem0's top 5 in a third of cases (n = 9, wide interval). Recency is a real trade-off, not a near-free fix, and the "one paragraph" summary below overstates it. The controlled swaps (D2) are unaffected.

![headline](results/fig_headline.png)

## In one paragraph (as originally written — see the correction above)

When a user's fact changes, open-source Mem0 keeps both versions (ADD-only since April 2026) and ranks them by relevance alone. On LongMemEval's natural knowledge updates, **the outdated statement outranks the update in 57 % of questions** [46, 69], and the update is Mem0's single top result only 24 % of the time. On controlled swaps, **each extra stale copy costs corrections** (correction@5 −9.3 pts from 1 to 3 copies [−12.7, −6.3]), a penalty of the same size as the one measured for HippoRAG 2 (−11.7) in `hipporag-entrenchment`. A one-line recency term in `score_and_rank` (weight 0.3) cuts stale-wins to 16 % [7, 24] and doubles the update's top-1 rate (24 % → 47 %), at a borderline cost to retrieving the *oldest* evidence for temporal questions (−3.9 pts [−7.9, 0.0]). Entity boosting, which I predicted would amplify the effect, does not. Claim-collapse removes stale copies on controlled data but fails on real chat data, because near-duplicate turns are not the same claim.

## Fidelity

The offline re-ranking reproduces Mem0's own `search(top_k=10)` output for **197 / 197** LongMemEval queries and **750 / 750** swap cells. Every arm therefore re-ranks exactly the candidate pool and score components Mem0 computed.

## Deviation from the preregistration (declared)

**D2 store.** The preregistration specified one store holding the full MuSiQue corpus (11 656 passages). Mem0's entity linker looks up existing entities with a filtered scroll; under local (in-process) Qdrant that scroll scans every stored point, so cost grows quadratically with store size and the full corpus was infeasible here. A Qdrant server (which indexes payloads) could not be installed in this environment. **D2 was therefore run with one store per question holding that question's own 20-paragraph MuSiQue context plus the injected variants.** This makes retrieval easier than in the full-corpus setting; absolute correction@5 is not comparable to `hipporag-entrenchment`. The within-study comparisons (n = 1 vs 3, arm vs arm) are unaffected. D1 ran exactly as preregistered (one isolated store per question).

No other deviation. Hypotheses, metrics, arms, thresholds and decision rules are as written.

## Verdicts

| | hypothesis | result | verdict |
|---|---|---|---|
| **H1a** | stale-wins on KU has CI lower bound > 10 % | **57.1 %** [45.7, 68.6], n = 70 | **PASS** |
| **H1b** | more old than new evidence → more stale-wins | only 2 of 70 questions have more old than new evidence turns | **untestable** |
| **H1c** | correction@5 lower at n = 3 than n = 1 | **−9.3 pts** [−12.7, −6.3]; contamination@5 +0.4 [+0.3, +0.5] | **PASS** |
| **H2** | entity boost amplifies entrenchment | D1 stale-wins A1 − A2: 0.0 pts [−4.3, +4.3]; D2 copy-penalty A1 − A2: +1.7 pts [−1.0, +4.3] (entities slightly *reduce* the penalty) | **FAIL** — both CIs include 0 |
| **H3** | recency 0.3 raises KU new@5 **and** lowers TR oldest@10 | KU new@5: 0.0 pts [0.0, 0.0] (both arms 95.7 %, ceiling); TR oldest@10: −3.9 pts [−7.9, 0.0] | **FAIL** as written — see below |
| **H4a** | collapse: correction@5 ↑, contamination ↓, collateral within ±2 pts | correction@5 +4.5 [+2.8, +6.2]; contamination −0.5 [−0.6, −0.5]; collateral **+3.8** [+2.4, +5.3] | **FAIL** on the collateral bound only (in the beneficial direction) |
| **H4b** | collapse does little on real KU (predicted) | new@5 −4.3 pts [−10.0, 0.0] | **PASS** (prediction held; the direction is negative) |
| **H4c** | collapse does not lower TR oldest@10 | −3.1 pts [−6.3, −0.8] | **FAIL** |

Score: 3 pass (H1a, H1c, H4b), 4 fail (H2, H3, H4a, H4c), 1 untestable (H1b).

### What the failures mean

**H2 — my mechanism story was wrong.** I expected entity linking to behave like HippoRAG 2's PageRank: stale copies sharing an entity reinforce each other. They don't. Mem0's entity boost is a per-memory *max* over entity matches (`_compute_entity_boosts`), not a sum over neighbours, so it does not accumulate with copies. The entrenchment comes from the absence of any time signal plus more copies being more lottery tickets in the top k — the semantic-only arm shows it too (D2 copy penalty −5.7 [−8.3, −3.3]; D1 stale-wins 55.7 %).

**H3 — the rule I wrote measured the wrong thing.** The update is already in Mem0's top 5 for 95.7 % of KU questions, so new@5 had no room to rise (ceiling). The failure is in the update's *rank*, not its presence, which the same run's preregistered metrics show directly: recency 0.3 takes **stale-wins 57.1 % → 15.7 %** and **new@1 24.3 % → 47.1 %**. The cost side (TR oldest@10 −3.9 [−7.9, 0.0]) sits exactly on the boundary of the rule. Verdict stays FAIL as written; the honest reading is "large benefit to ranking, small and borderline cost to history". At r = 0.5 the cost is clearer (85.8 % → 78.0 %).

**H4a/H4c — collapse works on controlled copies and breaks on real chat.** On swaps, collapse almost eliminates stale copies from the top 5 (contamination 0.5 → 0.0) and removes most of the copy penalty (−2.3 [−4.3, −0.7] vs −9.3). It frees slots, which is why other gold passages *rise* (+3.8) and why H4a fails only on a symmetric bound. On LongMemEval it hurts: the haystacks contain near-duplicate turns such as *"I'm getting ready for a charity 5K run…"* and *"I'm training for another charity 5K run…"* (cosine ≥ 0.90) of which only one states the fact. Collapse groups them and keeps the newest, which is sometimes the filler turn. **High embedding similarity is not "same claim".** A collapse rule needs a claim-level key (subject, attribute), not a cosine threshold.

## Tables

### D1 — LongMemEval-S cleaned (70 knowledge-update, 127 temporal-reasoning)

| arm | KU stale-wins | KU new@1 | KU new@5 | KU new@10 | TR evidence@10 | TR oldest@10 |
|---|---|---|---|---|---|---|
| A0 semantic | 55.7 [44.3, 67.1] | 21.4 [12.9, 31.4] | 74.3 [64.3, 84.3] | 92.9 [85.7, 98.6] | 80.3 [73.2, 86.6] | 72.4 [64.6, 79.5] |
| **A1 Mem0** | **57.1 [45.7, 68.6]** | **24.3 [14.3, 34.3]** | 95.7 [90.0, 100.0] | 98.6 [95.7, 100.0] | 92.1 [87.4, 96.9] | 85.8 [79.5, 91.3] |
| A2 no entity | 57.1 [45.7, 68.6] | 21.4 [12.9, 31.4] | 88.6 [80.0, 95.7] | 100.0 [100.0, 100.0] | 91.3 [85.8, 96.1] | 85.8 [79.5, 91.3] |
| A3 recency 0.1 | 32.9 [21.4, 44.3] | 37.1 [25.7, 48.6] | 95.7 [90.0, 100.0] | 100.0 [100.0, 100.0] | 92.1 [87.4, 96.9] | 85.8 [79.5, 91.3] |
| **A3 recency 0.3** | **15.7 [7.1, 24.3]** | **47.1 [35.7, 58.6]** | 95.7 [90.0, 100.0] | 100.0 [100.0, 100.0] | 92.9 [88.2, 96.9] | 81.9 [74.8, 88.2] |
| A3 recency 0.5 | 10.0 [4.3, 17.1] | 45.7 [34.3, 57.1] | 95.7 [90.0, 100.0] | 98.6 [95.7, 100.0] | 92.9 [88.2, 96.9] | 78.0 [70.1, 85.0] |
| A4 collapse 0.85 | 57.1 [45.7, 68.6] | 25.7 [15.7, 35.7] | 90.0 [82.9, 95.7] | 94.3 [88.6, 98.6] | 92.1 [87.4, 96.9] | 82.7 [75.6, 89.0] |
| A4 collapse 0.90 | 57.1 [45.7, 68.6] | 24.3 [14.3, 34.3] | 91.4 [84.3, 97.1] | 95.7 [90.0, 100.0] | 92.1 [87.4, 96.9] | 82.7 [75.6, 89.0] |
| A4 collapse 0.95 | 57.1 [45.7, 68.6] | 24.3 [14.3, 34.3] | 91.4 [84.3, 97.1] | 94.3 [88.6, 98.6] | 92.1 [87.4, 96.9] | 85.8 [79.5, 91.3] |

Mem0's hybrid scoring (BM25 + entities) does help: new@5 74 → 96 %, TR evidence@10 80 → 92 % over semantic-only. It does not help *which version wins*.

### D2 — 75 controlled swaps, per-question context store (see deviation)

| arm | correction@5 (k ≥ 1) | n = 1 | n = 3 | contamination@5 | collateral@5 |
|---|---|---|---|---|---|
| A0 semantic | 47.5 [43.5, 51.5] | 50.3 | 44.7 | 0.8 | 69.0 |
| **A1 Mem0** | **35.3 [31.5, 39.2]** | **40.0** | **30.7** | 0.5 | 78.7 |
| A2 no entity | 35.8 [32.0, 39.7] | 41.3 | 30.3 | 0.6 | 75.1 |
| A3 recency 0.3 | 82.3 [79.3, 85.3] | 84.0 | 80.7 | 0.4 | 73.7 |
| A4 collapse 0.90 | 39.8 [36.0, 43.7] | 41.0 | 38.7 | 0.0 | 82.5 |

A1 correction@5 by cell: n = 1: 0.0 / 42.7 / 41.3 / 40.0 / 36.0 and n = 3: 0.0 / 30.7 / 33.3 / 29.3 / 29.3 for k = 0 / 1 / 2 / 3 / 5. Adding more corrections does not help (as in `hipporag-entrenchment`).

Hybrid scoring lowers correction@5 versus semantic-only (35 vs 48 %) but also lowers contamination (0.5 vs 0.8): BM25 + entities move the whole swapped passage down relative to the question's other passages, rather than favouring old over new.

**Exploratory (not preregistered)** — direct contest and copy penalty:

| arm | stale-wins (k ≥ 1) | copy penalty, n = 3 − n = 1 (pts) |
|---|---|---|
| A0 semantic | 57.5 [53.4, 61.7] | −5.7 [−8.3, −3.3] |
| A1 Mem0 | 55.2 [51.1, 59.4] | −9.3 [−12.7, −6.3] |
| A2 no entity | 57.7 [53.6, 61.7] | −11.0 [−14.7, −7.7] |
| A3 recency 0.3 | 0.0 [0.0, 0.0] | −3.3 [−5.3, −1.3] |
| A4 collapse 0.90 | 1.4 [0.5, 2.5] | −2.3 [−4.3, −0.7] |

With old and new texts identical except the value, relevance cannot tell them apart: stale-wins is a coin flip (55 %) under every relevance-only arm.

## Limits

- **Retrieval only.** The update is in Mem0's top 5 for 96 % of KU questions; a reader LLM given both, with their dates, may still answer correctly. What is measured is ranking (stale first; update at top-1 only 24 %), not answer accuracy. A reader study is the next step.
- One embedder (MiniLM, 256-token truncation); user turns only; Mem0's managed platform has time-aware retrieval that OSS does not, and is not tested here.
- H1b untestable: LongMemEval KU questions almost never repeat the old value more often than the new one.
- D2 deviation above.

## Reproduce

```bash
pip install mem0ai==2.2.1 sentence-transformers fastembed ollama
python -m spacy download en_core_web_sm
# data/longmemeval_s_cleaned.json from huggingface.co/datasets/xiaowu0162/longmemeval-cleaned
python -m mcb.run_lme --data data/longmemeval_s_cleaned.json --out work/lme.jsonl --shard 0 --nshards 1
python -m mcb.run_swaps --he ../hipporag-entrenchment --out work/swaps.jsonl
python -m mcb.report results
```
