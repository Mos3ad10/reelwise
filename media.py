import json
import logging
import os
import re
import sqlite3
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote_plus

import httpx

Path("logs").mkdir(exist_ok=True)
logging.basicConfig(
    filename="logs/recommender.log",
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    encoding="utf8",
)
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("movies")
for line in (
    Path(__file__).with_name(".env").read_text(encoding="utf-8-sig").splitlines()
    if Path(__file__).with_name(".env").exists()
    else []
):
    k, _, v = line.partition("=")
    if k in {
        "TMDB_API_KEY",
        "TMDB_ACCESS_TOKEN",
        "OLLAMA_BASE_URL",
        "QWEN_MODEL",
        "REELWISE_COMPACT",
    }:
        os.environ.setdefault(k, v.strip().strip("'\u0022"))
token = os.getenv("TMDB_ACCESS_TOKEN")
key = os.getenv("TMDB_API_KEY")
client = httpx.Client(
    base_url="https://api.themoviedb.org/3/",
    headers={"Authorization": f"Bearer {token}"} if token else {},
    params={} if token else {"api_key": key},
    timeout=8,
)
Path("data").mkdir(exist_ok=True)
DB = "data/media.sqlite"
with sqlite3.connect(DB) as conn:
    conn.execute(
        "CREATE TABLE IF NOT EXISTS cache (id TEXT PRIMARY KEY, payload TEXT, ts REAL)"
    )
conn.close()


def norm(s):
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", s).casefold())


def choose(rows, title, year):
    return max(
        (
            r
            for r in rows
            if norm(title)
            in (norm(r.get("title", "")), norm(r.get("original_title", "")))
            and (r.get("release_date") or "")[:4].isdigit()
            and abs(int(r["release_date"][:4]) - year) <= 1
        ),
        key=lambda r: r.get("popularity", 0),
        default=None,
    )


def get(path, **params):
    for attempt in range(2):
        r = client.get(path, params=params)
        if r.status_code == 200:
            data = r.json()
            log.info(
                "TMDb %s HTTP %d query=%r matches=%s total=%s",
                path,
                r.status_code,
                params.get("query"),
                len(data.get("results", [])),
                data.get("total_results"),
            )
            return data
        log.error("TMDb %s HTTP %s", path, r.status_code)
        if r.status_code != 429 or attempt:
            raise ValueError(f"HTTP {r.status_code}")
        time.sleep(min(5, float(r.headers.get("retry-after", 1))))


def lookup(movie):
    """CSV ID and artwork are authoritative; only provider availability needs HTTP."""
    mid = int(movie["tmdb_id"])
    result = {
        "tmdb": f"https://www.themoviedb.org/movie/{mid}",
        "overview": movie["overview"],
        "matched_year": int(movie["release_year"]),
    }
    poster = movie.get("poster_path", "")
    if re.fullmatch(r"/[A-Za-z0-9_.-]+", poster):
        result["poster"] = "https://image.tmdb.org/t/p/w500" + poster
    if not (key or token):
        return dict(
            result,
            provider_notice="TMDb credentials unavailable; poster comes from CSV",
        )
    try:
        ident = f"providers:{mid}"
        with sqlite3.connect(DB, timeout=15) as db:
            cached = db.execute(
                "SELECT payload FROM cache WHERE id=? AND ts>?",
                (ident, time.time() - 86400 * 14),
            ).fetchone()
            regions = json.loads(cached[0]) if cached else None
            if regions is None:
                regions = get(f"movie/{mid}/watch/providers")["results"]
                db.execute(
                    "INSERT OR REPLACE INTO cache VALUES(?,?,?)",
                    (ident, json.dumps(regions), time.time()),
                )
                db.commit()
        for region in ["EG", "US", *regions]:
            providers = regions.get(region, {})
            link = providers.get("link", "")
            if re.fullmatch(
                re.escape(result["tmdb"]) + r"(?:-[^/?#]+)?/watch(?:\?[^#]*)?", link
            ):
                result.update(provider=link, region=region, providers=providers)
                break
        return result
    except (httpx.HTTPError, ValueError, KeyError, sqlite3.Error) as exc:
        log.error("TMDb providers id=%d %s", mid, type(exc).__name__)
        return dict(result, error="providers")


def search_url(m):
    q = quote_plus(m["title"])
    sites = {
        "Netflix": "https://www.netflix.com/search?q=",
        "Prime Video": "https://www.primevideo.com/search?phrase=",
        "Apple TV+": "https://tv.apple.com/search?term=",
        "Hulu": "https://www.hulu.com/search?q=",
    }
    p = m["streaming_platform"]
    return (
        sites[p] + q
        if p in sites
        else "https://www.google.com/search?q="
        + quote_plus(f"{m['title']} {m['release_year']} {p} movie")
    )


if __name__ == "__main__":
    from build import catalog

    data = catalog()
    sample = data.sample(min(100, len(data)), random_state=42).to_dict("records")
    with ThreadPoolExecutor(6) as pool:
        results = list(pool.map(lookup, sample))
    stats = {
        k: sum(bool(r.get(k)) for r in results)
        for k in ("tmdb", "poster", "overview", "provider", "error")
    }
    stats.update(
        rows=len(data),
        columns=len(data.columns),
        titles=data.title.nunique(),
        sample=len(sample),
        identity="CSV TMDb ID; no title search",
        records=[
            dict(id=m["movie_id"], title=m["title"], **r)
            for m, r in zip(sample, results)
        ],
    )
    Path("reports/audit.json").write_text(json.dumps(stats, indent=2), encoding="utf8")
    print({k: v for k, v in stats.items() if k != "records"})
