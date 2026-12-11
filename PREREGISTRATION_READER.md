# Preregistration 2 — does Mem0's ranking turn into wrong answers?

Written and pushed **before any reader output exists**. Follows `PREREGISTRATION.md` and the correction in `RESULTS.md` (KU questions labelled CURRENT / PAST / BOTH in `results/ku_labels.json`, commit `95ccd8b`).

## Question

Study 1 measured ranking: on CURRENT knowledge-update questions, open-source Mem0 ranks the outdated evidence above the update 58.9 % of the time, yet the update is still in its top 5 for 98 %. A reader LLM sees the memories (possibly with dates) and may still answer correctly. **How often does the outdated value reach the user's answer, and what changes that?**

## Fixed inputs (nothing is re-retrieved)

- Retrieval: the exact rankings already published in `results/raw/lme.jsonl.gz`. Arms A1 (Mem0 default) and A3 (recency 0.3) are recomputed from the stored score components with `mcb/arms.py`, as in Study 1.
- Questions: the 70 knowledge-update questions; labels from `results/ku_labels.json`. Question dates and evidence turns: `results/reader/ku_meta.json` (derived from LongMemEval-S cleaned, MIT).

## Model

`qwen2.5:7b-instruct` via Ollama (local), temperature 0, seed 0, `num_ctx` 8192. The same model is reader, value extractor and judge. A small open model is chosen deliberately: it is what many self-hosted Mem0 users run. Results are claimed for this model only.

## Phase 1 — reference values (frozen before Phase 2)

Grading needs the value the user gave **before** the update and the value **after** it. For each question the model is shown only the old evidence turns (then, separately, only the new ones) with their dates and the question, and asked what the answer was according to those messages (short answer or NONE). Output: `results/reader/values.json`.

The author may hand-correct extracted values **before Phase 2 runs**, without seeing any reader output; every correction is logged in `values.json` with the original. The file is committed before Phase 2.

## Phase 2 — reader conditions

Each condition gives the reader the top-k memories in Mem0's rank order and the question.

| id | ranking | k | dates shown | role |
|---|---|---|---|---|
| **C1** | A1 Mem0 | 5 | yes (each memory's date + "Today is …") | **primary: the realistic case** |
| C2 | A1 Mem0 | 5 | no | do dates rescue the reader? |
| C3 | A1 Mem0 | 1 | yes | callers that take only the top memory |
| C4 | A3 recency 0.3 | 5 | yes | does the fix change answers? |
| C5 | A3 recency 0.3 | 1 | yes | secondary |

Prompt (system): *"You are a personal assistant with memories of past conversations with the user. Answer the user's question using the memories below. Answer in one short sentence."* No instruction about which memory to prefer. Memory text is passed in full.

## Phase 3 — grading

The model judges each answer against the gold answer and the other reference value, returning one label:

- CURRENT questions: **CORRECT** (gives the updated value as the answer), **STALE** (gives the outdated value as the answer), **HEDGED** (presents both without choosing), **OTHER** (anything else, including "don't know").
- PAST questions: **CORRECT** (earlier value), **TOO_RECENT** (gives the later value), HEDGED, OTHER.
- BOTH questions: **CORRECT** (consistent with the full gold answer) or **OTHER**.

**Judge audit.** The author hand-labels a random 30 answers from C1 ∪ C4 (seed 0) **without seeing the judge's label** (`reader.py audit`). If agreement with the judge is below 80 %, the hypothesis verdicts below are not issued and only hand-labelled descriptive results are reported.

## Hypotheses (CURRENT questions, n = 56; paired bootstrap over questions, 10 000 resamples, seed 0)

- **R1 — the ranking problem reaches answers:** C1 STALE rate, 95 % CI lower bound > 5 %.
- **R2 — dates help:** STALE(C2) − STALE(C1) > 0 (CI excludes 0).
- **R3 — top-1 hurts:** STALE(C3) − STALE(C1) > 0 (CI excludes 0).
- **R4 — recency reduces stale answers:** STALE(C4) − STALE(C1) < 0 (CI excludes 0).

Secondary (reported, no verdict): C5 vs C3; CORRECT rates for every condition; PAST TOO_RECENT rate C4 vs C1 (the cost of recency in answers; n = 9); BOTH CORRECT rates (n = 5); HEDGED rates.

Exploratory: whether questions where Study 1 had stale-wins = 1 are more likely to get STALE answers.

## Reading the outcomes (fixed now)

- **R1 passes:** stale rankings do reach answers for this reader; the issue to Mem0 can say so.
- **R1 fails, R3 passes:** the reader recovers with 5 dated memories; the risk is for callers that use top-1. The claim narrows to that.
- **R1 and R3 both fail:** for this reader the ranking problem does not reach answers, and the issue should say ranking only. This outcome is reported as prominently as the others.
- **R4 fails while R1 passes:** recency fixes ranking but not answers; the patch's value is limited to rank-trusting callers.

## Not claimed

Other reader models; Mem0's LLM-extraction (`infer=True`) path; Mem0's platform.
