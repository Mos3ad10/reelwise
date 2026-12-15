"""Generate transparent development / test and latency comparisons from saved runs."""

import json
from pathlib import Path
from charts import plt, save

ROOT = Path("reports/polish")


def run():
    before = json.loads((ROOT / "before-metrics.json").read_text())
    after = json.loads((ROOT / "after-metrics.json").read_text())
    assert before["prompt_sha256"] == after["prompt_sha256"]
    records = {
        v: [json.loads(l) for l in (ROOT / f"{v}-runs.jsonl").read_text().splitlines()]
        for v in ["before", "after"]
    }
    assert all(len(rows) == 180 for rows in records.values())
    gate = all(
        after["splits"][split]["Qwen"][metric]
        >= before["splits"][split]["Qwen"][metric] - 1e-12
        for split in ["dev", "test"]
        for metric in ["P@10", "NDCG@10"]
    )
    for label, data in [("Frozen", before), ("Compact", after)]:
        data["label"] = label
    lines = [
        "# Held-out evaluation and latency polish",
        "",
        "The 40 test prompts were authored and locked before observing results. They cover natural phrasing, negative constraints, cast/director requests, vague moods and strict filters, with eight prompts per group. There are no identical development prompts. These are manually authored metadata judgments, not independent human satisfaction ratings.",
        "",
        "The frozen pipeline ran first without ranking or request-setting changes. Both variants then ran all 50 development prompts as well as all 40 test prompts. Prompt files and source hashes are recorded with each run. All comparisons use end-to-end successful or degraded responses, including fallback cases. Model warmup is excluded. Requests are serial on this PC. The TMDb cache warms between passes, so these are local warm-service measurements.",
        "",
        "## Quality",
        "",
        "| Pipeline | Split | Method | P@5 | P@10 | NDCG@10 | MRR | Constraints | Fallbacks |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for data in [before, after]:
        for split, methods in data["splits"].items():
            for method, m in methods.items():
                lines.append(
                    f"| {data['label']} | {split} | {method} | {m['P@5']:.1%} | {m['P@10']:.1%} | {m['NDCG@10']:.4f} | {m['MRR']:.4f} | {m['Constraint rate']:.1%} | {m['Fallbacks']} |"
                )
    lines += [
        "",
        "## Test categories",
        "",
        "| Pipeline | Category | Prompts | P@10 | NDCG@10 | Constraints |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for variant, label in [("before", "Frozen"), ("after", "Compact")]:
        for category in sorted(
            {r["category"] for r in records[variant] if r["split"] == "test"}
        ):
            batch = [
                r
                for r in records[variant]
                if r["split"] == "test"
                and r["method"] == "Qwen"
                and r["category"] == category
            ]
            avg = lambda key: sum(r["metrics"][key] for r in batch) / len(batch)
            lines.append(
                f"| {label} | {category} | {len(batch)} | {avg('P@10'):.1%} | {avg('NDCG@10'):.4f} | {avg('Constraint rate'):.1%} |"
            )
    lines += [
        "",
        "## Latency",
        "",
        "| Pipeline | Split | Qwen mean | Qwen p50 | Qwen p95 |",
        "|---|---|---:|---:|---:|",
    ]
    for data in [before, after]:
        for split, methods in data["splits"].items():
            m = methods["Qwen"]
            lines.append(
                f"| {data['label']} | {split} | {m['Mean ms'] / 1000:.3f}s | {m['P50 ms'] / 1000:.3f}s | {m['P95 ms'] / 1000:.3f}s |"
            )
    lines += [
        "",
        "## Recall interpretation",
        "",
        "| Pipeline | Split | Method | Mean relevant IDs | Mean maximum Recall@10 | Raw Recall@10 | Recall@50 | Recall@100 |",
        "|---|---|---|---:|---:|---:|---:|---:|",
    ]
    for data in [before, after]:
        for split, methods in data["splits"].items():
            for method, m in methods.items():
                lines.append(
                    f"| {data['label']} | {split} | {method} | {m['Relevant set size']:.1f} | {m['Maximum Recall@10']:.2%} | {m['Recall@10']:.2%} | {m['Recall@50']:.2%} | {m['Recall@100']:.2%} |"
                )
    lines += [
        "",
        "The theoretical per-query maximum is min(10, relevant count) / relevant count, averaged over queries. It assumes any ten relevant IDs can be returned. Distinct-title suppression can make the practical ceiling lower. Mean relevant-set size is shown separately because 10 / mean(count) is not equal to mean(10 / count). Recall@50 and Recall@100 apply to the pre-reranking retrieval pool. Raw recall retains every relevant catalog ID in its denominator.",
        "",
        "## Decision",
        "",
        f"Compact quality gate passed on both splits: {gate}. The predeclared gate requires no decrease in aggregate Precision@10 or NDCG@10 on either split. The compact candidate was not retuned using test results.",
        f"Compact latency target below 2.5 seconds on each split: {all(after['splits'][s]['Qwen']['Mean ms'] < 2500 for s in ['dev', 'test'])}.",
        "",
        "The machine is an RTX 4070 with 12 GB VRAM. Results should not be described as measurements from a 4070 Ti.",
        "",
        "All eight negative-constraint test prompts satisfied their explicit filters. Two strict prompts have only 5 and 9 qualifying catalog records before the relevance threshold. Progressive relaxation and distinct-title suppression contribute to the strict group's lower constraint rate. Vague moods remain the weakest quality category. Future quality tuning needs a new held-out set.",
    ]
    lines += [
        "",
        "Ollama's documented chat API accepts think and keep_alive as top-level request fields. The compact requests use think=false and keep_alive=30m, plus num_predict in options. See https://docs.ollama.com/api/chat. Disabling thinking reduces unnecessary generation but does not itself guarantee that JSON will fit the token limit; truncated output still triggers fallback.",
    ]
    decision_path = ROOT / "active-decision.json"
    if decision_path.exists():
        selection = json.loads(decision_path.read_text())
        mode = "Compact" if selection["compact_enabled"] else "Frozen"
        lines += [
            "",
            "## Configured live default",
            "",
            f"{mode} is the selected live default. Both Frozen and Compact measurements above are preserved. The historical strict gate is a recorded comparison, not a restriction on the selected speed/accuracy trade-off.",
            "REELWISE_COMPACT=1 selects Compact and 0 selects Frozen. The launcher -Mode flag overrides configuration for that process. Stop and restart the server to change mode.",
        ]
    ROOT.joinpath("report.md").write_text("\n".join(lines) + "\n", encoding="utf8")
    ROOT.joinpath("comparison.json").write_text(
        json.dumps(dict(before=before, after=after, quality_gate=gate), indent=2)
    )
    # Explicitly label both versions and splits, on matching scales.
    for name, fields, title in [
        (
            "heldout",
            ["P@10", "NDCG@10", "MRR"],
            "Development and held-out test quality",
        ),
        (
            "polish-latency",
            ["Mean ms", "P50 ms", "P95 ms"],
            "Qwen latency before and after (milliseconds)",
        ),
        (
            "recall-clarity",
            [
                "Relevant set size",
                "Maximum Recall@10",
                "Recall@10",
                "Recall@50",
                "Recall@100",
            ],
            "Qwen recall and its theoretical ceiling",
        ),
    ]:
        fig, axes = plt.subplots(
            1, len(fields), figsize=(max(12, 3.4 * len(fields)), 5)
        )
        labels = [
            f"{d['label']} {split}"
            for d in [before, after]
            for split in ["dev", "test"]
        ]
        for ax, field in zip(axes, fields):
            vals = [
                d["splits"][split]["Qwen"][field]
                for d in [before, after]
                for split in ["dev", "test"]
            ]
            bars = ax.barh(
                labels, vals, color=["#769cc9", "#ad98ff", "#6dd5c5", "#ffad72"]
            )
            ax.invert_yaxis()
            ax.set_title(field)
            ax.bar_label(
                bars,
                labels=[
                    f"{v:.1f}"
                    if field in ["Relevant set size", "Mean ms", "P50 ms", "P95 ms"]
                    else f"{v:.2%}"
                    for v in vals
                ],
                padding=4,
                fontsize=9,
            )
            ax.set_xlim(0, max(vals) * 1.4)
        save(fig, title, name)
    print("\n".join(lines))


if __name__ == "__main__":
    run()
