from pathlib import Path
p=Path("intent.py");s=p.read_text(encoding="utf8").replace('scores: list[CandidateScore] = Field(default_factory=list, max_length=25)','scores: dict[str, float] = Field(default_factory=dict)')
a=s.index('        if schema is Ranking and count:');b=s.index('        payload =',a)
s=s[:a]+'''        if schema is Ranking and count:
            keys=[str(mid) for mid in count]
            spec["properties"]["scores"]={"type":"object","properties":{key:{"type":"number","minimum":0,"maximum":10} for key in keys},"required":keys,"additionalProperties":False}
'''+s[b:]
s=s.replace('"Score every movie for this request from 0 to 10. Return scores with exact movie_id values. "','''"Score every movie for this request from 0 to 10. Return a scores object keyed by exact movie_id, "
        'such as {"scores":{"123":8.5}}. Include each supplied ID once. ' ''')
a=s.index('    duplicates = set()');b=s.index('    if set(scores)',a)
s=s[:a]+'''    for key,value in ranked.scores.items():
        if key.isdigit() and int(key) in valid and 0<=value<=10:
            scores[int(key)]=value/10
'''+s[b:]
p.write_text(s,encoding="utf8")
p=Path("tests/test_reelwise.py");s=p.read_text();a=s.index('intent.Ranking(\n            scores=[');b=s.index('\n    trace =',a)
s=s[:a]+'''intent.Ranking(scores={"3":10,"1":0}),
    )
'''+s[b:]
p.write_text(s,encoding="utf8")
