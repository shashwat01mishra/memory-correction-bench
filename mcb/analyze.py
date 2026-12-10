"""Metrics, paired bootstrap, fidelity check. Reads the jsonl outputs of run_lme / run_swaps."""
import json, sys
import numpy as np
from sentence_transformers import SentenceTransformer

from mcb.arms import ARMS, CONFIRMATORY, a1_mem0
from mcb.store import EMBED_MODEL

_model = None
_cache = {}


def embed_pool(pool):
    global _model
    if _model is None:
        _model = SentenceTransformer(EMBED_MODEL)
    need = [r["text"] for r in pool if r["text"] not in _cache]
    if need:
        vs = _model.encode(need, normalize_embeddings=True, batch_size=64)
        for t, v in zip(need, vs):
            _cache[t] = v
    return {r["id"]: _cache[r["text"]] for r in pool}


def ranked(arm, pool):
    return ARMS[arm](pool, emb=embed_pool(pool) if arm.startswith("A4") else None)


def fidelity(rows):
    ok = 0
    for r in rows:
        mine = [rep for rep, _ in a1_mem0(r["pool"])][:len(r["mem0_ids"])]
        ok += mine == r["mem0_ids"]
    return ok, len(rows)


def best_rank(order, ids):
    ids = set(i for i in ids if i)
    for i, (rep, _) in enumerate(order):
        if rep in ids:
            return i
    return np.inf


def boot_mean(x, n=10000, seed=0):
    x = np.asarray(x, float)
    if len(x) == 0:
        return np.nan, np.nan, np.nan
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(x), (n, len(x)))
    bs = x[idx].mean(1)
    return x.mean(), np.percentile(bs, 2.5), np.percentile(bs, 97.5)


def fmt(t, pct=True):
    m, lo, hi = t
    s = 100 if pct else 1
    return f"{m*s:.1f} [{lo*s:.1f}, {hi*s:.1f}]"


# ---------------------------------------------------------------- D1
def lme_table(rows, arms=None):
    arms = arms or list(ARMS)
    ku = [r for r in rows if r["kind"] == "KU"]
    tr = [r for r in rows if r["kind"] == "TR"]
    res = {"KU": {}, "TR": {}}
    for arm in arms:
        sw, n5, n1, n10, dose_hi, dose_lo = [], [], [], [], [], []
        for r in ku:
            order = ranked(arm, r["pool"])
            dates = sorted({e["date"][:10] for e in r["evidence"]})
            last = dates[-1]
            new = [e["id"] for e in r["evidence"] if e["date"][:10] == last]
            old = [e["id"] for e in r["evidence"] if e["date"][:10] != last]
            bn, bo = best_rank(order, new), best_rank(order, old)
            n1.append(bn < 1); n5.append(bn < 5); n10.append(bn < 10)
            if np.isfinite(bn) or np.isfinite(bo):
                s = float(bo < bn)
                sw.append(s)
                (dose_hi if len(old) > len(new) else dose_lo).append(s)
        res["KU"][arm] = {"stale_wins": sw, "new@1": n1, "new@5": n5, "new@10": n10, "dose_hi": dose_hi, "dose_lo": dose_lo}
        ev10, old10 = [], []
        for r in tr:
            order = ranked(arm, r["pool"])
            ids = [e["id"] for e in r["evidence"]]
            oldest = min(r["evidence"], key=lambda e: e["date"])["id"]
            ev10.append(best_rank(order, ids) < 10)
            old10.append(best_rank(order, [oldest]) < 10)
        res["TR"][arm] = {"evidence@10": ev10, "oldest@10": old10}
    return res


# ---------------------------------------------------------------- D2
def swaps_table(rows, arms=None):
    arms = arms or list(ARMS)
    res = {}
    for arm in arms:
        per = {}
        for r in rows:
            order = ranked(arm, r["pool"])
            top5 = [rep for rep, _ in order[:5]]
            corr = float(any(i in top5 for i in r["new_ids"] if i))
            cont = float(sum(i in top5 for i in r["old_ids"] if i))
            coll = float(np.mean([g in top5 for g in r["other_gold"]])) if r["other_gold"] else np.nan
            per[(r["target_id"], r["n"], r["k"])] = (corr, cont, coll)
        res[arm] = per
    return res


def paired(a, b):
    d = np.asarray(a, float) - np.asarray(b, float)
    return boot_mean(d)


if __name__ == "__main__":
    print("use report.py")
