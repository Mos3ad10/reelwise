import json
import httpx
import intent


def test_compact_request(monkeypatch):
    monkeypatch.setattr(intent, "COMPACT", True)
    monkeypatch.setattr(intent, "COMPAT", False)

    def answer(request):
        body = json.loads(request.content)
        assert body["think"] is False
        assert body["keep_alive"] == "30m"
        assert body["options"]["num_predict"] == 128
        assert body["format"] == "json"
        prompt = body["messages"][-1]["content"]
        rows = json.loads(prompt.split("\nCandidates: ")[1])
        assert len(rows) == 12
        assert all(len(row["overview"]) <= 120 for row in rows)
        return httpx.Response(
            200,
            json={
                "message": {
                    "content": json.dumps(
                        {"scores": {chr(97 + i): 70 + i for i in range(12)}}
                    )
                }
            },
        )

    from build import catalog

    movies = catalog().head(25).to_dict("records")
    movies[0]["overview"] = "X" * 500
    with httpx.Client(transport=httpx.MockTransport(answer)) as client:
        monkeypatch.setattr(intent, "local", client)
        trace = []
        scores = intent.rerank("adventure", movies, 10, trace)
    assert len(movies[0]["overview"]) == 500
    assert len(scores) == 12 and not any("error" in t for t in trace)


def test_skip_only_deterministic_filters(monkeypatch):
    monkeypatch.setattr(intent, "COMPACT", True)
    monkeypatch.setattr(
        intent,
        "generate",
        lambda *args: (_ for _ in ()).throw(AssertionError("Unexpected LLM call")),
    )
    trace = []
    parsed = intent.parse(
        "French comedy under 100 minutes", {"language": ["French"]}, trace, True
    )
    assert parsed.language == "French" and parsed.runtime_max == 99
    assert trace[0]["skipped"]


def test_natural_duration_still_parsed(monkeypatch):
    monkeypatch.setattr(intent, "COMPACT", True)
    monkeypatch.setattr(intent, "generate", lambda *args: intent.Intent(runtime_max=90))
    parsed = intent.parse(
        "French movie under an hour and a half", {"language": ["French"]}, [], True
    )
    assert parsed.runtime_max == 90
