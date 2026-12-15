from pathlib import Path
p=Path("build.py");s=p.read_text().replace('MODEL = "sentence-transformers/all-MiniLM-L6-v2"','MODEL = "BAAI/bge-base-en-v1.5"\nQUERY_PREFIX = "Represent this sentence for searching relevant passages: "')
a=s.index('    return (',s.index('def profiles'));b=s.index('\n\ndef encoder',a)
s=s[:a]+'''    return df.apply(lambda m: f"{m.title} is a {m.release_year} {m.language} movie from {m.country}. "
        f"Genres: {m.genre.replace('|', ', ')}. Themes: {m.subgenre}. "
        f"Directed by {m.director}, starring {m.lead_actor} and {m.lead_actress}. "
        f"Runtime {m.runtime_min} minutes. Listed on {m.streaming_platform}.",axis=1)
'''+s[b:]
s=s.replace('local = DATA / "encoder"','local = DATA / "bge-encoder"').replace('batch_size=256 if device == "cuda" else 64','batch_size=64 if device == "cuda" else 16')
p.write_text(s)
p=Path("intent.py");s=p.read_text();a=s.index('CODES =');b=s.index('\ndef mentioned',a)
s=s[:a]+'''local = httpx.Client(trust_env=False)

class CandidateScore(BaseModel):
    movie_id: int
    score: float = Field(ge=0, le=10, allow_inf_nan=False)

class Ranking(BaseModel):
    scores: list[CandidateScore] = Field(default_factory=list, max_length=25)

'''+s[b:]
a=s.index('        if count:');b=s.index('        payload =',a)
s=s[:a]+s[b:]
s=s.replace('        data = r.json()','        data = r.json()\n        if data.get("done_reason") == "length" or (COMPAT and data.get("choices", [{}])[0].get("finish_reason") == "length"):\n            raise ValueError("JSON generation reached token limit")')
s=s.replace('            merged["themes"] = " ".join([parsed.themes, *soft]).strip()[:200]','            merged["themes"] = " ".join([parsed.themes, *soft]).strip()[:200]\n            # Explicit metadata queries keep the same retrieval as Hybrid.\n            if fixed:\n                merged["themes"] = ""')
a=s.index('def rerank(')
s=s[:a]+'''def rerank(prompt, movies, n, trace):
    rows=[dict(movie_id=m["movie_id"], hybrid_rank=m.get("hybrid_rank",i+1),
        rating=m["imdb_rating"],vote_count=m["votes"],genres=m["genre"],
        subgenre=m["subgenre"],year=m["release_year"],country=m["country"],
        language=m["language"],streaming_platform=m["streaming_platform"]) for i,m in enumerate(movies)]
    task=("Score every movie for this request from 0 to 10. Return scores with exact movie_id values. "
          "Use genre/subgenre relevance first, then rating, vote_count and hybrid_rank as evidence. "
          "Keep strong original matches highly scored. Do not invent films. Request: "+json.dumps(prompt)+
          "\\nCandidates: "+json.dumps(rows,separators=(",",":")))
    ranked=generate(task,Ranking,trace,1000)
    if ranked is None:
        return {}
    valid={m["movie_id"] for m in movies}
    scores={}
    duplicates=set()
    for item in ranked.scores:
        if item.movie_id in valid:
            if item.movie_id in scores:
                duplicates.add(item.movie_id)
            scores[item.movie_id]=item.score/10
    for mid in duplicates:
        scores.pop(mid,None)
    if set(scores)!=valid or len(ranked.scores)!=len(valid):
        trace[-1]["partial"]=len(scores)
        log.warning("Qwen missing/invalid scores: %d of %d; retaining Hybrid slots",len(scores),len(valid))
    trace[-1]["selected"]=scores
    return scores


def blended_order(movies,scores,strict=False):
    """Missing IDs retain their Hybrid slots. Normalize the persisted hybrid signal."""
    if not scores:
        return list(movies)
    weight=0.10 if strict else 0.30
    values=[m["hybrid_score"] for m in movies]
    lo,hi=min(values),max(values)
    def final(m):
        hybrid=(m["hybrid_score"]-lo)/(hi-lo) if hi>lo else 1.
        return (1-weight)*hybrid+weight*scores[m["movie_id"]]
    slots=[i for i,m in enumerate(movies) if m["movie_id"] in scores]
    ordered=sorted((movies[i] for i in slots),key=lambda m:-final(m))
    result=list(movies)
    for i,m in zip(slots,ordered):
        result[i]=dict(m,final_score=final(m),qwen_score=scores[m["movie_id"]])
    return result
'''
p.write_text(s)
p=Path("engine.py");s=p.read_text().replace('catalog, encoder','catalog, encoder, MODEL, QUERY_PREFIX').replace('parse, rerank','parse, rerank, blended_order')
s=s.replace('if info["sha256"] !=','if info["model"] != MODEL:\n            raise ValueError("Embedding model changed. Run build.py.")\n        if info["sha256"] !=')
s=s.replace('[text], normalize_embeddings=True','[QUERY_PREFIX+text], normalize_embeddings=True')
s=s.replace('bool(tests) and not intent.themes','bool(tests)')
s=s.replace('order = np.argsort(-scores, kind="stable")','order = np.lexsort((-self.quality[eligible],-scores))')
s=s.replace('if len(shortlist) >= 100:','if len(shortlist) >= max(100,n):')
s=s.replace('for _ in range(min(25 - len(ids), len(shortlist))):\n                    best = int(np.argmax(0.78 * relevance - 0.22 * penalty))','for step in range(min(n - len(ids), len(shortlist))):\n                    best = step if step < 3 else int(np.argmax(0.94 * relevance - 0.06 * penalty))')
s=s.replace('        ids = []','        ids = []\n        raw_scores = {}')
s=s.replace('            order = np.lexsort','            raw_scores.update({int(i):float(v) for i,v in zip(eligible,scores)})\n            order = np.lexsort')
s=s.replace('        for m, i in zip(movies, ids):','        for rank,(m, i) in enumerate(zip(movies, ids),1):\n            m["hybrid_rank"]=rank\n            m["hybrid_score"]=raw_scores[int(i)]')
s=s.replace('candidates, filters, strict = self.candidates(prompt, intent, method, n)','retrieved, filters, strict = self.candidates(prompt, intent, method, 100)\n        candidates=retrieved[:25] if method in {"Hybrid","Qwen"} else retrieved[:n]')
a=s.index('        order = {mid:');b=s.index('        for m in movies:',a)
s=s[:a]+'''        ordered=blended_order(candidates,picks,bool(filters))
        movies=sorted(ordered,key=lambda m:len(m["misses"]))[:n]
'''+s[b:]
s=s.replace('m["why"] = picks.get(\n                mid,\n                f"{m[\'subgenre\']} · {m[\'genre\'].replace(\'|\', \', \')} · {m[\'language\']}",\n            )','m["why"] = f"{m[\'subgenre\']} · {m[\'genre\'].replace(\'|\', \', \')} · {m[\'language\']}"')
s=s.replace('            candidates=len(candidates),','            candidates=len(candidates),\n            retrieval_ids=[m["movie_id"] for m in retrieved],')
p.write_text(s)
