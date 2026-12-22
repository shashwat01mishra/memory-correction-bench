"""Study 1: corrected intervals, fidelity verdict, and agreement between RESULTS.md and the replay."""
import ast
import json
import re
import unittest
from pathlib import Path

import numpy as np

from mcb import analyze, study1_fidelity as fid

ROOT = Path(__file__).resolve().parents[1]
NAMES = {'A0 semantic': 'A0_semantic', 'A1 Mem0': 'A1_mem0', 'A2 no entity': 'A2_no_entity',
         **{f'A3 recency {r}': f'A3_recency_{r}' for r in ('0.1', '0.3', '0.5')},
         **{f'A4 collapse {t}': f'A4_collapse_{t}' for t in ('0.85', '0.90', '0.95')}}


def table(text):
    for line in text.splitlines():
        cells = [c.strip().replace('**', '').replace('−', '-') for c in line.lstrip('> ').strip('|').split('|')]
        if cells[0] in NAMES:
            yield NAMES[cells[0]], cells[1:]


class AnalysisTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lme, cls.swaps = fid.raw('lme'), fid.raw('swaps')

    def test_grid(self):
        self.assertEqual(len(analyze.validate_grid(self.swaps)), 75)
        with self.assertRaises(ValueError):
            analyze.validate_grid(self.swaps[:-1] + [self.swaps[0]])

    def test_target_bootstrap_matches_direct_draws(self):
        targets = [f'q{i:02d}' for i in range(75)]
        cells = {(t, n, k): float(i < 35) for i, t in enumerate(targets) for n in (1, 3) for k in (1, 2, 3, 5)}
        matrix = np.array([[cells[t, n, k] for n in (1, 3) for k in (1, 2, 3, 5)] for t in targets])
        idx = np.random.default_rng(0).integers(0, 75, (10000, 75))
        expected = analyze.interval(matrix.mean(), matrix[idx].mean((1, 2)))
        self.assertEqual(analyze.target_bootstrap(cells, targets), expected)
        self.assertNotEqual(analyze.boot_mean(list(cells.values())), expected)
        cells[targets[0], 1, 1] = matrix[0, 0] = np.nan
        np.testing.assert_allclose(analyze.target_bootstrap(cells, targets),
                                   analyze.interval(np.nanmean(matrix), np.nanmean(matrix[idx], (1, 2))))

    def test_timestamp_grouping(self):
        changed = [r['qid'] for r in self.lme if r['kind'] == 'KU'
                   and analyze.split_evidence(r['evidence']) != analyze.split_evidence(r['evidence'], 'calendar')]
        self.assertCountEqual(changed, ['618f13b2', 'a2f3aa27', '0977f2af'])


class DocumentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results = (ROOT / 'RESULTS.md').read_text()
        cls.replay = (ROOT / 'results/research_integrity_replay.md').read_text()

    def test_d1_tables(self):
        cal = self.replay.split('## D1 — calendar')[1].split('## D1 — timestamp')[0]
        rows = list(table(self.results.split('### D1 — LongMemEval-S cleaned')[1].split('### D2')[0]))
        self.assertEqual(len(rows), 9)
        for name, v in rows:
            self.assertIn(f'| {name} | ' + ' | '.join(v[:4]) + ' |', cal)
            self.assertIn(f'| {name} | ' + ' | '.join(v[4:]) + ' |', cal)

    def test_d2_tables_use_target_intervals(self):
        d2 = self.replay.split('## D2 target-level bootstrap')[1].split('| Contrast |')[0]
        new = {}
        for line in d2.splitlines():
            cells = [c.strip() for c in line.strip('|').split('|')]
            if cells[0] in NAMES.values():
                new[cells[0]] = [c.split(' → ')[1] for c in cells[1:]]
        main = list(table(self.results.split('### D2 — 75 controlled swaps')[1].split('A1 correction@5 by cell')[0]))
        extra = list(table(self.results.split('**Exploratory (not preregistered)**')[1].split('With old and new')[0]))
        self.assertEqual((len(main), len(extra)), (5, 5))
        for name, v in main:
            self.assertEqual(v, [new[name][0]] + [x.split(' [')[0] for x in new[name][1:5]])
        for name, v in extra:
            self.assertEqual(v, new[name][-2:])

    def test_verdict_table_contrasts(self):
        plain = self.results.replace('−', '-').replace('+', '').replace('**', '')
        for label, unit in (('H1c correction n3−n1', ' pts'), ('H2 D2 copy penalty A1−A2', ' pts'), ('H4a correction A4−A1', ''),
                            ('H4a contamination A4−A1', ''), ('H4a collateral A4−A1', '')):
            row = next(x for x in self.replay.splitlines() if x.startswith(f'| {label} |'))
            self.assertIn(row.strip('|').split('|')[2].strip().replace(' [', f'{unit} ['), plain)

    def test_figure_uses_corrected_intervals(self):
        from mcb.fig_headline import values
        d1, swaps, _ = values()
        self.assertEqual(d1[0], (57.1, 45.7, 68.6))
        self.assertEqual(swaps, [(55.2, 45.5, 64.7), (0.0, 0.0, 0.0), (1.4, 0.0, 4.4)])

    def test_no_old_d2_interval_outside_correction_note(self):
        body = self.results.split('> ## Correction — 2026-12-11')[1].replace('−', '-').replace('+', '')
        d2 = self.replay.split('## D2 target-level bootstrap')[1].split('A1 fixed-cell')[0]
        pairs = re.findall(r'(\[[^\]]+\]) → \S+ (\[[^\]]+\])', d2)
        pairs += re.findall(r'\| -?[\d.]+ (\[[^\]]+\]) \| -?[\d.]+ (\[[^\]]+\]) \|', d2)
        old = {a for a, b in pairs} - {b for a, b in pairs}
        self.assertGreater(len(old), 40)
        self.assertEqual([x for x in old if x in body], [])
        readme = (ROOT / 'README.md').read_text()
        self.assertNotIn('12.7', readme)
        self.assertNotIn('each extra stale copy', readme)

    def test_readme_headline_numbers_match_replay(self):
        readme = (ROOT / 'README.md').read_text()
        cal = self.replay.split('## D1 — calendar')[1].split('## D1 — timestamp')[0]
        row = lambda arm, a, b: next(x for x in cal.split(a)[1].split(b)[0].splitlines() if x.startswith(f'| {arm} |')).split('|')[2:-1]
        num = lambda cell: [round(float(x)) for x in re.findall(r'[\d.]+', cell)]
        stale, top1, top5, _ = row('A1_mem0', '### CURRENT', '### PAST')
        self.assertEqual((num(stale), num(top1)[0], num(top5)), ([59, 46, 71], 21, [98, 95, 100]))
        self.assertEqual(num(row('A1_mem0', '### KU', '### TR')[0]), [57, 46, 69])
        self.assertEqual([num(row(a, '### PAST', '### BOTH')[1])[0] for a in ('A1_mem0', 'A3_recency_0.3')], [89, 56])
        for text in ('**59 %** (95 % CI 46–71 %)', '57 % [46, 69]', 'top 5 for 98 %**', '(95–100 %)', 'only 21 %', '56 % instead of 89 %', '9.3 points [4.3, 15.0]'):
            self.assertIn(text, readme)


class FidelityTests(unittest.TestCase):
    def test_a1_rules(self):
        c = [dict(id='a', sem=.5, bm25=0, ent=0), dict(id='b', sem=.5, bm25=0, ent=0),
             dict(id='low', sem=.05, bm25=1, ent=.5), dict(id='c', sem=.4, bm25=0, ent=.5)]
        ids = lambda **k: [r['id'] for r in fid.a1_order(c, False, True, **k)]
        self.assertEqual(ids(), ['c', 'a', 'b'])               # threshold drops 'low'; ties keep input order
        self.assertEqual(ids(entity=False), ['a', 'b', 'c'])   # the negative control differs

    def test_runner_does_not_import_patching_modules(self):
        tree = ast.parse((ROOT / 'mcb/study1_fidelity.py').read_text())
        used = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)} | \
               {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        self.assertFalse(used & {'mcb.store', 'mcb.run_lme', 'mcb.run_swaps'})

    def test_verdict_recomputes_from_saved_responses(self):
        saved = json.loads((ROOT / 'results/study1_fidelity/verdict.json').read_text())
        lme, swaps = fid.raw('lme'), fid.raw('swaps')
        d1 = fid.saved('d1', [r['qid'] for r in lme], fid.d1_key)
        d2 = fid.saved('d2', [fid.d2_key(r) for r in swaps], fid.d2_key)
        self.assertEqual((len(d1), len(d2)), (197, 750))
        a = fid.compare(d1, {r['qid']: r for r in lme}, fid.d1_key)
        b = fid.compare(d2, {fid.d2_key(r): r for r in swaps}, fid.d2_key)
        for k, v in saved['matches'].items():
            self.assertEqual(a[k] + b[k], v)
        self.assertEqual((a['A_asrun'] + b['A_asrun'], a['A_literal'] + b['A_literal']), (947, 947))
        for c in d1 + d2:  # A1 recomputed from saved components, not read from the saved ranking
            s = c['asrun']
            self.assertEqual([r['id'] for r in fid.a1_order(s['cands'], s['has_bm25'], s['has_entity'], s['threshold'])[:10]],
                             [r['id'] for r in c['public']['results']])

    def test_hypotheses_from_public_search(self):
        saved = json.loads((ROOT / 'results/study1_fidelity/verdict.json').read_text())
        self.assertEqual(json.loads(json.dumps(fid.old_numbers())), saved['from_archive'])
        self.assertEqual(saved['from_public_search'], saved['from_archive'])


if __name__ == '__main__':
    unittest.main()
