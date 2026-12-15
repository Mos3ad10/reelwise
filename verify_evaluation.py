"""Check all published real-data rows against fixed labels and stored vectors."""

import json
from pathlib import Path
import faiss
import numpy as np
from build import catalog
from evaluate import oracle, score, summarize


def verify():
    data = catalog()
    index = faiss.read_index("data/movies.faiss")
    mapping = {int(mid): i for i, mid in enumerate(data.movie_id)}
    manifest = json.loads(Path("reports/benchmark-prompts.json").read_text())
    rows = [
        json.loads(line)
        for line in Path("reports/runs.jsonl").read_text(encoding="utf8").splitlines()
    ]
    assert len(rows) == 450
    assert len({(r["split"], r["method"], r["prompt"]) for r in rows}) == 450
    truth = {
        (split, q["prompt"]): oracle(data, q["rules"], [])
        for split, queries in manifest.items()
        for q in queries
    }
    for row in rows:
        ids = np.array([mapping[mid] for mid in row["ids"]], dtype=np.int64)
        retrieval = np.array(
            [mapping[mid] for mid in row["retrieval_ids"]], dtype=np.int64
        )
        capped = np.array(
            [mapping[mid] for mid in row["capped_oracle_ids"]], dtype=np.int64
        )
        valid, grades = truth[row["split"], row["prompt"]]
        got = score(ids, valid, grades, index.reconstruct_batch(ids), retrieval, capped)
        assert all(
            np.isclose(value, row["metrics"][key]) for key, value in got.items()
        ), row["prompt"]
        assert row["relevant"] == np.count_nonzero(grades)
        assert len(set(row["ids"])) == len(ids)
        assert row["qwen_calls"] == sum("skipped" not in call for call in row["qwen"])
    metrics = json.loads(Path("reports/metrics.json").read_text())
    for split in manifest:
        assert (
            summarize([r for r in rows if r["split"] == split], len(data))
            == metrics["splits"][split]
        )
    result = {
        "responses": len(rows),
        "splits": {"dev": 250, "test": 200},
        "source_rows": len(data),
        "metric_recomputation": "passed",
        "model_fallbacks_retained": sum(r["degraded"] for r in rows),
    }
    Path("reports/evaluation-verification.json").write_text(
        json.dumps(result, indent=2), encoding="utf8"
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    verify()
