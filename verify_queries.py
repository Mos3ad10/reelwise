"""Live end-to-end checks; writes full, unabridged request JSON."""

import json
from pathlib import Path
from engine import Engine

if __name__ == "__main__":
    engine = Engine()
    runs = []
    for prompt in [
        "Show me Drama films starring Tom Hanks",
        "Show me films starring Tom Holland, excluding Spider-Man films",
    ]:
        result = engine.recommend(prompt, method="Qwen")
        runs.append(result)
        print(
            json.dumps(
                {
                    k: v
                    for k, v in result.items()
                    if k not in ("movies", "retrieval_ids")
                },
                ensure_ascii=True,
            ),
            flush=True,
        )
        Path("reports/query-verification.json").write_text(
            json.dumps(runs, indent=2), encoding="utf8"
        )
