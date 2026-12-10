"""Turn work/*.jsonl into RESULTS numbers + charts. Decision rules are those of PREREGISTRATION.md."""
import json, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from mcb.analyze import lme_table, swaps_table, fidelity, boot_mean, paired, fmt
from mcb.arms import ARMS

INK, ALLOC, TEAL, GREY = "#1b2236", "#e8664f", "#2a9d8f", "#8f98ab"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9.5, "axes.spines.top": False, "axes.spines.right": False})


def load(p):
    return [json.loads(l) for l in open(p)]


def lme_section(rows, out):
    fo, fn = fidelity(rows)
    T = lme_table(rows)
    ku, tr = T["KU"], T["TR"]
    L = [f"### D1 — LongMemEval-S cleaned\n", f"Questions: {sum(r['kind']=='KU' for r in rows)} knowledge-update, {sum(r['kind']=='TR' for r in rows)} temporal-reasoning.  ",
         f"**Fidelity:** offline A1 reproduces Mem0's own top-10 for {fo}/{fn} queries ({100*fo/fn:.1f} %).\n",
         "| arm | KU stale-wins | KU new@1 | KU new@5 | KU new@10 | TR evidence@10 | TR oldest@10 |", "|---|---|---|---|---|---|---|"]
    for a in ARMS:
        L.append(f"| {a} | {fmt(boot_mean(ku[a]['stale_wins']))} (n={len(ku[a]['stale_wins'])}) | {fmt(boot_mean(ku[a]['new@1']))} | {fmt(boot_mean(ku[a]['new@5']))} | "
                 f"{fmt(boot_mean(ku[a]['new@10']))} | {fmt(boot_mean(tr[a]['evidence@10']))} | {fmt(boot_mean(tr[a]['oldest@10']))} |")
    V = {}
    sw = boot_mean(ku["A1_mem0"]["stale_wins"])
    V["H1a"] = (sw[1] > 0.10, f"A1 stale-wins {fmt(sw)}; rule: CI lower bound > 10 %")
    hi, lo = ku["A1_mem0"]["dose_hi"], ku["A1_mem0"]["dose_lo"]
    if len(hi) >= 3 and len(lo) >= 3:
        rng = np.random.default_rng(0)
        bs = [rng.choice(hi, len(hi)).mean() - rng.choice(lo, len(lo)).mean() for _ in range(10000)]
        d = (np.mean(hi) - np.mean(lo), np.percentile(bs, 2.5), np.percentile(bs, 97.5))
        V["H1b"] = (d[1] > 0, f"more-old-than-new (n={len(hi)}) minus rest (n={len(lo)}): {fmt(d)} pts; rule: CI excludes 0 (above)")
    else:
        V["H1b"] = (None, f"untestable: only {len(hi)} questions have more old than new evidence turns")
    # H2 (D1 part): paired over questions present in both lists (same questions, same filter)
    d2 = paired(ku["A1_mem0"]["stale_wins"], ku["A2_no_entity"]["stale_wins"])
    V["H2_D1"] = d2
    d3a = paired(ku["A3_recency_0.3"]["new@5"], ku["A1_mem0"]["new@5"])
    d3b = paired(tr["A3_recency_0.3"]["oldest@10"], tr["A1_mem0"]["oldest@10"])
    V["H3"] = (d3a[1] > 0 and d3b[2] < 0, f"KU new@5 {fmt(d3a)} pts (rule CI>0); TR oldest@10 {fmt(d3b)} pts (rule CI<0)")
    d4b = paired(ku["A4_collapse_0.90"]["new@5"], ku["A1_mem0"]["new@5"])
    V["H4b"] = (d4b[1] <= 0 <= d4b[2], f"KU new@5 A4−A1 {fmt(d4b)} pts; predicted: CI includes 0")
    d4c = paired(tr["A4_collapse_0.90"]["oldest@10"], tr["A1_mem0"]["oldest@10"])
    V["H4c"] = (d4c[2] >= 0, f"TR oldest@10 A4−A1 {fmt(d4c)} pts; rule: upper bound ≥ 0")
    # chart
    arms = ["A0_semantic", "A1_mem0", "A2_no_entity", "A3_recency_0.3", "A4_collapse_0.90"]
    lab = ["semantic\nonly", "Mem0\n(default)", "Mem0\nno entity", "Mem0 +\nrecency 0.3", "Mem0 +\ncollapse"]
    fig, axs = plt.subplots(1, 2, figsize=(8.6, 3.1))
    for ax, (vals, title, col) in zip(axs, [([ku[a]["stale_wins"] for a in arms], "knowledge updates: stale evidence\noutranks the update (lower is better)", ALLOC),
                                           ([tr[a]["oldest@10"] for a in arms], "temporal questions: oldest evidence\nin top 10 (higher is better)", TEAL)]):
        ms = [boot_mean(v) for v in vals]
        ax.bar(lab, [m[0] * 100 for m in ms], color=[GREY, col, col, col, col], width=.6,
               yerr=[[100 * (m[0] - m[1]) for m in ms], [100 * (m[2] - m[0]) for m in ms]], capsize=3, ecolor=INK)
        for i, m in enumerate(ms):
            ax.text(i, m[2] * 100 + 2, f"{m[0]*100:.0f}%", ha="center", fontsize=9, fontweight="bold", color=INK)
        ax.set_title(title, fontsize=9.5, color=INK); ax.set_ylim(0, 105); ax.tick_params(axis="x", labelsize=8)
    plt.tight_layout(); plt.savefig(out + "/fig_lme.png", dpi=160); plt.close()
    return "\n".join(L), V, T


def swaps_section(rows, out):
    fo, fn = fidelity(rows)
    S = swaps_table(rows)
    keys = sorted(S["A1_mem0"])
    def pooled(arm, metric_idx, n=None, kmin=1):
        return [S[arm][key][metric_idx] for key in keys if key[2] >= kmin and (n is None or key[1] == n)]
    L = ["### D2 — 75 controlled swaps (hipporag-entrenchment grid)\n",
         f"**Fidelity:** {fo}/{fn} ({100*fo/fn:.1f} %).\n",
         "| arm | correction@5 (k≥1) | n=1 | n=3 | contamination@5 (k≥1) | collateral@5 |", "|---|---|---|---|---|---|"]
    for a in ARMS:
        coll = [x for x in pooled(a, 2) if not np.isnan(x)]
        L.append(f"| {a} | {fmt(boot_mean(pooled(a,0)))} | {fmt(boot_mean(pooled(a,0,1)))} | {fmt(boot_mean(pooled(a,0,3)))} | "
                 f"{fmt(boot_mean(pooled(a,1)), pct=False)} | {fmt(boot_mean(coll))} |")
    # per-k table for A1
    L.append("\nA1 (Mem0 default) correction@5 by cell:\n\n| n \\ k | " + " | ".join(str(k) for k in (0, 1, 2, 3, 5)) + " |\n|---|---|---|---|---|---|")
    for n in (1, 3):
        L.append(f"| {n} | " + " | ".join(f"{100*np.mean([S['A1_mem0'][key][0] for key in keys if key[1]==n and key[2]==k]):.1f}" for k in (0, 1, 2, 3, 5)) + " |")
    V = {}
    # H1c: paired per (target,k) n=3 minus n=1
    def ndiff(arm, idx):
        d = []
        for key in keys:
            t, n, k = key
            if n == 1 and k >= 1:
                d.append(S[arm][(t, 3, k)][idx] - S[arm][key][idx])
        return d
    h1c = boot_mean(ndiff("A1_mem0", 0)); h1c_cont = boot_mean(ndiff("A1_mem0", 1))
    V["H1c"] = (h1c[2] < 0, f"correction@5 n=3 minus n=1: {fmt(h1c)} pts (rule CI<0); contamination@5 change {fmt(h1c_cont, pct=False)}")
    dd = np.array(ndiff("A1_mem0", 0)) - np.array(ndiff("A2_no_entity", 0))
    V["H2_D2"] = boot_mean(dd)
    a4 = paired(pooled("A4_collapse_0.90", 0), pooled("A1_mem0", 0))
    a4c = paired(pooled("A4_collapse_0.90", 1), pooled("A1_mem0", 1))
    c1 = [x for x in pooled("A1_mem0", 2)]; c4 = [x for x in pooled("A4_collapse_0.90", 2)]
    m = ~(np.isnan(c1) | np.isnan(c4))
    a4coll = paired(np.array(c4)[m], np.array(c1)[m])
    V["H4a"] = (a4[1] > 0 and a4c[2] < 0 and abs(a4coll[0]) <= 0.02,
                f"correction@5 A4−A1 {fmt(a4)} pts; contamination A4−A1 {fmt(a4c, pct=False)}; collateral {fmt(a4coll)} pts")
    # chart: correction@5 vs k for n=1,3 under A1 and A4
    fig, ax = plt.subplots(figsize=(6.4, 3.0))
    for arm, col, ls in [("A1_mem0", ALLOC, "-"), ("A4_collapse_0.90", TEAL, "-"), ("A0_semantic", GREY, ":")]:
        for n, mk in [(1, "o"), (3, "s")]:
            ys = [100 * np.mean([S[arm][key][0] for key in keys if key[1] == n and key[2] == k]) for k in (0, 1, 2, 3, 5)]
            ax.plot([0, 1, 2, 3, 5], ys, ls, marker=mk, color=col, label=f"{arm.split('_',1)[1]} n={n}")
    ax.set_xlabel("corrections added (k)"); ax.set_ylabel("correction@5 (%)"); ax.set_ylim(0, 100)
    ax.legend(fontsize=7.5, ncol=3, frameon=False); ax.set_title("controlled swaps: is a correction in Mem0's top 5?", fontsize=9.5, color=INK)
    plt.tight_layout(); plt.savefig(out + "/fig_swaps.png", dpi=160); plt.close()
    return "\n".join(L), V


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "."
    parts, verdicts = [], {}
    try:
        t, v, _ = lme_section(load("work/lme.jsonl"), out); parts.append(t); verdicts.update(v)
    except FileNotFoundError:
        pass
    try:
        t, v = swaps_section(load("work/swaps.jsonl"), out); parts.append(t); verdicts.update(v)
    except FileNotFoundError:
        pass
    print("\n\n".join(parts))
    print("\n### verdict inputs")
    for k, v in verdicts.items():
        print(k, v)


def swaps_exploratory(rows):
    """Exploratory (not preregistered): direct stale-vs-new contest, and each arm's copy penalty."""
    from mcb.analyze import ranked, best_rank, boot_mean, fmt
    out = ["\n**Exploratory (not preregistered).** stale-wins = some old copy outranks every correction (k ≥ 1, either in the pool); copy penalty = correction@5 at n = 3 minus n = 1, paired by (target, k).\n",
           "| arm | stale-wins (k≥1) | copy penalty (pts) |", "|---|---|---|"]
    from mcb.analyze import swaps_table
    S = swaps_table(rows)
    for arm in ["A0_semantic", "A1_mem0", "A2_no_entity", "A3_recency_0.3", "A4_collapse_0.90"]:
        sw = []
        for r in rows:
            if r["k"] < 1:
                continue
            order = ranked(arm, r["pool"])
            bo, bn = best_rank(order, r["old_ids"]), best_rank(order, r["new_ids"])
            if np.isfinite(bo) or np.isfinite(bn):
                sw.append(float(bo < bn))
        pen = [S[arm][(t, 3, k)][0] - S[arm][(t, 1, k)][0] for (t, n, k) in S[arm] if n == 1 and k >= 1]
        out.append(f"| {arm} | {fmt(boot_mean(sw))} (n={len(sw)}) | {fmt(boot_mean(pen))} |")
    return "\n".join(out)
