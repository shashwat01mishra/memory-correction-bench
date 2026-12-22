# Study 1 fidelity check: notes and disclosed deviations

Companion to `FIDELITY_PLAN.md`, which stays as committed before the run (`da07010`).

## D1 question order (written 22 December 2026, before any D1 run)

- **What failed:** before D1, I checked the downloaded LongMemEval file against the Study 1 archive. The rule required the same 197 question IDs in the same order. The IDs match; the order does not.
- **Cause:** `results/raw/lme.jsonl.gz` holds two half-runs joined together: every even-positioned question, then every odd one. Splitting the file's order with `--nshards 2` and joining shard 0 and shard 1 reproduces the archived order exactly for all 197. This is inferred from the order; no log of the original command was found.
- **Wrong command:** `RESULTS.md:121` documents a single run (`--shard 0 --nshards 1`). That gives a different order. The archive matches two runs, `--shard 0 --nshards 2` and `--shard 1 --nshards 2`, joined in that order. `RESULTS.md` has not been corrected yet.
- **Effect:** none on any ranking, because each question has its own store. Row order can slightly move a seeded bootstrap interval, so this check runs and analyses D1 in the archived order.
- **Decision:** the author accepted this explanation and the archived order before D1 code was written.

## D1 data identity

- `longmemeval_s_cleaned.json` from `xiaowu0162/longmemeval-cleaned`, revision `98d7416c24c778c2fee6e6f3006e7a073259d48f`, 277,383,467 bytes, SHA-256 `d6f21ea9d60a0d56f34a05b609c79c88a451d2ae03597821ea3d5a9678c3a442`.
- Passed: question and answer text (197), evidence session IDs and timestamps (395), archived memory texts and timestamps (9,714).
- **Limit:** the archive kept only 15-60 candidates per question, out of 197-305 memories. The unsaved memories can only be checked indirectly, through BM25 scores.
- Study 1 did not record its dataset revision or hash. The current repository history shows one revision containing this file.

## Runner versions

D2 ran with `mcb/study1_fidelity.py` SHA-256 `298e364d...` (`2bb7734`). The D1 version adds functions only; the 14 existing functions, including search and scoring, are unchanged.

## Result and publication (added 22 December 2026, after the run)

- **Verdict:** as-run 947/947 and limit-240 947/947, against a bar of 938. By the meanings fixed in `FIDELITY_PLAN.md`: fidelity confirmed, deviation disclosed.
- **One archive mismatch:** `b9cfe692` (temporal). Ranks 10 and 11 have exactly equal scores and swapped places. Neither memory is evidence.
- **Unsaved D1 memories:** candidate pools match the archive in 197/197 questions and BM25 scores agree to about 1e-16. BM25 depends on store-wide word counts, so a different store is very unlikely, but this is indirect.
- **How strong each version was:** the as-run check could hardly fail (see the plan). The limit-240 call changed BM25 scores in only 3 of 197 D1 questions, for 8 candidates, so the two versions rarely had a chance to disagree.
- **Not publicly timestamped:** the plan was committed locally before the run and published afterwards. Its pre-run date rests on the local commit. The hashes in this file (`da07010`, `2bb7734`) are the original local ones; the published commits are cherry-picks that name them.
- **`RESULTS.md`** is corrected on this branch, including the D1 command.
- **`mcb/store.py`** has a new comment but no code change, so its saved `mem0_ids` still come from the scorer hook. Use `mcb/study1_fidelity.py` for any fidelity claim.
