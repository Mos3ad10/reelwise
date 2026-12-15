"""Dataset and BM25 regressions independent of any network service."""

import numpy as np
import pandas as pd
import media
from build import bm25_matrix, catalog, profiles
from engine import checks
from intent import Intent


def test_bm25_formula():
    from scipy.sparse import csr_matrix

    counts = csr_matrix([[2, 1], [0, 1]], dtype=np.float32)
    weighted = bm25_matrix(counts).toarray()
    idf = np.log1p((2 - 1 + 0.5) / (1 + 0.5))
    expected = 2 * 2.5 / (2 + 1.5 * (0.25 + 0.75 * 3 / 2)) * idf
    assert np.isclose(weighted[0, 0], expected) and weighted[1, 0] == 0


def test_full_cast_and_multiple_directors():
    d = pd.DataFrame(
        dict(
            title=["Movie"],
            cast=["Lead|Second|Tom Holland"],
            director=["First|Greta Gerwig"],
            genre=["Drama"],
            country=["USA|UK"],
            language=["English"],
            streaming_platform=[""],
            rating=[7.0],
            runtime_min=[100],
            release_year=[2020],
        )
    )
    masks = checks(
        d, Intent(cast=["Tom Holland"], directors=["Greta Gerwig"], country="UK")
    )
    assert all(mask.all() for mask in masks.values())


def test_real_profiles_contain_metadata():
    movie = catalog().iloc[[0]]
    text = profiles(movie).iloc[0]
    assert movie.iloc[0].overview in text
    assert movie.iloc[0].director in text
    assert movie.iloc[0].genre in text
    assert movie.iloc[0].cast.split("|")[0] in text


def test_direct_id_lookup_never_searches(monkeypatch, tmp_path):
    db = tmp_path / "cache.sqlite"
    import sqlite3

    with sqlite3.connect(db) as conn:
        conn.execute("CREATE TABLE cache(id TEXT PRIMARY KEY,payload TEXT,ts REAL)")
    monkeypatch.setattr(media, "DB", db)
    monkeypatch.setattr(media, "key", "test")
    calls = []

    def get(path, **params):
        calls.append(path)
        assert path == "movie/634649/watch/providers"
        return {"results": {}}

    monkeypatch.setattr(media, "get", get)
    movie = dict(
        tmdb_id=634649,
        title="Wrong title intentionally",
        release_year=2021,
        overview="Real overview",
        poster_path="/real.jpg",
    )
    for _ in range(2):
        result = media.lookup(movie)
        assert result["tmdb"].endswith("/634649") and result["poster"].endswith(
            "/real.jpg"
        )
    assert len(calls) == 1


def test_entity_role_and_substring_collisions():
    from intent import literal

    options = dict(actor=["Drama", "Holland", "Tom Holland"], director=["Tom Holland"])
    parsed = literal("Show me Drama films starring Tom Holland", options)
    assert parsed["actor"] == "Tom Holland" and "director" not in parsed


def test_spiderman_exclusion_catches_indirect_short_title():
    from evaluate import oracle

    data = catalog()
    short = data[data.title.eq("Peter's To-Do List")]
    assert len(short) > 0
    assert not checks(short, Intent(exclude_titles=["Spider-Man"]))[
        "No Spider-Man"
    ].any()
    assert not oracle(short, dict(exclude_titles=["Spider-Man"]), [])[1].any()
