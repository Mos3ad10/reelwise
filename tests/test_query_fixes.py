import pandas as pd
import intent
from engine import checks


def test_missing_cast_survives_model_failure(monkeypatch):
    monkeypatch.setattr(intent, "generate", lambda *a: None)
    parsed = intent.parse(
        "Show me films starring Tom Holland, excluding Spider-Man films", {}, [], True
    )
    assert parsed.cast == ["Tom Holland"]
    assert parsed.exclude_keywords == ["Spider-Man"]


def test_model_entities_preserved_with_literal_genre(monkeypatch):
    monkeypatch.setattr(
        intent,
        "generate",
        lambda *a: intent.Intent(cast=["Tom Holland"], exclude_titles=["Spider-Man"]),
    )
    parsed = intent.parse(
        "Drama starring Tom Holland, excluding Spider-Man films", {}, [], True
    )
    assert parsed.cast == ["Tom Holland"] and parsed.exclude_titles == ["Spider-Man"]


def test_negative_constraints_cover_all_profile_fields():
    df = pd.DataFrame(
        dict(
            title=["Spider Man", "Safe", "Safe", "Safe"],
            genre=["Drama"] * 4,
            subgenre=["ok", "spider-man", "ok", "ok"],
            lead_actor=["A", "A", "Spider-Man", "A"],
            lead_actress=["B"] * 4,
            director=["D"] * 4,
            profile_text=["ok", "ok", "ok", "Spider Man"],
        )
    )
    masks = checks(df, intent.Intent(exclude_titles=["Spider-Man"]))
    assert not masks["No Spider-Man"].any()


def test_flat_scores_reject_without_retry(monkeypatch):
    from build import catalog

    movies = catalog().head(2).to_dict("records")

    def flat(*args):
        args[2].append({})
        return intent.Ranking(scores={"a": 50, "b": 50})

    monkeypatch.setattr(intent, "generate", flat)
    trace = []
    assert intent.rerank("test", movies, 2, trace) == {}
    assert len(trace) == 1 and trace[0]["cause"] == "flat_scores"


def test_missing_entity_score_limit(monkeypatch):
    from build import catalog

    movies = catalog().head(2).to_dict("records")

    def fake(*args):
        args[2].append({})
        return intent.Ranking(scores={"a": 10, "b": 30})

    monkeypatch.setattr(intent, "generate", fake)
    trace = []
    assert (
        intent.rerank(
            "starring Nobody", movies, 2, trace, intent.Intent(cast=["Nobody"])
        )
        == {}
    )
    assert trace[-1]["cause"] == "invalid_json"


def test_missing_slot_is_logged(monkeypatch):
    from build import catalog

    movies = catalog().head(2).to_dict("records")

    def fake(*args):
        args[2].append({})
        return intent.Ranking(scores={"a": 80})

    monkeypatch.setattr(intent, "generate", fake)
    trace = []
    assert intent.rerank("test", movies, 2, trace) == {}
    assert trace[-1]["cause"] == "missing_ids"


def test_inferred_negative_filters_are_not_hard_constraints(monkeypatch):
    monkeypatch.setattr(
        intent,
        "generate",
        lambda *args: intent.Intent(
            themes="zombie survival",
            exclude_genres=["Documentary", "Family"],
            keywords=["execution"],
        ),
    )
    parsed = intent.parse("I want an undead survival story", {}, [], True)
    assert not parsed.exclude_genres and not parsed.keywords


def test_single_candidate_needs_no_model(monkeypatch):
    from build import catalog

    monkeypatch.setattr(
        intent,
        "generate",
        lambda *args: (_ for _ in ()).throw(AssertionError("unnecessary model call")),
    )
    trace = []
    assert intent.rerank("test", catalog().head(1).to_dict("records"), 1, trace) == {}
    assert trace[-1]["skipped"]


def test_fusion_preserves_membership_and_normalizes_qwen():
    movies = [dict(movie_id=i, hybrid_score=3 - i) for i in range(3)]
    ordered = intent.blended_order(movies, {0: 20, 1: 30, 2: 40})
    assert {m["movie_id"] for m in ordered} == {0, 1, 2}
    assert ordered[0]["final_score"] == 0.8


def test_generation_failure_causes(monkeypatch):
    import httpx

    for mode, expected in [
        ("timeout", "timeout"),
        ("json", "invalid_json"),
        ("http", "http_error"),
    ]:

        def answer(request):
            if mode == "timeout":
                raise httpx.ReadTimeout("test timeout")
            if mode == "http":
                return httpx.Response(500, json={"error": "out of memory"})
            return httpx.Response(200, json={"message": {"content": "{"}})

        monkeypatch.setattr(intent, "COMPAT", False)
        with httpx.Client(transport=httpx.MockTransport(answer)) as client:
            monkeypatch.setattr(intent, "local", client)
            trace = []
            assert intent.generate("test", intent.Ranking, trace, 128) is None
            assert trace[-1]["cause"] == expected


def test_filter_cache_preparation_preserves_masks():
    from engine import prepare_filters, checks

    frame = pd.DataFrame(
        dict(
            title=["Spider-Man", "Safe"],
            overview=["story", "story"],
            genre=["Action", "Drama"],
            director=["D", "D"],
            lead_actor=["A", "A"],
            lead_actress=["B", "B"],
        )
    )
    text, normalized = prepare_filters(frame)
    assert prepare_filters(frame)[0] is text
    assert normalized.iloc[0].startswith("spiderman")
    assert checks(frame, intent.Intent(exclude_titles=["Spider-Man"]))[
        "No Spider-Man"
    ].tolist() == [False, True]
