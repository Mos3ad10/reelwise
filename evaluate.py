"""Evaluate all methods on fixed Dev and Held-out metadata relevance labels."""

import hashlib
import json
from pathlib import Path
import sys
import numpy as np
from benchmarks import dev_tasks, write_manifest
from charts import benchmark
from engine import Engine
from intent import MODEL, available

METHODS = ["Popularity", "BM25", "Dense", "Hybrid", "Qwen"]
OUT = Path("reports")


def tasks():
    yield from dev_tasks()


def oracle(df, rules, subgenres):
    import re

    valid = np.ones(len(df), bool)

    def members(field, value):
        return (
            ("|" + df[field].str.casefold() + "|")
            .str.contains("|" + value.casefold() + "|", regex=False)
            .values
        )

    # This oracle does not call the parser or engine checks.
    fields = [
        "title",
        "original_title",
        "genre",
        "keywords",
        "overview",
        "cast",
        "director",
    ]
    if any(k in rules for k in ("exclude", "exclude_titles", "keyword")):
        if "_oracle_text" not in df.__dict__:
            text = df[fields[0]]
            for field in fields[1:]:
                text = text + " " + df[field]
            df.__dict__["_oracle_text"] = text.str.casefold()
            df.__dict__["_oracle_normalized"] = text.str.casefold().str.replace(
                r"[\W_]+", "", regex=True
            )
        text = df.__dict__["_oracle_text"]
        normalized = df.__dict__["_oracle_normalized"]
    for key, value in rules.items():
        if key == "genre":
            valid &= members("genre", value)
        elif key == "actor":
            valid &= members("cast", value)
        elif key in ("director", "country", "language"):
            valid &= members(key, value)
        elif key == "title":
            valid &= df.title.str.casefold().eq(value.casefold()).values
        elif key == "min_rating":
            valid &= df.rating.values >= value
        elif key == "max_minutes":
            valid &= df.runtime_min.values <= value
        elif key == "after":
            valid &= df.release_year.values > value
        elif key == "before":
            valid &= df.release_year.values < value
        elif key == "decade":
            valid &= df.decade.values == value
        elif key == "keyword":
            valid &= text.str.contains(value.casefold(), regex=False).values
        elif key in ("exclude", "exclude_titles"):
            for term in value:
                name = re.sub(r"[\W_]+", "", term.casefold())
                # Independent franchise labels also include indirect Peter Parker shorts.
                names = (
                    [name, "peterparker", "spiderverse"]
                    if name == "spiderman"
                    else [name]
                )
                for name in names:
                    valid &= ~normalized.str.contains(name, regex=False).values
        else:
            raise ValueError(f"Unknown oracle rule: {key}")
    grades = valid.astype(int) * (1 + (df.rating.values >= 7.5).astype(int))
    return valid, grades


def score(ids, valid, grades, vectors, retrieval=None, capped=None):
    ids = np.asarray(ids, dtype=int)
    rel = grades[ids]
    hit = rel > 0
    discounts = 1 / np.log2(np.arange(2, 12))
    ideal = (np.sort(grades)[-10:][::-1] * discounts).sum()
    assert ideal > 0
    distances = 1 - vectors @ vectors.T
    return {
        "P@5": float(hit[:5].sum() / 5),
        "P@10": float(hit.sum() / 10),
        "Recall@10": float(hit.sum() / np.count_nonzero(grades)),
        "Oracle Recall@10 (cap25)": float(np.isin(ids, capped).sum() / len(capped))
        if capped is not None
        else float(hit.sum() / min(25, np.count_nonzero(grades))),
        "Recall@50": float(
            np.count_nonzero(grades[retrieval[:50]]) / np.count_nonzero(grades)
        )
        if retrieval is not None
        else float(hit.sum() / np.count_nonzero(grades)),
        "Recall@100": float(
            np.count_nonzero(grades[retrieval[:100]]) / np.count_nonzero(grades)
        )
        if retrieval is not None
        else float(hit.sum() / np.count_nonzero(grades)),
        "NDCG@10": float(rel @ discounts[: len(ids)] / ideal),
        "MRR": float(1 / (np.argmax(hit) + 1)) if hit.any() else 0.0,
        "ILD": float(distances[np.triu_indices(len(ids), 1)].mean())
        if len(ids) > 1
        else 0.0,
        "Constraint rate": float(valid[ids].mean()) if len(ids) else 0.0,
    }


def summarize(records, size):
    rows = {}
    for method in METHODS:
        batch = [r for r in records if r["method"] == method]
        if not batch:
            continue
        rows[method] = {
            k: float(np.mean([r["metrics"][k] for r in batch]))
            for k in batch[0]["metrics"]
        }
        rows[method].update(
            {
                "Coverage %": 100 * len({x for r in batch for x in r["ids"]}) / size,
                "Mean ms": float(np.mean([r["ms"] for r in batch])),
                "P95 ms": float(np.percentile([r["ms"] for r in batch], 95)),
                "Fallback rate": float(
                    np.mean([r.get("degraded", False) for r in batch])
                ),
            }
        )
        for key in batch[0]["latency"]:
            rows[method][key] = float(np.mean([r["latency"][key] for r in batch]))
    return rows


def run():
    engine = Engine()
    df = engine.df
    mapping = {int(mid): i for i, mid in enumerate(df.movie_id)}
    manifest = write_manifest()
    truths = {
        (split, q["prompt"]): oracle(df, q["rules"], [])
        for split, queries in manifest.items()
        for q in queries
    }
    for key, (_, grades) in truths.items():
        if not grades.any():
            raise ValueError(f"No relevant catalog films: {key}")
    if not available():
        raise RuntimeError("Local Qwen unavailable")
    path = OUT / "runs.jsonl"
    resume = "--resume" in sys.argv
    records = (
        [json.loads(line) for line in path.read_text(encoding="utf8").splitlines()]
        if resume and path.exists()
        else []
    )
    done = {(r["split"], r["method"], r["prompt"]) for r in records}
    # Warm encoder and local model; media network is measured separately by verify_queries.py.
    engine.signals("A science fiction movie", "Hybrid")
    with path.open("a" if resume else "w", encoding="utf8") as out:
        for split, queries in manifest.items():
            for method in METHODS:
                for j, q in enumerate(queries):
                    if (split, method, q["prompt"]) in done:
                        continue
                    valid, grades = truths[split, q["prompt"]]
                    result = engine.recommend(
                        q["prompt"], method, record=False, enrich=False
                    )
                    ids = np.array(
                        [mapping[m["movie_id"]] for m in result["movies"]],
                        dtype=np.int64,
                    )
                    retrieval = np.array(
                        [mapping[mid] for mid in result["retrieval_ids"]],
                        dtype=np.int64,
                    )
                    rel = np.flatnonzero(grades)
                    order = np.lexsort(
                        (
                            df.movie_id.values[rel],
                            -df.votes.values[rel],
                            -df.rating.values[rel],
                            -grades[rel],
                        )
                    )
                    capped = rel[order[:25]]
                    metrics = score(
                        ids,
                        valid,
                        grades,
                        engine.index.reconstruct_batch(ids),
                        retrieval,
                        capped,
                    )
                    metrics.update(
                        {
                            "Relevant set size": len(rel),
                            "Maximum Recall@10": min(10, len(rel)) / len(rel),
                        }
                    )
                    row = dict(
                        split=split,
                        method=method,
                        **q,
                        ids=[int(df.iloc[i].movie_id) for i in ids],
                        retrieval_ids=result["retrieval_ids"],
                        capped_oracle_ids=[int(df.iloc[i].movie_id) for i in capped],
                        relevant=len(rel),
                        metrics=metrics,
                        ms=result["ms"],
                        latency=result["latency"],
                        qwen=result["qwen"],
                        fallback_causes=result["fallback_causes"],
                        qwen_calls=result["qwen_calls"],
                        degraded=result["degraded"],
                        notice=result["notice"],
                        poster_hits=result["poster_hits"],
                        media_errors=result["media_errors"],
                    )
                    records.append(row)
                    print(json.dumps(row), file=out, flush=True)
                    print(
                        split,
                        method,
                        j + 1,
                        round(result["ms"]),
                        "ms",
                        "fallback" if result["degraded"] else "",
                        flush=True,
                    )
    assert len(records) == 450
    splits = {
        split: summarize([r for r in records if r["split"] == split], len(df))
        for split in manifest
    }
    metrics = dict(
        dataset="alanvourch/tmdb-movies-daily-updates",
        rows=len(df),
        prompts=50,
        heldout_prompts=40,
        model=MODEL,
        results=splits["dev"],
        splits=splits,
        protocol="Fixed metadata labels, graded 1/2 by TMDb rating >=7.5; not human preference judgments. Network enrichment disabled for ranking measurements; degraded runs retained.",
        source_sha256=hashlib.sha256(Path("benchmarks.py").read_bytes()).hexdigest(),
        by_category={
            split: {
                c: summarize(
                    [r for r in records if r["split"] == split and r["category"] == c],
                    len(df),
                )
                for c in sorted({q["category"] for q in queries})
            }
            for split, queries in manifest.items()
        },
    )
    revision = OUT / "exclusion-regression.json"
    if revision.exists():
        metrics["functional_regression"] = json.loads(revision.read_text())
    (OUT / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf8")
    benchmark(splits["dev"])
    print(json.dumps(splits, indent=2), flush=True)


if __name__ == "__main__":
    run()
