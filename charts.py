import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from build import catalog

OUT = Path("reports/figures")
OUT.mkdir(parents=True, exist_ok=True)
plt.rcParams.update(
    {
        "figure.facecolor": "#101421",
        "axes.facecolor": "#101421",
        "text.color": "#faf7f1",
        "axes.labelcolor": "#d6d9ea",
        "xtick.color": "#c9cde1",
        "ytick.color": "#c9cde1",
        "axes.edgecolor": "#373c51",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "font.size": 10,
    }
)
colors = ["#769cc9", "#8cb7d5", "#6dd5c5", "#ad98ff", "#ffad72"]


def save(fig, title, name):
    fig.suptitle(title, fontsize=16, fontweight="bold")
    fig.tight_layout(pad=1.6)
    fig.savefig(OUT / f"{name}.png", dpi=145)
    plt.close(fig)


def eda():
    d = catalog()
    counts = {}
    for field, label in [
        ("release_year", "Release year"),
        ("genre", "Genre memberships"),
        ("rating", "TMDb rating"),
        ("country", "Country"),
        ("original_language", "Original language"),
    ]:
        series = d[field]
        if field in ("genre", "country"):
            series = series.str.split("|").explode()
        c = series.value_counts()
        if field not in ("release_year", "rating"):
            c = c.head(15)
        counts[field] = c.to_dict()
        fig, ax = plt.subplots(figsize=(9, 4.6))
        if field in ("release_year", "rating"):
            ax.bar(
                c.index,
                c.values,
                color=colors[2],
                width=0.86 if field == "release_year" else 0.09,
            )
            ax.set_ylabel("Films")
        else:
            bars = ax.barh(c.index[::-1], c.values[::-1], color=colors[3])
            ax.bar_label(bars, padding=5, fmt="%.0f")
            ax.set_xlim(0, c.max() * 1.16)
        save(fig, label + "  /  100,000 records", field)
    cols = ["rating", "votes", "popularity_score"]
    corr = (
        d.drop(columns=["movie_id"])
        .replace(
            {
                "imdb_rating": {0: np.nan},
                "imdb_votes": {0: np.nan},
                "runtime_min": {0: np.nan},
            }
        )
        .corr(numeric_only=True)[cols]
    )
    fig, ax = plt.subplots(figsize=(8, 7))
    ax.imshow(corr, cmap="coolwarm", vmin=-1, vmax=1, aspect="auto")
    ax.set_xticks(range(3), cols)
    ax.set_yticks(range(len(corr)), corr.index)
    for (i, j), v in np.ndenumerate(corr.values):
        ax.text(
            j,
            i,
            f"{v:.2f}",
            ha="center",
            va="center",
            color="#121629" if abs(v) < 0.7 else "white",
        )
    save(
        fig,
        "Pearson correlation with TMDb rating, votes and popularity",
        "correlations",
    )
    Path("reports/distributions.json").write_text(
        json.dumps(
            dict(counts, correlations=corr.to_dict(), missing=d.isna().sum().to_dict()),
            indent=2,
        )
    )


def benchmark(rows):
    for name, fields, title in [
        ("ranking", ["P@5", "P@10", "Recall@10", "NDCG@10", "MRR"], "Ranking quality"),
        (
            "diversity",
            ["ILD", "Coverage %", "Constraint rate"],
            "Diversity, coverage and filter compliance",
        ),
        (
            "retrieval",
            (
                ["Relevant set size", "Maximum Recall@10"]
                if all("Relevant set size" in row for row in rows.values())
                else []
            )
            + ["Recall@10", "Recall@50", "Recall@100", "Oracle Recall@10 (cap25)"],
            "Retrieval recall and capped oracle recall",
        ),
        ("latency", ["Mean ms", "P95 ms"], "End-to-end ranking latency (ms)"),
        (
            "breakdown",
            ["Parsing", "Retrieval", "Reranking", "TMDb"],
            "Mean time by pipeline step (ms)",
        ),
    ]:
        fig, axes = plt.subplots(
            1, len(fields), figsize=(max(10, len(fields) * 2.6), 4.8), squeeze=False
        )
        for ax, f in zip(axes[0], fields):
            values = [r[f] for r in rows.values()]
            bars = ax.barh(range(len(rows)), values, color=colors, height=0.58)
            ax.invert_yaxis()
            ax.set_yticks(range(len(rows)), list(rows) if ax == axes[0, 0] else [])
            ax.set_xticks([])
            ax.set_title(f, loc="left")
            ax.bar_label(
                bars,
                labels=[f"{v:.3f}" if v < 1 else f"{v:,.1f}" for v in values],
                padding=4,
                fontsize=9,
            )
            ax.set_xlim(0, max(max(values) * 1.67, 0.001))
            ax.spines["bottom"].set_visible(False)
            ax.tick_params(axis="y", length=0, pad=8)
        save(fig, title, name)


if __name__ == "__main__":
    eda()
