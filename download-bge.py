import httpx,concurrent.futures,pathlib,hashlib
root=pathlib.Path("data/bge-encoder")
base="https://huggingface.co/BAAI/bge-base-en-v1.5/resolve/main/"
for name in ["modules.json","config.json","tokenizer.json","tokenizer_config.json","special_tokens_map.json","vocab.txt","1_Pooling/config.json","sentence_bert_config.json"]:
 r=httpx.get(base+name,follow_redirects=True,timeout=30);r.raise_for_status();(root/name).write_bytes(r.content)
r=httpx.get(base+"model.safetensors?download=true",headers={"Range":"bytes=0-0"},follow_redirects=True,timeout=60)
r.raise_for_status()
size=int(r.headers["content-range"].split("/")[-1])
print("Downloading",size,flush=True)
def chunk(start):
 end=min(size,start+4000000)-1
 for attempt in range(4):
  try:
   r=httpx.get(base+f"model.safetensors?download=true&part={start}",headers={"Range":f"bytes={start}-{end}"},follow_redirects=True,timeout=90)
   assert r.status_code==206 and len(r.content)==end-start+1
   return r.content
  except Exception:
   if attempt==3: raise
with concurrent.futures.ThreadPoolExecutor(8) as pool,(root/"model.safetensors").open("wb") as file:
 for b in pool.map(chunk,range(0,size,4000000)):
  file.write(b);file.flush()
print("Complete",size,flush=True)
