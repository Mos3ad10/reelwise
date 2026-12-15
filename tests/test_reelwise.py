import json
from pathlib import Path

import httpx
import numpy as np
import pytest
from fastapi.testclient import TestClient

import intent
import media
from app import app
from build import catalog
from engine import fuse
from evaluate import tasks, score


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as browser:
        yield browser


@pytest.fixture
def offline(monkeypatch):
    monkeypatch.setattr("engine.lookup", lambda movie: {})


def test_catalog_and_featured():
    d = catalog()
    assert len(d) == 100000 and d.movie_id.is_unique and d.title.nunique() > 90000
    assert d.cast.str.contains("Tom Holland", regex=False).any()
    assert d.votes.min() >= 10 and d.poster_path.str.startswith("/").all()
    featured = json.loads(Path("data/featured.json").read_text())
    for row in featured:
        m = d[d.movie_id == row["movie_id"]].iloc[0]
        assert m.title == row["title"] and m.release_year == row["matched_year"]
        assert row["poster"].startswith("https://image.tmdb.org/t/p/")


def test_strict_matching():
    movies = [
        dict(title="The Signal", release_date="2002-01-01", popularity=20),
        dict(title="Signal", release_date="2001-01-01", popularity=10),
        dict(title="Signal!", release_date="2002-01-01", popularity=5),
    ]
    assert media.choose(movies, "SIGNAL", 2002) is movies[1]
    assert media.choose(movies, "Signal", 2004) is None
    assert media.choose(movies, "Signal", 2003) is movies[2]
    assert media.choose(movies, "Sig", 2001) is None


def test_cache_and_provider(monkeypatch, tmp_path):
    db = tmp_path / "sqlite"
    with media.sqlite3.connect(db) as c:
        c.execute("CREATE TABLE cache(id TEXT PRIMARY KEY,payload TEXT,ts REAL)")
    c.close()
    monkeypatch.setattr(media, "DB", db)
    monkeypatch.setattr(media, "key", "test")
    calls = []

    def get(path, **params):
        calls.append(path)
        if path.startswith("search"):
            return dict(
                total_pages=1,
                results=[
                    dict(
                        id=42,
                        title="Signal",
                        release_date="2001-03-26",
                        poster_path="/still.jpg",
                    )
                ],
            )
        return {
            "results": {
                "EG": {
                    "link": "https://www.themoviedb.org/movie/42-signal/watch?locale=EG"
                }
            }
        }

    monkeypatch.setattr(media, "get", get)
    for _ in range(2):
        r = media.lookup(
            dict(
                tmdb_id=42,
                title="Signal",
                release_year=2002,
                poster_path="/still.jpg",
                overview="A real film",
            )
        )
        assert r["provider"].endswith("locale=EG") and r["poster"].endswith(
            "/still.jpg"
        )
    assert calls == ["movie/42/watch/providers"]


@pytest.mark.parametrize("status", [404, 429])
def test_tmdb_failure(monkeypatch, status):
    monkeypatch.setattr(
        media,
        "client",
        httpx.Client(
            base_url="https://example.invalid",
            transport=httpx.MockTransport(
                lambda _: httpx.Response(status, headers={"retry-after": "0"})
            ),
        ),
    )
    with pytest.raises(ValueError, match=str(status)):
        media.get("search/movie")


@pytest.mark.parametrize(
    "text,fields",
    [
        (
            "90s Korean thrillers on Netflix under 2 hours",
            dict(
                year_min=1990,
                year_max=1999,
                runtime_max=119,
                language="Korean",
                streaming_platform="Netflix",
                genres=["Thriller"],
            ),
        ),
        (
            "British drama rated 7.5+ after 2010 without horror",
            dict(
                country="UK",
                genres=["Drama"],
                year_min=2011,
                rating_min=7.5,
                exclude=["Horror"],
            ),
        ),
        (
            "Time travel sci-fi with Tom Hanks before 1990",
            dict(genres=["Sci-Fi"], actor="Tom Hanks", year_max=1989),
        ),
        (
            "comedy on Disney+ 2000 to 2005",
            dict(
                genres=["Comedy"],
                streaming_platform="Disney+",
                year_min=2000,
                year_max=2005,
            ),
        ),
    ],
)
def test_filters(text, fields):
    opts = dict(
        country=["UK"],
        actor=["Tom Hanks"],
        language=["Korean"],
        streaming_platform=["Netflix", "Disney+"],
    )
    assert intent.literal(text, opts) == fields


def test_rrf_ties():
    ids = np.arange(3)
    s = np.array([0.0, 1.0, 0.5])
    ranks = fuse([np.zeros(3), s, s], ids)
    assert list(np.argsort(-ranks)) == [1, 2, 0]


def test_api(client, offline):
    assert client.get("/api/health").json()["rows"] == 100000
    assert client.post("/api/recommend", json={"prompt": "  "}).status_code == 422
    assert client.post("/api/recommend", json={"prompt": "A" * 501}).status_code == 422
    payload = {"prompt": "Korean thrillers under 120 minutes", "qwen": False}
    response = client.post("/api/recommend", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["strict"] > 0
    assert len(set(data["titles"])) == 10
    for m in data["movies"]:
        assert m["language"] == "Korean"
        assert "Thriller" in m["genre"] and m["runtime_min"] < 120
        assert "poster" not in m and m["link"].startswith("https://www.google.com/")
    assert client.get("/api/logs").json()[0]["id"] == data["id"]
    assert client.get("/api/metrics").json()["audit"]["sample"] == 100


def test_relaxation(client, offline):
    r = client.post(
        "/api/recommend",
        json={"prompt": "Comedy under 1 minute without Horror", "qwen": False},
    ).json()
    assert r["strict"] == 0 and len(r["movies"]) == 10
    assert all(m["misses"] and "Horror" not in m["genre"] for m in r["movies"])


@pytest.mark.parametrize("mode", ["timeout", "invalid"])
def test_qwen_fallback(client, offline, monkeypatch, mode):
    def fake(*args, **kwargs):
        if mode == "timeout":
            raise httpx.ReadTimeout("Test timeout")
        return httpx.Response(
            200,
            json={"message": {"content": "{"}},
            request=httpx.Request("POST", "http://localhost/"),
        )

    monkeypatch.setattr(intent.local, "post", fake)
    r = client.post("/api/recommend", json={"prompt": "French drama"}).json()
    assert r["degraded"] and any("error" in call for call in r["qwen"])
    assert all(m["language"] == "French" for m in r["movies"])


def test_invalid_scores():
    from pydantic import ValidationError

    for value in [-1, 11, float("nan")]:
        with pytest.raises(ValidationError):
            intent.CandidateScore(movie_id=1, score=value)


def test_metrics():
    assert len(set(q for _, q, _, _ in tasks())) == 50
    ids = np.arange(10)
    perfect = score(ids, np.ones(10, bool), np.ones(10), np.identity(10))
    assert all(abs(v - 1) < 1e-9 for v in perfect.values())


def test_no_invented_cutoff(monkeypatch):
    monkeypatch.setattr(
        intent,
        "generate",
        lambda *args: intent.Intent(
            genres=["Thriller"], year_min=2000, runtime_min=120
        ),
    )
    parsed = intent.parse(
        "Korean thrillers on Netflix under 120 minutes",
        dict(language=["Korean"], streaming_platform=["Netflix"]),
        [],
        True,
    )
    assert (
        parsed.year_min is None
        and parsed.runtime_min is None
        and parsed.runtime_max == 119
    )
    assert parsed.language == "Korean" and parsed.genres == ["Thriller"]


def test_score_ids_and_fusion(monkeypatch):
    movies = catalog().head(3).to_dict("records")
    for i, m in enumerate(movies):
        m.update(hybrid_rank=i + 1, hybrid_score=3 - i)
    monkeypatch.setattr(
        intent,
        "generate",
        lambda *args: intent.Ranking(
            scores={str(movies[2]["movie_id"]): 10, str(movies[0]["movie_id"]): 0}
        ),
    )

    trace = [{}]
    scores = intent.rerank("test", movies, 3, trace)
    assert scores == {} and trace[0]["cause"] == "missing_ids"
    complete = {movies[0]["movie_id"]: 0, movies[2]["movie_id"]: 1}
    ordered = intent.blended_order(movies, complete)
    assert ordered[1]["movie_id"] == movies[1]["movie_id"]
    assert [m["movie_id"] for m in intent.blended_order(movies, {})] == [
        m["movie_id"] for m in movies
    ]
    assert ordered[0]["final_score"] == pytest.approx(0.8)
    assert intent.blended_order(movies, complete, True)[0][
        "final_score"
    ] == pytest.approx(0.8)


def test_openai_compatible(monkeypatch):
    def answer(request):
        if request.url.path == "/v1/models":
            return httpx.Response(200, json={"data": [{"id": intent.MODEL}]})
        assert request.url.path == "/v1/chat/completions"
        assert json.loads(request.content)["response_format"]["type"] == "json_schema"
        return httpx.Response(
            200, json={"choices": [{"message": {"content": '{"themes":"heist"}'}}]}
        )

    monkeypatch.setattr(intent, "BASE", "http://localhost:1234/v1")
    monkeypatch.setattr(intent, "COMPAT", True)
    with httpx.Client(transport=httpx.MockTransport(answer)) as client:
        monkeypatch.setattr(intent, "local", client)
        assert intent.available()
        assert intent.parse("Bank robbery", {}, [], True).themes == "heist"


def test_unmatched_no_credentials(monkeypatch):
    monkeypatch.setattr(media, "token", None)
    monkeypatch.setattr(media, "key", None)
    result = media.lookup(
        dict(
            tmdb_id=42,
            title="Film",
            release_year=2001,
            overview="Overview",
            poster_path="/poster.jpg",
        )
    )
    assert result["poster"].endswith("/poster.jpg") and result["tmdb"].endswith("/42")
    assert result["provider_notice"]


def test_published_measurements():
    path = Path("reports/metrics.json")
    if not path.exists():
        pytest.skip("Run evaluate.py first")
    from evaluate import summarize
    from PIL import Image

    metrics = json.loads(path.read_text())
    assert metrics["dataset"] == "alanvourch/tmdb-movies-daily-updates"
    runs = [
        json.loads(line)
        for line in Path("reports/runs.jsonl").read_text(encoding="utf8").splitlines()
    ]
    assert len(runs) == 450
    for split, count in [("dev", 250), ("test", 200)]:
        rows = [r for r in runs if r["split"] == split]
        assert len(rows) == count
        assert summarize(rows, 100000) == metrics["splits"][split]
    catalog_ids = set(catalog().movie_id)
    for row in runs:
        assert set(row["ids"]) <= catalog_ids and row["relevant"] > 0
        assert row["qwen_calls"] == sum("skipped" not in call for call in row["qwen"])
    for image in Path("reports/figures").glob("*.png"):
        with Image.open(image) as chart:
            chart.verify()


def test_json_thinking_and_truncation(monkeypatch):
    def answer(request):
        body = json.loads(request.content)
        assert body["think"] is False and body["stream"] is False
        assert "/no_think" in body["messages"][0]["content"]
        return httpx.Response(
            200, json={"done_reason": "length", "message": {"content": '{"themes":""}'}}
        )

    monkeypatch.setattr(intent, "COMPAT", False)
    with httpx.Client(transport=httpx.MockTransport(answer)) as client:
        monkeypatch.setattr(intent, "local", client)
        trace = []
        assert intent.generate("query", intent.Intent, trace, 240) is None
        assert "token limit" in trace[0]["error"]


def test_retrieval_recall_denominators():
    grades = np.ones(100)
    valid = np.ones(100, dtype=bool)
    got = score(np.arange(10), valid, grades, np.eye(10), np.arange(100), np.arange(25))
    assert got["Recall@10"] == 0.1
    assert got["Recall@50"] == 0.5 and got["Recall@100"] == 1
    assert got["Oracle Recall@10 (cap25)"] == 0.4
