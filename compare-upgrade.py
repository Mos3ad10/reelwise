import json
from pathlib import Path
import numpy as np
from build import catalog
from evaluate import oracle, tasks
d=catalog();mapping={int(v):i for i,v in enumerate(d.movie_id)}
before=json.loads(Path("reports/before-upgrade/metrics.json").read_text())
after=json.loads(Path("reports/metrics.json").read_text())
lines=["# Ranking upgrade comparison","", "All values are averages over the same 50 development prompts. The catalog and relevance rules are unchanged. The embedding model, profiles, diversity selection, and Qwen scoring changed together. This comparison does not isolate their individual effects.","","| Method | P@10 before | P@10 after | NDCG@10 before | NDCG@10 after | Raw Recall@10 before | Raw Recall@10 after | Retrieval Recall@50 | Retrieval Recall@100 | Capped oracle Recall@10 |","|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
for m,r in after["results"].items():
 b=before["results"][m]
 lines.append(f'| {m} | {b["P@10"]:.1%} | {r["P@10"]:.1%} | {b["NDCG@10"]:.3f} | {r["NDCG@10"]:.3f} | {b["Recall@10"]:.2%} | {r["Recall@10"]:.2%} | {r["Recall@50"]:.2%} | {r["Recall@100"]:.2%} | {r["Oracle Recall@10 (cap25)"]:.2%} |')
lines+=["","## Recall definitions","","Raw recall retains all relevant movie IDs in the denominator. Broad queries can have thousands of relevant records, so low raw recall at ten is expected. Retrieval recall measures the first 50 or 100 retrieved IDs before Qwen, with the same full denominator. Distinct titles still limit the retrieval list to at most 225 titles.","","Capped oracle recall uses a fixed set of at most 25 relevant IDs selected by relevance grade, then rating, votes and movie ID. The set is independent of retrieved results. Numerator and denominator both refer to that same set. It measures recovery of these particular oracle IDs and is not interchangeable with full-catalog recall. Previous runs lack retrieval IDs, so historical Recall@50 and Recall@100 are unavailable.","","## Implementation","","BGE-base-en-v1.5 encodes natural-language movie profiles. Queries include the published BGE search prefix. All 100,000 profiles remain indexed. MMR uses lambda 0.94 and preserves the initial three titles. Bayesian rating, log votes and top_100_prob contribute to quality scoring and break equal fusion scores.","","Qwen scores explicit movie IDs from 0 to 10. Final ranking blends min-max normalized Hybrid scores with Qwen score / 10, at weights 0.70 and 0.30. Filtered queries use weights 0.90 and 0.10. Missing or duplicated scores retain their Hybrid slots. JSON calls disable thinking and reject token-limit completion, with fallbacks recorded in logs. A context of 8,192 and a 1,000-token output budget accommodate candidate metadata.","","The benchmark uses synthetic metadata judgments and the existing development prompts. It does not establish viewer satisfaction or unseen-query performance."]
Path("reports/upgrade-comparison.md").write_text("\n".join(lines)+"\n",encoding="utf8")
Path("reports/upgrade-comparison.json").write_text(json.dumps({"before":before,"after":after},indent=2))
print("\n".join(lines[:12]))


from charts import plt,save
fig,axes=plt.subplots(1,2,figsize=(12,5))
for ax,key in zip(axes,["P@10","NDCG@10"]):
    methods=list(after["results"])
    x=np.arange(len(methods))
    ax.bar(x-.18,[before["results"][m][key] for m in methods],.36,label="Before",color="#769cc9")
    ax.bar(x+.18,[after["results"][m][key] for m in methods],.36,label="After",color="#ffad72")
    ax.set_xticks(x,methods)
    ax.set_title(key)
    ax.set_ylim(0,1.12)
    ax.legend(frameon=False)
save(fig,"Same 50 prompts before and after the upgrade","comparison")
