"""Regenerate current-data comparison figures and a compact migration report."""

import json
from pathlib import Path
import numpy as np
from charts import plt, colors, save


def build():
    metrics = json.loads(Path("reports/metrics.json").read_text())
    splits = metrics["splits"]
    for name, fields, title in [
        (
            "heldout",
            ["P@10", "NDCG@10", "Constraint rate"],
            "Development and held-out metadata evaluation",
        ),
        ("comparison", ["P@10", "NDCG@10", "MRR"], "Hybrid and Qwen on real movies"),
        (
            "polish-latency",
            ["Mean ms", "P95 ms"],
            "Ranking latency by split and method",
        ),
        (
            "recall-clarity",
            ["Recall@10", "Maximum Recall@10"],
            "Recall@10 and its catalog-set ceiling",
        ),
    ]:
        fig, axes = plt.subplots(
            1, len(fields), figsize=(max(10, len(fields) * 4), 4.6), squeeze=False
        )
        methods = ["Hybrid", "Qwen"] if name == "comparison" else list(splits["dev"])
        for ax, field in zip(axes[0], fields):
            x = np.arange(len(methods))
            for offset, (split, label) in zip(
                [-0.18, 0.18], [("dev", "Dev"), ("test", "Held-out")]
            ):
                values = [splits[split][method][field] for method in methods]
                bars = ax.bar(
                    x + offset,
                    values,
                    0.36,
                    label=label,
                    color=colors[0 if split == "dev" else 2],
                )
                ax.bar_label(
                    bars,
                    labels=[
                        f"{v:.0f}"
                        if field in ("Mean ms", "P95 ms")
                        else (f"{v:.3f}" if v < 1 else f"{v:.1f}")
                        for v in values
                    ],
                    fontsize=7,
                    padding=3,
                )
            ax.set_xticks(x, methods, rotation=25, ha="right")
            ax.set_title(field)
            ax.legend(fontsize=8)
            if field in ("P@10", "NDCG@10", "MRR", "Constraint rate"):
                ax.set_ylim(0, 1.15)
            else:
                ax.set_ylim(0, ax.get_ylim()[1] * 1.15)
        save(fig, title, name)
    report = ["# Real TMDb migration measurements", "", metrics["protocol"], ""]
    for split in ["dev", "test"]:
        report += [
            f"## {split}",
            "",
            "| Method | P@10 | NDCG@10 | Constraints | Mean ms | Fallbacks |",
            "|---|---:|---:|---:|---:|---:|",
        ]
        for method, r in splits[split].items():
            report.append(
                f"| {method} | {r['P@10']:.3f} | {r['NDCG@10']:.3f} | {r['Constraint rate']:.3f} | {r['Mean ms']:.0f} | {r['Fallback rate']:.1%} |"
            )
        report.append("")
    report += [
        "Source and prompt hashes live in preprocessing.json, index.json and metrics.json. Historical synthetic results remain under synthetic-archive/ and polish/.",
        "No human relevance judgments or personalization study were collected.",
    ]
    revision = Path("reports/exclusion-regression.json")
    if revision.exists():
        report += ["", json.loads(revision.read_text())["evaluation_note"]]
    Path("reports/migration-report.md").write_text("\n".join(report), encoding="utf8")


if __name__ == "__main__":
    build()
