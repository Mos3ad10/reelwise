"""Build discovery cards from real TMDb IDs and CSV artwork."""

import json
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from build import catalog
from media import lookup


def build_featured():
    data = (
        catalog()
        .sort_values(["popularity_score", "votes"], ascending=False)
        .drop_duplicates("title")
        .head(18)
        .to_dict("records")
    )
    with ThreadPoolExecutor(6) as pool:
        details = list(pool.map(lookup, data))
    cards = [
        dict(m, **r, description=m["overview"], link=r.get("provider") or r["tmdb"])
        for m, r in zip(data, details)
    ]
    Path("data/featured.json").write_text(json.dumps(cards), encoding="utf8")
    print([m["title"] for m in cards])


if __name__ == "__main__":
    build_featured()
