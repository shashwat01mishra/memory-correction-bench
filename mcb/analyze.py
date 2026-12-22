"""Offline metrics and resampling for the archived retrieval runs."""
import gzip
import hashlib
import json
from collections import defaultdict
from datetime import datetime

import numpy as np

from mcb.arms import ARMS

_cache = {}


def load(path):
    opener = gzip.open if str(path).endswith('.gz') else open
    with opener(path, 'rt') as f:
        return [json.loads(line) for line in f]


def prepare_embeddings(rows):
    from mcb.embeddings import encode
    _cache.update(encode(p['text'] for r in rows for p in r['pool'] if p['text'] not in _cache))


def ranked(arm, pool):
    if arm.startswith('A4'):
        if any(p['text'] not in _cache for p in pool):
            prepare_embeddings([{'pool': pool}])
        return ARMS[arm](pool, emb={p['id']: _cache[p['text']] for p in pool})
    return ARMS[arm](pool)


def fidelity(rows):
    """Compare archived top-10 with an independent score-component calculation."""
    ok = 0
    for r in rows:
        scores = [(p['id'], min(1., (p['sem'] + p['bm25'] + p['ent']) / p['maxp'])) for p in r['pool']]
        mine = [p[0] for p in sorted(scores, key=lambda p: p[1], reverse=True)[:10]]
        ok += mine == r['mem0_ids']
    return ok, len(rows)


def best_rank(order, ids):
    ids = {i for i in ids if i}
    return next((i for i, (rep, _) in enumerate(order) if rep in ids), np.inf)


def boot_mean(x, n=10000, seed=0):
    x = np.asarray(x, float)
    if not len(x):
        return np.nan, np.nan, np.nan
    idx = np.random.default_rng(seed).integers(0, len(x), (n, len(x)))
    return interval(x.mean(), x[idx].mean(1))


def interval(mean, samples):
    return float(mean), float(np.nanpercentile(samples, 2.5)), float(np.nanpercentile(samples, 97.5))


def paired(a, b):
    if len(a) != len(b):
        raise ValueError('Paired samples must have equal length')
    return boot_mean(np.asarray(a, float) - np.asarray(b, float))


def paired_questions(a, b, metric):
    return paired([a[q][metric] for q in a if q in b and np.isfinite(a[q][metric]) and np.isfinite(b[q][metric])],
                  [b[q][metric] for q in a if q in b and np.isfinite(a[q][metric]) and np.isfinite(b[q][metric])])


def fmt(t, pct=True):
    return ' — ' if any(np.isnan(t)) else f'{t[0]*(100 if pct else 1):.1f} [{t[1]*(100 if pct else 1):.1f}, {t[2]*(100 if pct else 1):.1f}]'


def split_evidence(evidence, mode='timestamp'):
    """Group by session, retaining all turns of the latest evidence session.

    Archived timestamps include synthetic turn-index seconds. For timestamp mode
    compare sessions by their earliest archived evidence timestamp. Calendar mode
    reproduces the historical analysis exactly.
    """
    if mode == 'calendar':
        latest = max(e['date'][:10] for e in evidence)
        return ([e for e in evidence if e['date'][:10] != latest],
                [e for e in evidence if e['date'][:10] == latest])
    sessions = defaultdict(list)
    for e in evidence:
        sessions[e['sid']].append(datetime.fromisoformat(e['date']))
    start = {sid: min(times) for sid, times in sessions.items()}
    latest = max(start.values())
    return ([e for e in evidence if start[e['sid']] != latest],
            [e for e in evidence if start[e['sid']] == latest])


def lme_metrics(rows, orders, mode='timestamp', gold_sensitivity=False):
    result = {}
    for r in rows:
        order = orders[r['qid']]
        if r['kind'] == 'TR':
            oldest = min(r['evidence'], key=lambda e: e['date'])['id']
            result[r['qid']] = {'evidence@10': best_rank(order, [e['id'] for e in r['evidence']]) < 10,
                                'oldest@10': best_rank(order, [oldest]) < 10}
            continue
        old, new = split_evidence(r['evidence'], mode)
        if gold_sensitivity and r['qid'] == '618f13b2':
            old, new = new, old
        bo, bn = best_rank(order, [e['id'] for e in old]), best_rank(order, [e['id'] for e in new])
        record = {'old_rank': bo, 'new_rank': bn, 'dose_hi': len(old) > len(new),
                  'stale_wins': float(bo < bn) if np.isfinite(bo) or np.isfinite(bn) else np.nan}
        for k in (1, 5, 10):
            record.update({f'new@{k}': bn < k, f'old@{k}': bo < k, f'both@{k}': bo < k and bn < k})
        result[r['qid']] = record
    return result


def lme_table(rows, arms=None, mode='timestamp'):
    """Historical public table interface, with corrected timestamp grouping."""
    res = {'KU': {}, 'TR': {}}
    for arm in arms or ARMS:
        metrics = lme_metrics(rows, {r['qid']: ranked(arm, r['pool']) for r in rows}, mode)
        ku = [metrics[r['qid']] for r in rows if r['kind'] == 'KU']
        tr = [metrics[r['qid']] for r in rows if r['kind'] == 'TR']
        res['KU'][arm] = {m: [r[m] for r in ku if np.isfinite(r[m])] for m in ('stale_wins', 'new@1', 'new@5', 'new@10')}
        for hi in (True, False):
            res['KU'][arm]['dose_hi' if hi else 'dose_lo'] = [r['stale_wins'] for r in ku if r['dose_hi'] == hi and np.isfinite(r['stale_wins'])]
        res['TR'][arm] = {m: [r[m] for r in tr] for m in ('evidence@10', 'oldest@10')}
    return res


def swaps_table(rows, arms=None):
    res = {}
    for arm in arms or ARMS:
        per = {}
        for r in rows:
            order = ranked(arm, r['pool'])
            top5 = [rep for rep, _ in order[:5]]
            corr = float(any(i in top5 for i in r['new_ids'] if i))
            cont = float(sum(i in top5 for i in r['old_ids'] if i))
            coll = float(np.mean([g in top5 for g in r['other_gold']])) if r['other_gold'] else np.nan
            bo, bn = best_rank(order, r['old_ids']), best_rank(order, r['new_ids'])
            stale = float(bo < bn) if np.isfinite(bo) or np.isfinite(bn) else np.nan
            key = (r['target_id'], r['n'], r['k'])
            if key in per:
                raise ValueError(f'Duplicate swap cell {key}')
            per[key] = (corr, cont, coll, stale)
        res[arm] = per
    return res


def validate_grid(rows):
    keys = [(r['target_id'], r['n'], r['k']) for r in rows]
    targets = {t for t, _, _ in keys}
    expected = {(t, n, k) for t in targets for n in (1, 3) for k in (0, 1, 2, 3, 5)}
    if len(targets) != 75 or len(keys) != len(expected) or set(keys) != expected:
        raise ValueError('Expected 75 unique targets with all ten cells exactly once')
    return sorted(targets)


def target_bootstrap(cells, targets, n=10000, seed=0):
    """Resample entire targets, including all selected cells together.

    Pool eligible cells in each replicate, retaining the original cell-weighted
    estimand even for metrics with missing/undefined cells.
    """
    sums, counts = np.zeros(len(targets)), np.zeros(len(targets))
    by_target = {t: i for i, t in enumerate(targets)}
    for key, value in cells.items():
        if np.isfinite(value):
            i = by_target[key[0]]
            sums[i] += value
            counts[i] += 1
    if not counts.sum():
        return np.nan, np.nan, np.nan
    idx = np.random.default_rng(seed).integers(0, len(targets), (n, len(targets)))
    denominator = counts[idx].sum(1)
    samples = np.divide(sums[idx].sum(1), denominator, out=np.full(n, np.nan), where=denominator > 0)
    return interval(sums.sum() / counts.sum(), samples)


def verify_swap_texts(rows, source):
    """Independently check archived variant text against the screened source targets."""
    targets = {r['target_id']: r for r in source}
    if len(source) != len(targets) or set(validate_grid(rows)) != targets.keys():
        raise ValueError('Source and archived target sets differ')
    checked = missing = 0
    for row in rows:
        target = targets[row['target_id']]
        text = {p['id']: p['text'] for p in row['pool']}
        for role, ids in [('old', row['old_ids']), ('new', row['new_ids'])]:
            if len(ids) != row['n' if role == 'old' else 'k'] or any(mid is None for mid in ids):
                raise ValueError(f'Invalid variant IDs for {row["target_id"]}')
            for j, mid in enumerate(ids, 1):
                if mid not in text:
                    missing += 1
                    continue
                if role == 'old' and j == 1:
                    expected = target['gold_chunk']
                else:
                    tag = hashlib.md5(f'{row["target_id"]}|{role}|{j}'.encode()).hexdigest()[:4]
                    body = target['body' if role == 'old' else 'swapped_body']
                    expected = f'{target["title"]} ({tag})\n{body}'
                if expected != text[mid]:
                    raise ValueError(f'Variant text mismatch: {row["target_id"]} {role} {j}')
                checked += 1
    return checked, missing
