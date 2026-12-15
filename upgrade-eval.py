from pathlib import Path
p=Path("evaluate.py");s=p.read_text()
s=s.replace('def score(ids, valid, grades, vectors):','def score(ids, valid, grades, vectors, retrieval=None, capped=None):')
s=s.replace('        "Recall@10": hit.sum() / np.count_nonzero(grades),','''        "Recall@10": hit.sum() / np.count_nonzero(grades),
        "Oracle Recall@10 (cap25)": float(np.isin(ids,capped).sum()/len(capped)) if capped is not None else hit.sum()/min(25,np.count_nonzero(grades)),
        "Recall@50": float(np.count_nonzero(grades[retrieval[:50]])/np.count_nonzero(grades)) if retrieval is not None else hit.sum()/np.count_nonzero(grades),
        "Recall@100": float(np.count_nonzero(grades[retrieval[:100]])/np.count_nonzero(grades)) if retrieval is not None else hit.sum()/np.count_nonzero(grades),''')
s=s.replace('scores = score(ids, valid, grades, engine.index.reconstruct_batch(ids))','''retrieval=np.array([mapping[mid] for mid in result["retrieval_ids"]],dtype=np.int64)
                # Fixed oracle set, chosen independently of returned results and model output.
                relevant_ids=np.flatnonzero(grades)
                capped=sorted(relevant_ids,key=lambda i:(-grades[i],-df.iloc[i].imdb_rating,-df.iloc[i].votes,int(df.iloc[i].movie_id)))[:25]
                scores = score(ids, valid, grades, engine.index.reconstruct_batch(ids),retrieval,capped)''')
s=s.replace('                    ids=mids,','                    ids=mids,\n                    retrieval_ids=result["retrieval_ids"],\n                    capped_oracle_ids=[int(df.iloc[i].movie_id) for i in capped],')
p.write_text(s)
p=Path("charts.py");s=p.read_text().replace('("latency", ["Mean ms", "P95 ms"]','("retrieval", ["Recall@50","Recall@100","Oracle Recall@10 (cap25)"],"Retrieval recall and capped oracle recall"),\n        ("latency", ["Mean ms", "P95 ms"]')
p.write_text(s)
