import json
from pathlib import Path
from engine import Engine
from benchmarks import dev_tasks
engine=Engine()
queries=[list(dev_tasks())[i][1] for i in [0,1,10,20,30,40,42]]
engine.signals('A science fiction movie','Hybrid')
runs=[]
for q in queries:
 r=engine.recommend(q,'Qwen',record=False,enrich=False)
 runs.append(r)
 print(json.dumps({k:r[k] for k in ['prompt','ms','degraded','fallback_causes','latency','qwen']}),flush=True)
Path('reports/qwen-dev-probe.json').write_text(json.dumps(runs,indent=2),encoding='utf8')
