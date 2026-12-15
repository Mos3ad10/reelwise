"""Publish a selected live mode without overwriting historical comparison measurements."""

import argparse, json, re
from pathlib import Path
from evaluate import summarize
from charts import benchmark

root = Path("reports/polish")
parser = argparse.ArgumentParser()
parser.add_argument("--mode", type=str.lower, choices=["compact", "frozen"])
args = parser.parse_args()
env = Path(".env")
text = env.read_text(encoding="utf-8-sig")
configured = re.search(r"(?m)^REELWISE_COMPACT=(.*)$", text)
enabled = (
    args.mode == "compact"
    if args.mode
    else (configured[1].strip() == "1" if configured else True)
)
text = re.sub(r"(?m)^REELWISE_COMPACT=.*\n?", "", text)
env.write_text(
    text.rstrip() + "\nREELWISE_COMPACT=" + ("1" if enabled else "0") + "\n",
    encoding="utf8",
)
mode = "compact" if enabled else "frozen"
decision = f"{mode.capitalize()} is the selected live mode. Historical Frozen/Compact results and strict gate remain unchanged."
root.joinpath("active-decision.json").write_text(
    json.dumps(dict(compact_enabled=enabled, reason=decision), indent=2)
)
old = [json.loads(l) for l in Path("reports/runs.jsonl").read_text().splitlines()]
new = [
    json.loads(l)
    for l in root.joinpath(("after" if enabled else "before") + "-runs.jsonl")
    .read_text()
    .splitlines()
]
updates = {(r["method"], r["prompt"]): r for r in new if r["split"] == "dev"}
merged = []
for row in old:
    update = updates.get((row["method"], row["prompt"]))
    if update:
        row = {
            **row,
            **update,
            "qwen_calls": update.get(
                "qwen_calls", sum("skipped" not in c for c in update["qwen"])
            ),
            "attempts": 1,
        }
    row["metrics"].setdefault("Relevant set size", row["relevant"])
    row["metrics"].setdefault(
        "Maximum Recall@10", min(10, row["relevant"]) / row["relevant"]
    )
    merged.append(row)
Path("reports/runs.jsonl").write_text("".join(json.dumps(r) + "\n" for r in merged))
data = json.loads(Path("reports/metrics.json").read_text())
data["mode"] = mode
data["results"] = summarize(merged, 100000)
data["by_category"] = {
    c: summarize([r for r in merged if r["category"] == c], 100000)
    for c in sorted({r["category"] for r in merged})
}
data["polish_report"] = "reports/polish/report.md"
Path("reports/metrics.json").write_text(json.dumps(data, indent=2))
benchmark(data["results"])
print(decision)
