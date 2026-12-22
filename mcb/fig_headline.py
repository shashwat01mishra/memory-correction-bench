"""Draw results/fig_headline.png from results/research_integrity_replay.md (D2 bars use target-level intervals)."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARMS = ["A1_mem0", "A3_recency_0.3", "A4_collapse_0.90"]


def values():
    """Three panels of (mean, low, high) per arm, in percent."""
    text = (ROOT / "results/research_integrity_replay.md").read_text()
    d1 = text.split("## D1 — calendar")[1].split("## D1 — timestamp")[0]
    parts = [(d1.split("### KU")[1].split("### TR")[0], 1), (text.split("## D2 target-level bootstrap")[1].split("| Contrast |")[0], 6),
             (d1.split("### TR")[1].split("### CURRENT")[0], 2)]
    out = []
    for section, col in parts:
        rows = {c[0].strip(): c for c in (line.strip("|").split("|") for line in section.splitlines() if line.startswith("| A"))}
        out.append([tuple(map(float, re.findall(r"-?[\d.]+", rows[a][col].split("→")[-1]))) for a in ARMS])
    return out


def main():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    ink = "#1b2236"
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9.5, "axes.spines.top": False, "axes.spines.right": False})
    titles = ["LongMemEval knowledge updates:\nstale evidence outranks the update", "controlled swaps:\na stale copy outranks every correction",
              "cost check — temporal questions:\noldest evidence still in top 10"]
    fig, axs = plt.subplots(1, 3, figsize=(10.2, 3.3))
    for ax, title, vals in zip(axs, titles, values()):
        mean = [v[0] for v in vals]
        ax.bar(range(3), mean, color=["#e8664f", "#2a9d8f", "#7d5bd6"], width=.6, capsize=3, ecolor=ink,
               yerr=[[m - v[1] for m, v in zip(mean, vals)], [v[2] - m for m, v in zip(mean, vals)]])
        for i, v in enumerate(vals):
            ax.text(i, v[2] + 2, f"{v[0]:.0f}%", ha="center", fontweight="bold", color=ink)
        ax.set_xticks(range(3), ["Mem0 OSS\n(default ranking)", "+ recency\nterm (0.3)", "+ claim\ncollapse"], fontsize=8.5)
        ax.set_ylim(0, 105)
        ax.set_title(title, fontsize=9.5, color=ink)
    fig.suptitle("open-source Mem0 2.2.1, retrieval only, 95% bootstrap CIs (swaps: whole targets resampled)", fontsize=8.5, color="#5f687a")
    fig.tight_layout()
    fig.savefig(ROOT / "results/fig_headline.png", dpi=160)


if __name__ == "__main__":
    main()
