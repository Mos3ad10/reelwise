"""Separate-process evaluation. Frozen modules establish the baseline before optimization."""

import sys, json, hashlib, os
from pathlib import Path
import numpy as np

variant = sys.argv[1]
os.environ["REELWISE_COMPACT"] = "1" if variant == "after" else "0"
root = Path(__file__).resolve().parent
sys.path.insert(
    0, str(root / "reports/polish/frozen") if variant == "before" else str(root)
)
from engine import Engine
from evaluate import tasks, oracle, score, summarize
from intent import BASE, MODEL, local

OUT = root / "reports/polish"


def truth(df, rules, sub):
    extra = {k: rules[k] for k in ["exclude", "before"] if k in rules}
    valid, grades = oracle(df, {k: v for k, v in rules.items() if k not in extra}, sub)
    for g in extra.get("exclude", []):
        valid &= ~df.genre.str.split("|").apply(lambda genres: g in genres).values
    if "before" in extra:
        valid &= df.release_year.values < extra["before"]
    return valid, grades * valid


def run():
    engine = Engine()
    df = engine.df
    mapping = {int(mid): i for i, mid in enumerate(df.movie_id)}
    test = json.loads((OUT / "test-prompts.json").read_text())
    dev = [dict(category=c, prompt=p, rules=r, subgenres=s) for c, p, r, s in tasks()]
    assert len(test) == 40 and not (
        {q["prompt"] for q in test} & {q["prompt"] for q in dev}
    )
    manifest = {
        p: hashlib.sha256((root / p).read_bytes()).hexdigest()
        for p in ["engine.py", "intent.py", "build.py"]
    }
    if variant == "before":
        manifest = {
            p: hashlib.sha256((OUT / "frozen" / p).read_bytes()).hexdigest()
            for p in manifest
        }
    # Warmup excluded from timings. No result cache.
    local.post(
        BASE + "/api/chat",
        json={
            "model": MODEL,
            "think": False,
            "stream": False,
            "messages": [{"role": "user", "content": "Reply OK /no_think"}],
            "options": {"num_ctx": 8192, "num_predict": 8},
        },
        timeout=180,
    ).raise_for_status()
    records = []
    path = OUT / (variant + "-runs.jsonl")
    if path.exists():
        records = [json.loads(l) for l in path.read_text().splitlines()]
    done = {(r["split"], r["method"], r["prompt"]) for r in records}
    for split, queries in [("test", test), ("dev", dev)]:
        for method in ["Hybrid", "Qwen"]:
            for q in queries:
                if (split, method, q["prompt"]) in done:
                    continue
                valid, grades = truth(df, q["rules"], q["subgenres"])
                assert grades.any(), q
                result = engine.recommend(q["prompt"], method, record=False)
                mids = [m["movie_id"] for m in result["movies"]]
                ids = np.array([mapping[i] for i in mids])
                retrieved = np.array([mapping[i] for i in result["retrieval_ids"]])
                rel = np.flatnonzero(grades)
                order = np.lexsort(
                    (
                        df.movie_id.values[rel],
                        -df.votes.values[rel],
                        -df.imdb_rating.values[rel],
                        -grades[rel],
                    )
                )
                capped = rel[order[:25]]
                metrics = score(
                    ids,
                    valid,
                    grades,
                    engine.index.reconstruct_batch(ids),
                    retrieved,
                    capped,
                )
                metrics["Relevant set size"] = len(rel)
                metrics["Maximum Recall@10"] = min(10, len(rel)) / len(rel)
                row = dict(
                    split=split,
                    method=method,
                    **q,
                    metrics=metrics,
                    ids=mids,
                    retrieval_ids=result["retrieval_ids"],
                    relevant=len(rel),
                    ms=result["ms"],
                    latency=result["latency"],
                    degraded=result["degraded"],
                    qwen=result["qwen"],
                    qwen_calls=result.get("qwen_calls",len(result["qwen"])),
                )
                records.append(row)
                with path.open("a", encoding="utf8") as f:
                    print(json.dumps(row), file=f, flush=True)
                print(
                    variant,
                    split,
                    method,
                    len(
                        [
                            r
                            for r in records
                            if r["split"] == split and r["method"] == method
                        ]
                    ),
                    round(result["ms"]),
                    flush=True,
                )
    summaries = {}
    for split in ["dev", "test"]:
        batch = [r for r in records if r["split"] == split]
        summaries[split] = summarize(batch, len(df))
        for method, stats in summaries[split].items():
            rows = [r for r in batch if r["method"] == method]
            stats["P50 ms"] = float(np.median([r["ms"] for r in rows]))
            stats["Fallbacks"] = sum(r["degraded"] for r in rows)
    (OUT / (variant + "-metrics.json")).write_text(
        json.dumps(
            dict(
                splits=summaries,
                sources=manifest,
                prompt_sha256=hashlib.sha256(
                    (OUT / "test-prompts.json").read_bytes()
                ).hexdigest(),
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    run()
