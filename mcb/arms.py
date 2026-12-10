"""Arms: re-rank Mem0's exact candidate pool. Each returns an ordered list of
(representative_id, [member_ids]) — singletons for every arm except claim-collapse."""
import numpy as np

ENTITY_W = 0.5  # mem0/utils/scoring.py ENTITY_BOOST_WEIGHT


def _rank(pool, key):
    order = sorted(pool, key=key, reverse=True)
    return [(r["id"], [r["id"]]) for r in order]


def a0_semantic(pool, **_):
    return _rank(pool, lambda r: r["sem"])


def a1_mem0(pool, **_):
    # reproduce combined exactly as score_and_rank does
    return _rank(pool, lambda r: r["mem0_score"])


def a2_no_entity(pool, **_):
    # Mem0 decides max_possible from whether ANY keyword hit exists (bool(bm25_scores)), recorded in maxp
    has_bm25 = bool(pool) and pool[0]["maxp"] >= 2.0
    denom = 2.0 if has_bm25 else 1.0
    return _rank(pool, lambda r: min((r["sem"] + r["bm25"]) / denom, 1.0))


def recency_scores(pool):
    """rank of created_at within the pool, scaled to [0, 1], newest = 1; ties share the mean rank."""
    ts = [r["created_at"] or "" for r in pool]
    order = sorted(set(ts))
    if len(order) <= 1:
        return {r["id"]: 1.0 for r in pool}
    pos = {t: i / (len(order) - 1) for i, t in enumerate(order)}
    return {r["id"]: pos[r["created_at"] or ""] for r in pool}


def a3_recency(pool, r=0.3, **_):
    rec = recency_scores(pool)
    return _rank(pool, lambda x: x["mem0_score"] + r * rec[x["id"]])


def a4_collapse(pool, emb, tau=0.90, **_):
    """Greedy claim-collapse over Mem0's ranking. emb: id -> unit vector."""
    order = sorted(pool, key=lambda r: r["mem0_score"], reverse=True)
    groups = []  # [first_member_id(anchor), members(list of rows)]
    for r in order:
        v = emb[r["id"]]
        placed = False
        for g in groups:
            if float(np.dot(emb[g[0]], v)) >= tau:
                g[1].append(r); placed = True; break
        if not placed:
            groups.append([r["id"], [r]])
    out = []
    for anchor, members in groups:   # already in best-member-score order
        newest = max(members, key=lambda x: (x["created_at"] or "", x["mem0_score"]))
        out.append((newest["id"], [x["id"] for x in members]))
    return out


ARMS = {
    "A0_semantic": a0_semantic,
    "A1_mem0": a1_mem0,
    "A2_no_entity": a2_no_entity,
    "A3_recency_0.1": lambda p, **kw: a3_recency(p, r=0.1),
    "A3_recency_0.3": lambda p, **kw: a3_recency(p, r=0.3),
    "A3_recency_0.5": lambda p, **kw: a3_recency(p, r=0.5),
    "A4_collapse_0.85": lambda p, emb, **kw: a4_collapse(p, emb, 0.85),
    "A4_collapse_0.90": lambda p, emb, **kw: a4_collapse(p, emb, 0.90),
    "A4_collapse_0.95": lambda p, emb, **kw: a4_collapse(p, emb, 0.95),
}
CONFIRMATORY = ["A0_semantic", "A1_mem0", "A2_no_entity", "A3_recency_0.3", "A4_collapse_0.90"]
