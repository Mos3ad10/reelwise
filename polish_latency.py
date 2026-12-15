from pathlib import Path
p=Path("intent.py");s=p.read_text(encoding="utf8")
s=s.replace('COMPAT = BASE.endswith("/v1")','COMPAT = BASE.endswith("/v1")\nCOMPACT = os.getenv("REELWISE_COMPACT", "1") == "1"')
s=s.replace('key: {"type": "number", "minimum": 0, "maximum": 10} for key in keys','key: {"type": "integer" if COMPACT else "number", "minimum": 0, "maximum": 10} for key in keys')
s=s.replace('                think=False,','                think=False,\n                keep_alive="30m",')
s=s.replace('            if fixed:\n                merged["themes"] = ""','            if fixed:\n                merged["themes"] = ""')
# Deterministic hard filters previously override all model themes. Avoid redundant parsing only in this case.
s=s.replace('    merged = {}\n    if use_model:', '''    merged = {}
    duration_words=re.search(r"\\b(hours?|minutes?)\\b",prompt,re.I)
    if COMPACT and fixed and (not duration_words or any(k.startswith("runtime_") for k in fixed)):
        trace.append(dict(task="Intent",ms=0.,skipped="Explicit filters already parsed",output=json.dumps(fixed)))
        return Intent(**fixed)
    if use_model:''')
s=s.replace('    rows = [','    movies=movies[:15] if COMPACT else movies\n    rows = [',1)
s=s.replace('    task = (\n        "Score every movie', '''    if COMPACT:
        header="movie_id|hybrid_rank|rating|vote_count|genres|subgenre|year|country|language|streaming_platform"
        candidate_text=header+"\\n"+"\\n".join("|".join(str(v) for v in row.values()) for row in rows)
    else:
        candidate_text=json.dumps(rows,separators=(",",":"))
    task = (
        ("Use integer scores and compact JSON without whitespace. " if COMPACT else "")+
        "Score every movie''')
s=s.replace('json.dumps(rows, separators=(",", ":"))','candidate_text')
s=s.replace('ranked = generate(task, Ranking, trace, 1000,','ranked = generate(task, Ranking, trace, 220 if COMPACT else 1000,')
# capture actual generation costs
s=s.replace('        entry["output"] =','        entry["tokens"]=data.get("eval_count")\n        entry["prompt_tokens"]=data.get("prompt_eval_count")\n        entry["output"] =')
p.write_text(s,encoding="utf8")
