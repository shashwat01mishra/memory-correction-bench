# Draft issue for mem0ai/mem0 (Feature Request form) — NOT POSTED

**Title:** OSS search: outdated memories outrank their updates after ADD-only writes (optional recency weight?)

**Component:** Python SDK

**AI Assistance:** *(pick honestly; the form asks where the need came from, not who wrote the text. The measurement came out of your own research line on memory correction — likely "AI-assisted, but the need is mine")*

---

### Use Case

Since the April 2026 algorithm, `add()` is ADD-only, so when a user's fact changes the old memory and the update coexist. OSS `search()` ranks them with `score_and_rank` on semantic + BM25 + entity relevance only; `created_at` plays no part (the time-aware parameters are platform-only).

I measured what this does on LongMemEval-S (cleaned), retrieval only, `mem0ai 2.2.1` / `50d6f44`, one memory per user turn with `created_at` set from the session date. This is not the default write path: I stored raw messages with `add(infer=False)`, so no LLM extracted facts, and called the private `_link_entities_for_memory` after each write so that the entity boost was active. I have not tested default `add()`.

- On the 56 knowledge-update questions that ask for the **current** value, **the older evidence turn outranks the update in 59 %** (95 % CI 46–71 %). The update is the top-1 result in 21 %.
- The update is still in the top 5 for 98 %, so a reader LLM that weighs dates may often recover; what is wrong is the order. Callers that use `top_k=1`, or that trust rank, get the stale fact.
- On 75 controlled fact swaps, going from one stale copy to three lowers the update's chance of reaching the top 5 by 9.3 pts (95 % CI 4.3 to 15.0, resampling whole swaps). These stores were small (20–27 memories each).

Preregistration, code, raw per-query outputs (every candidate with its score components) and a fidelity check (offline re-ranking matches the top 10 returned by public `search()` on 947/947 queries): https://github.com/shashwat01mishra/memory-correction-bench

### Proposed Solution

An opt-in `MemoryConfig.recency_weight` (default `0.0`, behaviour unchanged). In `score_and_rank`, rank the eligible candidates (semantic ≥ threshold) by `created_at` (newest = 1) and score `(combined + w * recency) / (1 + w)`, which keeps scores in [0, 1].

```python
m = Memory.from_config({..., "recency_weight": 0.3})
```

Measured at `w = 0.3`: stale-wins 59 % → 13 %, update top-1 21 % → 50 %. **Cost:** on the 9 knowledge-update questions that ask for the *earlier* value ("my previous personal best"), that value falls out of the top 5 in a third of cases (89 % → 56 %; small n, wide interval). Recency is a trade-off, which is why it should stay opt-in and small.

I have a patch ready (scoring + config + both sync/async call sites, 8 unit tests, one docs entry) and can open a PR if this is accepted.

### Alternatives Considered

- **Collapsing near-duplicate memories by embedding similarity** (keep the newest of a cluster). It removes stale copies on controlled data but fails on real chat: near-identical turns ("getting ready for a charity 5K…" / "training for another charity 5K…", cosine ≥ 0.90) are often different claims, and only one carries the fact. Measured: hurts both update and temporal retrieval on LongMemEval.
- **A time-decay half-life.** Needs a timescale parameter that depends on the application; a rank within the candidate pool does not.
- **Reranker.** Possible, but adds latency/cost and does not address time directly.
- **Leaving it to the reader LLM.** Works only if the caller passes dates and enough results; not true for `top_k=1` or rank-trusting callers.
