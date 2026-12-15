from pathlib import Path
p=Path("engine.py");s=p.read_text();a=s.index('            m["why"] =');b=s.index('            awards =',a);s=s[:a]+'''            m["why"] = f"{m['subgenre']} · {m['genre'].replace('|', ', ')} · {m['language']}"
'''+s[b:];p.write_text(s)
p=Path("tests/test_reelwise.py");s=p.read_text();a=s.index('def test_invalid_model_grades');b=s.index('def test_metrics',a)
s=s[:a]+'''def test_invalid_scores():
    from pydantic import ValidationError
    for value in [-1,11,float("nan")]:
        with pytest.raises(ValidationError):
            intent.CandidateScore(movie_id=1,score=value)

'''+s[b:]
a=s.index('def test_order_and_grounded_reasons');b=s.index('def test_openai_compatible',a)
s=s[:a]+'''def test_score_ids_and_fusion(monkeypatch):
    movies=catalog().head(3).to_dict("records")
    for i,m in enumerate(movies):
        m.update(hybrid_rank=i+1,hybrid_score=3-i)
    monkeypatch.setattr(intent,"generate",lambda *args:intent.Ranking(scores=[
        intent.CandidateScore(movie_id=3,score=10),intent.CandidateScore(movie_id=1,score=0)]))
    trace=[{}]
    scores=intent.rerank("test",movies,3,trace)
    assert scores=={3:1,1:0} and trace[0]["partial"]==2
    ordered=intent.blended_order(movies,scores)
    assert ordered[1]["movie_id"]==2
    assert [m["movie_id"] for m in intent.blended_order(movies,{})]==[1,2,3]
    assert ordered[0]["final_score"]==pytest.approx(.7)
    assert intent.blended_order(movies,scores,True)[0]["final_score"]==pytest.approx(.9)

'''+s[b:]
a=s.index('def test_incomplete_grades');b=s.index('def test_unmatched',a);s=s[:a]+s[b:]
s=s.replace('assert all(abs(v - 1) < 1e-9 for v in perfect.values())','assert all(abs(v - 1) < 1e-9 for v in perfect.values())')
p.write_text(s)
