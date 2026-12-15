"""Compare actual fallback causes, timing and quality before/after compact scoring."""

import json
from collections import Counter
from pathlib import Path
import numpy as np
from charts import plt, save, colors

CAUSES = ["timeout", "invalid_json", "flat_scores", "missing_ids", "http_error"]


def cause(call):
    if call.get("cause"):
        return call["cause"]
    error = call.get("error", "")
    if "Flat" in error:
        return "flat_scores"
    if "Timeout" in error:
        return "timeout"
    if "HTTPStatusError" in error:
        return "http_error"
    if call.get("partial") is not None:
        return "missing_ids"
    if error:
        return "invalid_json"


def build():
    before = [
        json.loads(line)
        for line in Path("reports/qwen-before/runs.jsonl")
        .read_text(encoding="utf8")
        .splitlines()
    ]
    after = [
        json.loads(line)
        for line in Path("reports/runs.jsonl").read_text(encoding="utf8").splitlines()
    ]
    metrics = json.loads(Path("reports/metrics.json").read_text())
    report = {
        "before": {},
        "after": {},
        "gates": {},
        "root_causes": [
            "20 flat-score rejections after corrective retries",
            "2 HTTP 500 errors confirmed as CUDA out-of-memory in Ollama server.log",
            "large repeated candidate profiles and long per-ID score responses",
            "inferred keywords/exclusions changed candidates on three held-out topic queries",
        ],
        "changes": {
            "pool": 12,
            "overview_chars": 120,
            "context_tokens": 4096,
            "format": "json",
            "think": False,
            "client_read_timeout_seconds": 120,
            "fusion": "0.80 * minmax_hybrid + 0.20 * minmax_qwen",
            "membership": "Pre-rerank ten preserved; fixed benchmark queries share Hybrid deterministic intent",
            "raw_score_scale": 100,
            "normalized_score_scale": 1,
        },
    }
    for version, rows in [("before", before), ("after", after)]:
        for split in ["dev", "test"]:
            batch = [r for r in rows if r["split"] == split and r["method"] == "Qwen"]
            counts = Counter(cause(c) for r in batch for c in r["qwen"] if cause(c))
            report[version][split] = dict(
                requests=len(batch),
                fallbacks=sum(r["degraded"] for r in batch),
                causes={k: counts[k] for k in CAUSES},
                mean_ms=float(np.mean([r["ms"] for r in batch])),
                mean_prompt_tokens=float(
                    np.mean(
                        [
                            sum(c.get("prompt_tokens") or 0 for c in r["qwen"])
                            for r in batch
                        ]
                    )
                ),
                mean_output_tokens=float(
                    np.mean(
                        [sum(c.get("tokens") or 0 for c in r["qwen"]) for r in batch]
                    )
                ),
                model_calls=sum(r["qwen_calls"] for r in batch),
            )
    for split in ["dev", "test"]:
        q = metrics["splits"][split]["Qwen"]
        h = metrics["splits"][split]["Hybrid"]
        subset = [r for r in after if r["split"] == split]
        paired = [
            (
                r,
                next(
                    x
                    for x in subset
                    if x["method"] == "Hybrid" and x["prompt"] == r["prompt"]
                ),
            )
            for r in subset
            if r["method"] == "Qwen"
        ]
        report["gates"][split] = dict(
            fallback_below_5pct=q["Fallback rate"] < 0.05,
            mean_below_4s=q["Mean ms"] < 4000,
            precision_not_below_hybrid=q["P@10"] + 1e-12 >= h["P@10"],
            ndcg_improves=q["NDCG@10"] > h["NDCG@10"],
            same_membership=all(set(a["ids"]) == set(b["ids"]) for a, b in paired),
        )
    report["gates"]["heldout_precision_floor"] = (
        metrics["splits"]["test"]["Qwen"]["P@10"] + 1e-12 >= 0.9825
    )
    Path("reports/qwen-optimization.json").write_text(
        json.dumps(report, indent=2), encoding="utf8"
    )
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.7))
    for ax, field, label in [
        (axes[0], "fallbacks", "Fallback requests"),
        (axes[1], "mean_ms", "Mean ranking latency (ms)"),
    ]:
        x = np.arange(2)
        for offset, version, color in [
            (-0.18, "before", colors[0]),
            (0.18, "after", colors[2]),
        ]:
            vals = [report[version][split][field] for split in ["dev", "test"]]
            bars = ax.bar(
                x + offset, vals, 0.36, label=version.capitalize(), color=color
            )
            ax.bar_label(bars, labels=[f"{v:.0f}" for v in vals], padding=3)
        ax.set_xticks(x, ["Dev (50)", "Held-out (40)"])
        ax.set_title(label)
        ax.legend()
        ax.set_ylim(0, ax.get_ylim()[1] * 1.15)
    save(fig, "Qwen fallback and latency before and after", "qwen-optimization")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    build()
