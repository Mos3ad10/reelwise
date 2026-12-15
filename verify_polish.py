"""Recompute published polish metrics from saved IDs and catalog rules, without model calls."""
import json
from pathlib import Path
import numpy as np
import faiss
from build import catalog
from evaluate import oracle,score
root=Path("reports/polish")
df=catalog()
index=faiss.read_index("data/movies.faiss")
mapping={int(mid):i for i,mid in enumerate(df.movie_id)}
for variant in ["before","after"]:
    rows=[json.loads(l) for l in (root/f"{variant}-runs.jsonl").read_text().splitlines()]
    assert len(rows)==180 and len({(r["split"],r["method"],r["prompt"]) for r in rows})==180
    for row in rows:
        rules=row["rules"]
        valid,grades=oracle(df,{k:v for k,v in rules.items() if k not in ["before","exclude"]},row["subgenres"])
        for g in rules.get("exclude",[]):
            valid &= ~df.genre.str.split("|").apply(lambda genres:g in genres).values
        if "before" in rules:valid &= df.release_year.values<rules["before"]
        grades*=valid
        relevant=np.flatnonzero(grades)
        assert row["relevant"]==len(relevant)>0
        ids=np.array([mapping[i] for i in row["ids"]])
        assert len(ids)==len(np.unique(ids))==df.iloc[ids].title.nunique()==10
        retrieved=np.array([mapping[i] for i in row["retrieval_ids"]])
        order=np.lexsort((df.movie_id.values[relevant],-df.votes.values[relevant],-df.imdb_rating.values[relevant],-grades[relevant]))
        computed=score(ids,valid,grades,index.reconstruct_batch(ids),retrieved,relevant[order[:25]])
        for key,value in computed.items():assert abs(value-row["metrics"][key])<1e-10,(variant,key)
        assert row["metrics"]["Relevant set size"]==len(relevant)
        assert row["metrics"]["Maximum Recall@10"]==min(10,len(relevant))/len(relevant)
    print(variant,"180 results verified against catalog and returned IDs")
