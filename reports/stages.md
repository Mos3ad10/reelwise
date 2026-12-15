# Reelwise verification record

14 December 2026. All commands ran from D:\RECO PRO using the project Python environment described in [the guide](../README.md). Commands use python as shorthand for that interpreter.

## 1. Dataset and TMDb audit

- Created .gitignore, .env.example, requirements.txt, charts.py and media.py. Downloaded the named Kaggle ZIP and extracted the CSV. The release has 100,000 IDs, 27 columns, 225 distinct titles and zero null cells. The CSV header supersedes the design estimate of 29 columns.
- Ran `python charts.py` and `python media.py`. The six EDA PNGs cover year, genre, rating, country, platform and target correlations. Inspect [distributions](distributions.json) and the [200-row audit](audit.json).
- A seed of 42 produced 25 samples per decade. Three matched a TMDb title within one release year (1.5%). Two had posters and two had overviews. None had provider links. There were no failed sample lookups. This is a balanced sample across decades, not a census.
- To repeat, run both commands with TMDb configured. Successful cached lookups expire after 14 days. The audit never gates indexing.

## 2. Retrieval

- Created build.py and engine.py. Ran `python build.py` with MiniLM-L6-v2, CUDA and batches of 256. All 391 batches finished. The hardware was an RTX 4070 with 12 GB total VRAM. FAISS stores 100,000 normalized 384-dimensional vectors. The TF-IDF vocabulary contains 182 terms. [Index metadata and CSV hash](index.json) record the build.
- Use `python -m pytest -q tests` to check index loading, fusion ties, distinct titles, filtering and relaxation. The live Korean thriller query produced 99 eligible rows before ranking.

## 3. Qwen and real media

- Created intent.py, Modelfile, import-local.ps1 and featured.py. Converted five existing Qwen3-8B safetensors shards to GGUF offline and quantized them with llama-quantize Q4_K_M. Ran `ollama create qwen3:8b -f Modelfile`. The registered GGUF SHA-256 is 740ed9fb413bb8b7b4e78f7ae8012aa1859d0d626ba2861aa07ff878cff3887e. The original files remain in place. Temporary GGUFs and an incomplete registry download were removed after verification.
- `ollama show qwen3:8b` reported Qwen3, 8.2B parameters, Q4_K_M. `ollama ps` reported 100% GPU and 4,096 active context tokens. The local model interprets themes and grades the entire shortlist. Each grade and selected explanation maps to a catalog row. Explicit filters override invented numeric limits. Failed generations trigger a visible fallback.
- Ran `python featured.py`. The final cache supplied 18 exact-year examples, 15 with provider links. This shelf intentionally selects verified poster examples and does not estimate catalog-wide availability. Live TMDb requests confirmed the Dark City (1998) poster and US provider link matched the served record. Recheck via /api/featured and /api/logs.

## 4. Evaluation

- Created evaluate.py and four additional evaluation PNGs. Ran `python evaluate.py --baselines`, then `python evaluate.py --resume` after Qwen was available. [All 250 rows](runs.jsonl) have ten distinct IDs and zero media errors. Each of the 50 final Qwen rows used two successful model calls, without a fallback. See [metrics](metrics.json) and [charts](figures/).
- The [pilot](pilot.jsonl) informed quality weights. The same prompts appear in the final benchmark. The hybrid method scored 0.7375 NDCG@10 and Qwen scored 0.4312. On the ten mood prompts, Qwen precision@10 was 0.82 versus 0.50 for hybrid. All methods satisfied the measured explicit constraints. The metadata judgments and scoring limitations appear in the README.
- Hybrid averaged 184 ms. Qwen averaged 3,096 ms, with a 3,592 ms 95th percentile. Models and much of the media cache were warm. These timings exclude startup and initial model loading. To repeat all measurements run `python evaluate.py`.

## 5. Application

- Created app.py, start.ps1 and the Vite application in web/. Ran `npm --prefix web run build`. The production build serves at http://127.0.0.1:8000 with FastAPI. The health endpoint reported 100,000 rows, Qwen and TMDb configured.
- `node web/smoke.mjs --qwen` passed with the final server. The browser loaded 18 spotlight posters and exercised carousel navigation, dialog open and close, charts, logs, search and reset. The 390-pixel mobile view and 1,440-pixel desktop view fit without horizontal overflow. The live request took 3.93 seconds and returned ten qualifying titles with all four requested constraints and no fallback. See output/playwright/ and logs/requests.jsonl.

## 6. Presentation and handoff

- Created ../CODEX_PROMPT_PLAN.md, ../README.md, ../deck.py, the presentation template, [standalone slides](../presentation/index.html), [speaker notes](../presentation/slides.md) and tests/test_reelwise.py.
- Ran `python -m pytest -q tests` with 22 passing tests. Tests include malformed model output, timeouts, invalid grades, provider cache behavior, HTTP 404 and 429, the invented year regression, and aggregate rechecks for the published run.
- Ran `python deck.py` and `node web/check-deck.mjs`. All seven slides rendered, advanced correctly and showed embedded images without overflow. Inspected desktop and mobile screenshots and every slide.
- The principal limits are synthetic catalog facts, scarce verifiable media, and metadata-derived relevance judgments. Qwen can infer unintended themes or give many candidates the same score. Hybrid order breaks those ties. No human preference study was conducted.



## Subsequent ranking upgrade

The initial measurements above describe the original release. Current results and changed recall definitions appear in [the upgrade comparison](upgrade-comparison.md). The original run and metrics are preserved in before-upgrade/. The updated model, scoring and retrieval code require rebuilding the indexes before startup.
