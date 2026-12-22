"""Reproduce Study 1 from immutable gzip archives, including legacy comparisons."""
import argparse
import json
from pathlib import Path

import numpy as np

from mcb.analyze import (boot_mean, fidelity, fmt, lme_metrics, load, paired_questions,
                         prepare_embeddings, ranked, swaps_table,
                         target_bootstrap, validate_grid, interval, verify_swap_texts)
from mcb.arms import ARMS

ROOT = Path(__file__).resolve().parents[1]
A1, A2, A3, A4 = 'A1_mem0', 'A2_no_entity', 'A3_recency_0.3', 'A4_collapse_0.90'


def summary(records, metric):
    return boot_mean([r[metric] for r in records.values() if np.isfinite(r[metric])])


def select(records, ids):
    return {q: r for q, r in records.items() if q in ids}


def positive(ci):
    return ci[1] > 0


def negative(ci):
    return ci[2] < 0


def includes_zero(ci):
    return ci[1] <= 0 <= ci[2]


def verdict(flag):
    return 'PASS' if flag else 'FAIL'


def d2_intervals(cells, targets, legacy_row_order=False):
    # The legacy report used sorted (target,n,k) cells and ignored clustering.
    keys = cells if legacy_row_order else sorted(cells)
    return boot_mean([cells[k] for k in keys if np.isfinite(cells[k])]), target_bootstrap(cells, targets)


def d2_report(rows):
    targets = validate_grid(rows)
    table = swaps_table(rows)
    lines = ['## D2 target-level bootstrap', '', 'Every entry is legacy cell bootstrap → corrected target bootstrap. Rates are percentages; contamination is counts.', '',
             '| Arm | Correction@5 | n=1 | n=3 | Contamination@5 | Collateral@5 | Stale-wins (exploratory) | Copy penalty (pts) |',
             '|---|---|---|---|---|---|---|---|']
    def vals(arm, idx, n=None):
        return {k: v[idx] for k, v in table[arm].items() if k[2] >= 1 and (n is None or k[1] == n)}
    def subtract(a, b):
        if a.keys() != b.keys():
            raise ValueError('Paired D2 cells disagree')
        return {key: a[key] - b[key] for key in a}
    def dose(arm, idx):
        return {key: table[arm][(key[0], 3, key[2])][idx] - value for key, value in vals(arm, idx, 1).items()}
    def compare(cells, pct=True, legacy_row_order=False):
        old, new = d2_intervals(cells, targets, legacy_row_order)
        return f'{fmt(old, pct)} → {fmt(new, pct)}'
    for arm in ARMS:
        metrics = [vals(arm, 0), vals(arm, 0, 1), vals(arm, 0, 3), vals(arm, 1), vals(arm, 2), vals(arm, 3), dose(arm, 0)]
        lines.append('| ' + arm + ' | ' + ' | '.join(compare(m, pct=i != 3, legacy_row_order=i >= 5) for i, m in enumerate(metrics)) + ' |')
    contrasts = {'H1c correction n3−n1': dose(A1, 0), 'H1c contamination n3−n1': dose(A1, 1),
                 'H2 D2 copy penalty A1−A2': subtract(dose(A1, 0), dose(A2, 0)),
                 'H4a correction A4−A1': subtract(vals(A4, 0), vals(A1, 0)),
                 'H4a contamination A4−A1': subtract(vals(A4, 1), vals(A1, 1)),
                 'H4a collateral A4−A1': subtract(vals(A4, 2), vals(A1, 2))}
    lines += ['', '| Contrast | Legacy | Corrected |', '|---|---|---|']
    estimates = {}
    for name, cells in contrasts.items():
        old, new = d2_intervals(cells, targets)
        estimates[name] = new
        lines.append(f'| {name} | {fmt(old, "contamination" not in name)} | {fmt(new, "contamination" not in name)} |')
    h1c = negative(estimates['H1c correction n3−n1']) and estimates['H1c contamination n3−n1'][0] > 0
    h4a = positive(estimates['H4a correction A4−A1']) and negative(estimates['H4a contamination A4−A1']) and abs(estimates['H4a collateral A4−A1'][0]) <= .02
    lines += ['', 'A1 fixed-cell correction@5 (each cell already has one row per target):', '', '| n | k=0 | k=1 | k=2 | k=3 | k=5 |', '|---|---|---|---|---|---|']
    for n in (1, 3):
        lines.append(f'| {n} | ' + ' | '.join(fmt(target_bootstrap({key: v[0] for key, v in table[A1].items() if key[1:] == (n, k)}, targets)) for k in (0, 1, 2, 3, 5)) + ' |')
    return lines, {'H1c': verdict(h1c), 'H4a': verdict(h4a)}, estimates['H2 D2 copy penalty A1−A2']


def d1_report(rows, labels, mode, orders, d2_h2, sensitivity=False):
    groups = {g: {q for q, label in labels.items() if label == g} for g in ('CURRENT', 'PAST', 'BOTH')}
    groups['KU'] = set(labels)
    groups['TR'] = {r['qid'] for r in rows if r['kind'] == 'TR'}
    all_metrics = {arm: lme_metrics(rows, order, mode, sensitivity) for arm, order in orders.items()}
    title = 'gold-order sensitivity for 618f13b2' if sensitivity else mode
    lines = [f'## D1 — {title}', '']
    for group, metrics in [('KU', ('stale_wins', 'new@1', 'new@5', 'new@10')), ('TR', ('evidence@10', 'oldest@10')),
                           ('CURRENT', ('stale_wins', 'new@1', 'new@5', 'new@10')),
                           ('PAST', ('old@1', 'old@5', 'old@10')), ('BOTH', ('both@1', 'both@5', 'both@10'))]:
        lines += [f'### {group} (n={len(groups[group])})', '', '| Arm | ' + ' | '.join(metrics) + ' |', '|---|' + '---|' * len(metrics)]
        for arm, records in all_metrics.items():
            sub = select(records, groups[group])
            lines.append('| ' + arm + ' | ' + ' | '.join(fmt(summary(sub, m)) for m in metrics) + ' |')
        lines.append('')
    def cohort(arm, group):
        return select(all_metrics[arm], groups[group])
    def diff(a, b, group, metric):
        return paired_questions(cohort(a, group), cohort(b, group), metric)
    contrasts = {'H2 D1 KU stale A1−A2': diff(A1, A2, 'KU', 'stale_wins'),
                 'H3 KU new@5 A3−A1': diff(A3, A1, 'KU', 'new@5'), 'H3 TR oldest@10 A3−A1': diff(A3, A1, 'TR', 'oldest@10'),
                 'H4b KU new@5 A4−A1': diff(A4, A1, 'KU', 'new@5'), 'H4c TR oldest@10 A4−A1': diff(A4, A1, 'TR', 'oldest@10'),
                 'CURRENT stale A3−A1': diff(A3, A1, 'CURRENT', 'stale_wins'), 'CURRENT new@1 A3−A1': diff(A3, A1, 'CURRENT', 'new@1'),
                 'CURRENT new@5 A3−A1': diff(A3, A1, 'CURRENT', 'new@5'), 'PAST old@5 A3−A1': diff(A3, A1, 'PAST', 'old@5'),
                 'CURRENT stale A1−A2': diff(A1, A2, 'CURRENT', 'stale_wins'), 'CURRENT new@5 A4−A1': diff(A4, A1, 'CURRENT', 'new@5')}
    lines += ['| Paired contrast | Estimate (pts) |', '|---|---|']
    lines += [f'| {key} | {fmt(value)} |' for key, value in contrasts.items()]
    a1 = cohort(A1, 'KU')
    hi, lo = ([r['stale_wins'] for r in a1.values() if r['dose_hi'] == flag and np.isfinite(r['stale_wins'])] for flag in (True, False))
    dose = (np.nan,)*3
    if hi and lo:
        rng = np.random.default_rng(0)
        dose = interval(np.mean(hi)-np.mean(lo), [rng.choice(hi, len(hi)).mean()-rng.choice(lo, len(lo)).mean() for _ in range(10000)])
    lines += ['', f'H1b: high-dose n={len(hi)}, remaining n={len(lo)}; descriptive difference {fmt(dose)} pts.']
    # The original minimum group size was not registered. Apply the literal rule and flag low power.
    v = {'H1a': verdict(summary(a1, 'stale_wins')[1] > .1),
         'H1b': (verdict(positive(dose)) + ' (very small high-dose group)' if min(len(hi), len(lo)) < 3 else verdict(positive(dose))) if hi and lo and not includes_zero(dose) else 'underpowered',
         'H2': verdict(positive(contrasts['H2 D1 KU stale A1−A2']) or negative(d2_h2)),
         'H3': verdict(positive(contrasts['H3 KU new@5 A3−A1']) and negative(contrasts['H3 TR oldest@10 A3−A1'])),
         'H4b': verdict(includes_zero(contrasts['H4b KU new@5 A4−A1'])),
         'H4c': verdict(contrasts['H4c TR oldest@10 A4−A1'][2] >= 0)}
    lines += ['', f'CURRENT H1a (post-label correction): {fmt(summary(cohort(A1, "CURRENT"), "stale_wins"))}; {verdict(summary(cohort(A1, "CURRENT"), "stale_wins")[1] > .1)}.']
    return lines, v, all_metrics


def generate(lme, swaps, labels):
    for name, rows in [('D1', lme), ('D2', swaps)]:
        ok, total = fidelity(rows)
        if not total or ok / total < .99:
            raise ValueError(f'{name} fidelity failed: {ok}/{total}')
    prepare_embeddings(lme + swaps)
    orders = {a: {r['qid']: ranked(a, r['pool']) for r in lme} for a in ARMS}
    d2, v2, h2 = d2_report(swaps)
    before, vb, mb = d1_report(lme, labels, 'calendar', orders, h2)
    after, va, ma = d1_report(lme, labels, 'timestamp', orders, h2)
    sensitivity, _, _ = d1_report(lme, labels, 'timestamp', orders, h2, True)
    lines = ['# Study 1 replay', '', f'Archive consistency (A1 recomputed from saved components vs IDs saved by the scorer hook; not a fidelity check, see FIDELITY_PLAN.md): D1 {fidelity(lme)}, D2 {fidelity(swaps)}.', '']
    lines += before + [''] + after + [''] + d2
    lines += ['', '## Verdicts', '', '| Hypothesis | Calendar (target bootstrap D2) | Timestamp (target bootstrap D2) |', '|---|---|---|']
    vb.update(v2); va.update(v2)
    lines += [f'| {h} | {vb[h]} | {va[h]} |' for h in ('H1a','H1b','H1c','H2','H3','H4a','H4b','H4c')]
    lines += ['', '## Every changed question-level retrieval metric', '', 'Ranks are 1-based here; ∞ means absent. Only changed metrics are listed (TRUE/FALSE shown as 1/0).', '', '| Question | Arm | Changes calendar → timestamp |', '|---|---|---|']
    for r in lme:
        q = r['qid']
        for a in ARMS:
            changes = []
            for m, old in mb[a][q].items():
                new = ma[a][q][m]
                if old == new or (np.isnan(old) and np.isnan(new)):
                    continue
                def show(x):
                    return str(int(x)+1) if m.endswith('_rank') and np.isfinite(x) else '∞' if np.isinf(x) else str(int(x)) if np.isfinite(x) else 'undefined'
                changes.append(f'{m} {show(old)} → {show(new)}')
            if changes:
                lines.append(f'| {q} | {a} | ' + '; '.join(changes) + ' |')
    lines += ['', '## Sensitivity (semantic order for contradictory sneaker question)', '', 'This is exploratory and swaps the chronological old/new assignments only for 618f13b2.', ''] + sensitivity
    return '\n'.join(lines) + '\n'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', type=Path, default=ROOT / 'results/research_integrity_replay.md')
    ap.add_argument('--targets', type=Path, help='Optional local screened swap targets JSONL for independent text verification')
    args = ap.parse_args()
    labels = {q['qid']: q['label'] for q in json.loads((ROOT / 'results/ku_labels.json').read_text())['questions']}
    swaps = load(ROOT / 'results/raw/swaps.jsonl.gz')
    if args.targets:
        checked, missing = verify_swap_texts(swaps, load(args.targets))
        print(f'Swap texts verified: {checked}; absent from archived pools: {missing}')
    text = generate(load(ROOT / 'results/raw/lme.jsonl.gz'), swaps, labels)
    args.out.write_text(text)
    print(f'Wrote {args.out}')


if __name__ == '__main__':
    main()
