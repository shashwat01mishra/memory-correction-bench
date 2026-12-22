# Results — read-time entrenchment in open-source Mem0

Preregistration: commit `3d30832` (pushed 2026-12-10 21:48 IST, before any data was loaded). Run 2026-12-10/11. `mem0ai 2.2.1` (source `50d6f44`), Qdrant local, `all-MiniLM-L6-v2`, no LLM calls. Every number below is from `work/lme.jsonl` (197 questions) and `work/swaps.jsonl` (750 query cells), produced by `mcb/run_lme.py` and `mcb/run_swaps.py` and summarised by `mcb/report.py`. Intervals: 95 % paired bootstrap, 10 000 resamples, seed 0; D1 resamples questions, D2 resamples the 75 targets (corrected 2026-12-22).

> ## Correction — 2026-12-22 (read this first)
>
> No verdict changes. These statements were wrong or incomplete and are now corrected in the text below:
>
> 1. **The fidelity claim was circular.** The published 197/197 and 750/750 compared the offline ranking with IDs captured inside our hook on Mem0's scorer, not with what `search()` returned. The check was redone against saved public `search()` responses, with outcome meanings fixed beforehand (`FIDELITY_PLAN.md`; committed locally, not public, before the run). **947/947 match**, both for the candidates Study 1 used and for the preregistered `limit=240` version. See [Fidelity](#fidelity) for what this does and does not show.
> 2. **Every D2 interval was too narrow.** Each of the 75 swap targets contributes several cells, but the cells were resampled as if independent. Whole targets are now resampled. H1c is **−9.3 pts [−15.0, −4.3]**, not [−12.7, −6.3]. Point estimates are unchanged.
> 3. **"Each extra stale copy costs" was wrong.** The −9.3 pts is the effect of going from one old copy to three, that is, two added copies.
> 4. **The deviations section was incomplete**, and "the within-study comparisons are unaffected" by the small D2 stores was never shown. See [Deviations](#deviations-from-the-preregistration).
> 5. **The reproduction command for D1 was wrong.** The archived file is two half-runs joined together, not one run.
> 6. **The setup limits were understated:** raw messages instead of LLM-extracted facts, manual entity linking, and small D2 stores. See [Limits](#limits).
>
> **Study 2 status:** run; the LLM judge failed its agreement gate, so no effect is reported.

> ## Correction — 2026-12-11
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
> **What changes in the conclusions.** H1a (entrenchment exists) holds and slightly strengthens: 58.9 % on the questions where it is the right metric. H2 is unchanged (fail). **The cost of recency was understated.** The temporal-reasoning control (−3.9 pts) was the wrong place to look; on the knowledge-update questions that ask for the earlier value, recency 0.3 drops it from Mem0's top 5 in a third of cases (n = 9, wide interval). Recency is a real trade-off, not a near-free fix, and the "one paragraph" summary below overstates it. The controlled swaps (D2) are unaffected by this labelling error.

![headline](results/fig_headline.png)

*Redrawn 2026-12-22 with corrected intervals for the controlled swaps (middle panel; whole targets resampled): Mem0 55.2 % [45.5, 64.7], recency 0.3 0.0 % [0.0, 0.0], collapse 1.4 % [0.0, 4.4]. Bar heights are unchanged. Drawn by `mcb/fig_headline.py`.*

## In one paragraph (D2 sentence corrected 2026-12-22; for recency, see the 2026-12-11 correction)

When a user's fact changes, open-source Mem0 keeps both versions (ADD-only since April 2026) and ranks them by relevance alone. On LongMemEval's natural knowledge updates, **the outdated statement outranks the update in 57 % of questions** [46, 69], and the update is Mem0's single top result only 24 % of the time. On controlled swaps, **going from one stale copy to three costs corrections** (correction@5 −9.3 pts [−15.0, −4.3]). `hipporag-entrenchment` measured −11.7 for HippoRAG 2, but with a different embedder and a full-corpus store, so the two sizes should not be compared. A one-line recency term in `score_and_rank` (weight 0.3) cuts stale-wins to 16 % [7, 24] and doubles the update's top-1 rate (24 % → 47 %), at a borderline cost to retrieving the *oldest* evidence for temporal questions (−3.9 pts [−7.9, 0.0]). Entity boosting, which I predicted would amplify the effect, does not. Claim-collapse removes stale copies on controlled data but fails on real chat data, because near-duplicate turns are not the same claim.

## Fidelity

*Replaced 2026-12-22; the original claim was circular (see the correction above).*

Each store was rebuilt and queried through Mem0's public, unpatched `search(top_k=10)`, and the returned response was saved. The preregistered bar is 99 %, or 938 of 947.

| check | D1 (197) | D2 (750) | total (947) |
|---|---|---|---|
| Offline A1 vs `search()`, candidates as Study 1 used them (the gate) | 197 | 750 | **947 — PASS** |
| Offline A1 vs `search()`, `limit=240` as preregistered | 197 | 750 | **947 — PASS** |
| `search()` vs the archived A1 ranking, by text | 196 | 750 | 946 |
| Negative control: A1 without the entity boost | 76 | 154 | 230 |

The one archive mismatch (`b9cfe692`, a temporal question) is an exact score tie between ranks 10 and 11; neither memory is evidence. H1a and H1c computed directly from the `search()` responses equal the values below.

**What this does not show.** The gate could hardly fail: A1 repeats Mem0's short formula on component scores from an identical search. The stronger evidence is the match with the archive. The `limit=240` version was also a weak test: D2 stores are smaller than either limit, and in D1 the larger call changed keyword scores in only 3 of 197 questions. The check covers ranking only, not whether the setup represents normal Mem0 use. Data: `results/study1_fidelity/`; notes: `STUDY1_FIDELITY_NOTES.md`.

## Deviations from the preregistration

**D2 store.** The preregistration specified one store holding the full MuSiQue corpus (11 656 passages). Mem0's entity linker looks up existing entities with a filtered scroll; under local (in-process) Qdrant that scroll scans every stored point, so cost grows quadratically with store size and the full corpus was infeasible here. A Qdrant server (which indexes payloads) could not be installed in this environment. **D2 was therefore run with one store per question holding that question's own 20-paragraph MuSiQue context plus the injected variants.** This makes retrieval easier than in the full-corpus setting; absolute correction@5 is not comparable to `hipporag-entrenchment`. Whether the within-study comparisons (n = 1 vs 3, arm vs arm) would hold in a full-corpus store has not been tested.

**Added 2026-12-22 (not declared originally):**

- **Candidate capture.** The preregistration builds every arm from one `search(limit=240, explain=True)` call. Study 1 instead recorded the candidates of a `search(top_k=10)` call through a hook on Mem0's scorer. The hook passes results through unchanged, but it is a second use of Mem0 internals besides the preregistered private linker.
- **Fidelity check.** The original check did not use `search()` output, so the preregistered gate had not been met when results were first read. It was met on 2026-12-22.
- **D2 intervals.** The preregistration says to resample questions; the original analysis resampled cells.
- **D1 run order.** D1 was run in two halves. Rankings are unaffected, because each question has its own store.

Hypotheses, metrics, arms, thresholds and decision rules are as written.

## Verdicts

| | hypothesis | result | verdict |
|---|---|---|---|
| **H1a** | stale-wins on KU has CI lower bound > 10 % | **57.1 %** [45.7, 68.6], n = 70 | **PASS** |
| **H1b** | more old than new evidence → more stale-wins | only 2 of 70 questions have more old than new evidence turns | **untestable** |
| **H1c** | correction@5 lower at n = 3 than n = 1 | **−9.3 pts** [−15.0, −4.3]; contamination@5 +0.40 [+0.25, +0.55] | **PASS** |
| **H2** | entity boost amplifies entrenchment | D1 stale-wins A1 − A2: 0.0 pts [−4.3, +4.3]; D2 copy-penalty A1 − A2: +1.7 pts [−1.7, +5.3] (entities slightly *reduce* the penalty) | **FAIL** — both CIs include 0 |
| **H3** | recency 0.3 raises KU new@5 **and** lowers TR oldest@10 | KU new@5: 0.0 pts [0.0, 0.0] (both arms 95.7 %, ceiling); TR oldest@10: −3.9 pts [−7.9, 0.0] | **FAIL** as written — see below |
| **H4a** | collapse: correction@5 ↑, contamination ↓, collateral within ±2 pts | correction@5 +4.5 [+2.0, +7.5]; contamination −0.5 [−0.7, −0.4]; collateral **+3.8** [+0.8, +7.8] | **FAIL** on the collateral bound only (in the beneficial direction) |
| **H4b** | collapse does little on real KU (predicted) | new@5 −4.3 pts [−10.0, 0.0] | **PASS** (prediction held; the direction is negative) |
| **H4c** | collapse does not lower TR oldest@10 | −3.1 pts [−6.3, −0.8] | **FAIL** |

Score: 3 pass (H1a, H1c, H4b), 4 fail (H2, H3, H4a, H4c), 1 untestable (H1b). (`results/research_integrity_replay.md` prints PASS for H1b because it applies the rule literally to a group of n = 2; it stays untestable here.)

### What the failures mean

**H2 — my mechanism story was wrong.** I expected entity linking to behave like HippoRAG 2's PageRank: stale copies sharing an entity reinforce each other. They don't. Mem0's entity boost is a per-memory *max* over entity matches (`_compute_entity_boosts`), not a sum over neighbours, so it does not accumulate with copies. The entrenchment comes from the absence of any time signal plus more copies being more lottery tickets in the top k — the semantic-only arm shows it too (D2 copy penalty −5.7 [−10.0, −2.0]; D1 stale-wins 55.7 %).

**H3 — the rule I wrote measured the wrong thing.** The update is already in Mem0's top 5 for 95.7 % of KU questions, so new@5 had no room to rise (ceiling). The failure is in the update's *rank*, not its presence, which the same run's preregistered metrics show directly: recency 0.3 takes **stale-wins 57.1 % → 15.7 %** and **new@1 24.3 % → 47.1 %**. The cost side (TR oldest@10 −3.9 [−7.9, 0.0]) sits exactly on the boundary of the rule. Verdict stays FAIL as written; the honest reading is "large benefit to ranking, small and borderline cost to history". At r = 0.5 the cost is clearer (85.8 % → 78.0 %).

**H4a/H4c — collapse works on controlled copies and breaks on real chat.** On swaps, collapse almost eliminates stale copies from the top 5 (contamination 0.5 → 0.0) and removes most of the copy penalty (−2.3 [−5.0, −0.3] vs −9.3). It frees slots, which is why other gold passages *rise* (+3.8) and why H4a fails only on a symmetric bound. On LongMemEval it hurts: the haystacks contain near-duplicate turns such as *"I'm getting ready for a charity 5K run…"* and *"I'm training for another charity 5K run…"* (cosine ≥ 0.90) of which only one states the fact. Collapse groups them and keeps the newest, which is sometimes the filler turn. **High embedding similarity is not "same claim".** A collapse rule needs a claim-level key (subject, attribute), not a cosine threshold.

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

### D2 — 75 controlled swaps, per-question context store (see deviations)

Intervals resample whole targets (corrected 2026-12-22).

| arm | correction@5 (k ≥ 1) | n = 1 | n = 3 | contamination@5 | collateral@5 |
|---|---|---|---|---|---|
| A0 semantic | 47.5 [36.8, 58.2] | 50.3 | 44.7 | 0.8 | 69.0 |
| **A1 Mem0** | **35.3 [25.3, 45.5]** | **40.0** | **30.7** | 0.5 | 78.7 |
| A2 no entity | 35.8 [26.2, 46.0] | 41.3 | 30.3 | 0.6 | 75.1 |
| A3 recency 0.3 | 82.3 [73.7, 90.0] | 84.0 | 80.7 | 0.4 | 73.7 |
| A4 collapse 0.90 | 39.8 [29.2, 50.8] | 41.0 | 38.7 | 0.0 | 82.5 |

A1 correction@5 by cell: n = 1: 0.0 / 42.7 / 41.3 / 40.0 / 36.0 and n = 3: 0.0 / 30.7 / 33.3 / 29.3 / 29.3 for k = 0 / 1 / 2 / 3 / 5. Adding more corrections does not help (as in `hipporag-entrenchment`).

Hybrid scoring lowers correction@5 versus semantic-only (35 vs 48 %) but also lowers contamination (0.5 vs 0.8): BM25 + entities move the whole swapped passage down relative to the question's other passages, rather than favouring old over new.

**Exploratory (not preregistered)** — direct contest and copy penalty:

| arm | stale-wins (k ≥ 1) | copy penalty, n = 3 − n = 1 (pts) |
|---|---|---|
| A0 semantic | 57.5 [47.8, 66.9] | −5.7 [−10.0, −2.0] |
| A1 Mem0 | 55.2 [45.5, 64.7] | −9.3 [−15.0, −4.3] |
| A2 no entity | 57.7 [47.9, 67.1] | −11.0 [−17.0, −5.7] |
| A3 recency 0.3 | 0.0 [0.0, 0.0] | −3.3 [−6.3, −1.0] |
| A4 collapse 0.90 | 1.4 [0.0, 4.4] | −2.3 [−5.0, −0.3] |

With old and new texts identical except the value, relevance cannot tell them apart: stale-wins is a coin flip (55 %) under every relevance-only arm.

## Limits

- **Retrieval only.** The update is in Mem0's top 5 for 96 % of KU questions; a reader LLM given both, with their dates, may still answer correctly. What is measured is ranking (stale first; update at top-1 only 24 %), not answer accuracy. Study 2 (reader) status: run; the LLM judge failed its agreement gate, so no effect is reported.
- **Raw messages, not extracted facts.** Every memory is a stored message (`add(infer=False)`). By default, Mem0 has an LLM extract facts first, which changes the stored text. How entrenchment behaves there is untested.
- **Manual entity linking.** `add(infer=False)` alone links no entities, so the harness calls Mem0's private `_link_entities_for_memory` after each write (preregistered). Default `add()` links entities itself. Study 1 is therefore a hybrid that neither kind of `add()` call produces on its own. Removing the entity boost (A2) made no clear difference to H1a or the copy penalty.
- **Small D2 stores.** 20–27 memories per store instead of 11 656 passages.
- One embedder (MiniLM, 256-token truncation); user turns only; Mem0's managed platform has time-aware retrieval that OSS does not, and is not tested here.
- H1b untestable: LongMemEval KU questions almost never repeat the old value more often than the new one.

## Reproduce

```bash
pip install mem0ai==2.2.1 sentence-transformers fastembed ollama
python -m spacy download en_core_web_sm
# data/longmemeval_s_cleaned.json from huggingface.co/datasets/xiaowu0162/longmemeval-cleaned
# (revision 98d7416c24c778c2fee6e6f3006e7a073259d48f; Study 1 did not record its revision, see STUDY1_FIDELITY_NOTES.md)
# D1 ran as two halves, joined in this order
python -m mcb.run_lme --data data/longmemeval_s_cleaned.json --out work/lme0.jsonl --shard 0 --nshards 2
python -m mcb.run_lme --data data/longmemeval_s_cleaned.json --out work/lme1.jsonl --shard 1 --nshards 2
cat work/lme0.jsonl work/lme1.jsonl > work/lme.jsonl
python -m mcb.run_swaps --he ../hipporag-entrenchment --out work/swaps.jsonl
# corrected tables, from the archived results/raw/*.jsonl.gz (needs the cached MiniLM model)
python -m mcb.report
# fidelity verdict, from the saved search() responses (no model needed)
python -m mcb.study1_fidelity verdict
```
