# Study 1 fidelity check: plan

Written 22 December 2026, before any fidelity run.

**New files only:** `mcb/study1_fidelity.py` (runner, comparison), `results/study1_fidelity/` (outputs). Temp stores, Mem0's own config and the D1 download go in git-ignored `work/`.

## Code path, per query
1. Rebuild the store as Study 1 did: same Mem0 config, `add(infer=False)`, private entity linker, text order and timestamps. D2 keeps one store per target and its 10 cells in the original add/delete order.
2. **Call 1:** plain `Memory.search(query, top_k=10, filters=...)`, nothing patched. Save the full response. This is the reference.
3. **Call 2:** the same search, recording only the inputs to Mem0's scorer: semantic hits, BM25 scores, entity boosts, threshold.
4. Compute A1 from those inputs with my own code: drop semantic < 0.1, then (semantic + BM25 + entity) / max_possible, capped at 1.
5. **Call 3 (literal version):** public `search(top_k=240, explain=True)`, unpatched. Keep the 60 highest semantic scores and compute A1 from the returned components and divisor; semantic ties keep response order.
6. **Check A:** each A1's top-10 IDs vs Call 1's IDs, in order.
7. **Check B:** Call 1 and new A1 vs archived A1, by text, in order. Reported separately; never affects the gate.

## Why A isn't circular
- The old check compared Mem0's scorer with itself. Here the reference is what the public call returned, and A1 never reads Mem0's final score or order.
- I won't import `mcb/store.py`, `run_swaps.py` or `run_lme.py`: importing them patches Mem0's scorer. The runner asserts the scorer is unpatched before every Call 1.
- Negative control: A2 (no entity boost) goes through the same comparison. If it also scores ~100%, the check can't detect errors.
- Limit: both calls share Mem0's candidate retrieval. A tests scoring, threshold, ordering and response formatting, not whether the candidates are the right ones.

## Ties, duplicates, failures
- Ties: A1 keeps semantic-hit order, the rule in Mem0's source. No tolerance: a tie-order mismatch counts as a mismatch, with its cause listed.
- Duplicate texts: A uses IDs, so they stay distinct. B treats identical texts as interchangeable and counts them. In the archive, 33 D1 pools contain duplicates, none in a top 10.
- Expect some B noise: 101 of 750 D2 queries have neighbouring scores within 0.0001 in the top 11.
- Responses under 10 (4 archived D2 cases) must match in length too. Errors count as mismatches.
- **PASS = at least 938 of 947** for each version. The denominator never shrinks.

## Versions (also saved with each run)
- Python 3.10.22, mem0ai 2.2.1, qdrant-client 1.20.1, sentence-transformers 6.3.0, transformers 5.20.2, torch 2.14.1, fastembed 0.9.1, spacy 3.8.21, en-core-web-sm 3.8.0, numpy 2.2.6, tokenizers 0.23.3, huggingface-hub 1.33.0, onnxruntime 1.23.2.
- MiniLM `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`; BM25 model `22b8d2af71a76161e18dd432d2cee0eefa66e412`. D2 runs offline. I'll record the device and file hashes.
- Apart from mem0ai 2.2.1, Study 1's original versions weren't recorded, so B may differ for that reason.

## Stages
- **D2:** time the first target (exactly 10 queries, including store build), give the estimate, STOP. Then all 750, saved per target; an interrupted target restarts whole. STOP.
- **D1:** report source, revision and size, STOP. Then 197 queries, saved per question.
- **Verdict:** H1a and H1c from Call 1 responses beside the old numbers; 10,000 resamples, seed 0, by question (H1a) and by 75 targets (H1c). STOP.
- H1a needs an old or new item in each top 10; that held for all 70 archived questions. Any exception is reported, not guessed.

## Gate and meanings (author decision, fixed before any run)
- **Gate: the as-run version** (A1 from the top-10 call's candidates). The preregistration's literal limit-240 version is reported beside it. Both use the same bar: 938 of 947.
- **Both pass:** fidelity confirmed, deviation disclosed.
- **As-run passes, limit-240 fails:** published rankings match `search()`, but the preregistered check as written did not pass. Say so publicly.
- **As-run fails (whatever limit-240 does):** Study 1 claims are withdrawn. Numbers from `search()` responses are exploratory.

## What the as-run check is worth
- It can hardly fail: A1 repeats Mem0's short formula on component scores from an identical search.
- It can catch a wrong formula, divisor, threshold or tie rule, changes made after scoring, and unstable repeat searches.
- It can't catch wrong or missing candidates, wrong BM25 or entity scores, setup mistakes, or whether the archived run matched public search. Only check B speaks to the last one.

I won't update `HANDOFF.md`, although `AGENTS.md` asks for it, because the author said no edits to existing files.
