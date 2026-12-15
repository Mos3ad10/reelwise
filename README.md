# Reelwise: real TMDb movie discovery

The active source is the locally supplied [alanvourch/tmdb-movies-daily-updates](https://www.kaggle.com/datasets/alanvourch/tmdb-movies-daily-updates) snapshot at `data/alanvourchtmdb-movies-daily-updates/TMDB_all_movies.csv`.

`build.py` reads 1,287,536 source rows in chunks, retains released movies with a nonempty title and overview, a valid poster path/date, and at least 10 TMDb votes, deduplicates positive IDs, then keeps the 100,000 highest-vote movies. Exact cumulative counts and source/clean SHA-256 values live in `reports/preprocessing.json`. `reports/tmdb-source-inspection.json` records all 30 columns and complete sample rows.

## Retrieval and media

The Hybrid pipeline combines BM25 (`k1=1.5`, `b=.75`), normalized `BAAI/bge-base-en-v1.5` embeddings in FAISS IndexFlatIP, and quality priors from actual TMDb ratings/votes/popularity. Profiles include real keywords, cast, directors, genres and overview. BGE truncates at 512 tokens and profiles include the first 15 cast credits. Hard entity filters inspect the complete cast and all directors.

Explicit negatives never relax. If positive constraints leave too few movies, close matches show their missing filters. Missing catalog actors/directors/titles produce a visible notice. Compact Qwen scores the top 12 candidates once. Overview snippets are at most 120 characters only in the reranking prompt. Full profiles and UI descriptions remain intact. Ollama uses `think=false`, `format="json"`, 4096 context tokens, a 120-second client timeout, and single-line JSON with 12 named score slots. Integer 0–100 transport scores map to the 0–10 scale, then normalize for fusion. Missing required entities cap scores at 2/10. Flat, missing, invalid, timeout and HTTP failures retain Hybrid order and log exact causes without corrective retries. Fusion reorders only Hybrid’s selected ten using 80% normalized Hybrid and 20% normalized Qwen scores, preserving precision membership.

Posters come directly from `poster_path`. Movie and provider URLs use the CSV's TMDb ID. Only `/3/movie/{id}/watch/providers` needs network requests. SQLite caches provider results for 14 days, including valid empty availability. The link region prefers EG, then US, then another available region. Ratings shown in the UI are TMDb `vote_average`; original IMDb rating/vote fields remain separate.

The CSV has no subscription-platform availability field. Country and cast values are memberships, not a single primary country or two lead-only actors. Legacy `lead_actor` / `lead_actress` fields alias the first two credits without inferring gender. The old synthetic CSV remains on disk for provenance and is never loaded by the active application.

## Setup and launch (PowerShell)

Use the existing Python environment at `$env:LOCALAPPDATA/reco-gpu/Scripts/python.exe`, or create an environment with `requirements.txt`. Python 3.10+ and Node/npm are required. The local BGE weights live at `data/bge-encoder/`. Ollama must expose `qwen3:8b` at a loopback address.

`.env` accepts `TMDB_API_KEY` or `TMDB_ACCESS_TOKEN`, `OLLAMA_BASE_URL`, `QWEN_MODEL`, and `REELWISE_COMPACT`. Keys are optional for CSV artwork and necessary for live provider enrichment. Do not commit credentials.

```powershell
& "$env:LOCALAPPDATA/reco-gpu/Scripts/python.exe" -X utf8 build.py
& "$env:LOCALAPPDATA/reco-gpu/Scripts/python.exe" -X utf8 media.py
& "$env:LOCALAPPDATA/reco-gpu/Scripts/python.exe" -X utf8 featured.py
npm --prefix web run build
./launch.ps1 -Action Start -NoBrowser
```

Open http://localhost:8000 or double-click `Start_Movie_Recommender.bat`. Use `Stop_Movie_Recommender.bat` to stop the launcher-owned backend. `-Mode Compact` scores up to 12 candidates; the legacy `-Mode Frozen` flag selects full scoring in the current code, not the archived synthetic engine.

## Evaluation and artifacts

`benchmarks.py` defines 50 Dev and 40 Held-out prompts with independent metadata labels. The two prompt sets do not overlap. `evaluate.py` runs Popularity, BM25, Dense, Hybrid and Qwen across both sets: 450 responses. Labels use metadata membership and TMDb rating grades, not human preferences. All methods use the same filter implementation. Qwen can add model-parsed constraints. Provider enrichment is disabled during ranking benchmarks, and separate live verification covers network/provider behavior. Failed model calls remain in the measured results; the current reranker makes no corrective retries.

```powershell
& "$env:LOCALAPPDATA/reco-gpu/Scripts/python.exe" -X utf8 evaluate.py
# Resume an interrupted run on exactly the same catalog/code/prompts:
& "$env:LOCALAPPDATA/reco-gpu/Scripts/python.exe" -X utf8 evaluate.py --resume
& "$env:LOCALAPPDATA/reco-gpu/Scripts/python.exe" -X utf8 charts.py
& "$env:LOCALAPPDATA/reco-gpu/Scripts/python.exe" -X utf8 migration_report.py
& "$env:LOCALAPPDATA/reco-gpu/Scripts/python.exe" -X utf8 verify_queries.py
& "$env:LOCALAPPDATA/reco-gpu/Scripts/python.exe" -X utf8 docs/build_documentation.py
node web/export-docs.mjs
& "$env:LOCALAPPDATA/reco-gpu/Scripts/python.exe" -X utf8 deck.py
& "$env:LOCALAPPDATA/reco-gpu/Scripts/python.exe" -X utf8 -m pytest tests -q
node web/smoke.mjs --qwen
```

Current evidence: `reports/runs.jsonl`, `metrics.json`, `migration-report.md`, `audit.json`, `query-verification.json`, `reports/figures/*.png`, `docs/PROJECT_DOCUMENTATION.pdf` (four pages), and `presentation/index.html` with `slides.md` speaker notes.

Historical synthetic evidence is archived under `reports/synthetic-archive/` and `reports/polish/`. Old `upgrade*`, `polish*`, `compare-upgrade.py`, `create-heldout.py`, `finalize_polish.py` and `verify_polish.py` scripts reproduce historical experiments and must not overwrite current measurements. They are not part of the active build or evaluation commands above.

This snapshot is not updated automatically. Refresh the source and rerun the complete build to update it. Low-vote/new films may be missing, image paths can expire, and provider availability varies by region/time. No user-history personalization or human preference study is included.

This product uses the TMDb API but is not endorsed or certified by TMDb. Watch availability is supplied through TMDb/JustWatch.

The final UI regression check found that Peter's To-Do List belongs to Spider-Man despite its indirect title ([MUBI](https://mubi.com/en/us/films/peter-s-to-do-list)). Spider-Man exclusions also inspect Peter Parker / Spider-Verse aliases. The two affected Dev/Held-out prompts were rerun across all methods. `reports/tmdb-pre-franchise-fix/` preserves the original evidence, and `reports/exclusion-regression.json` records the revision. Final held-out results include this functional fix and should be treated as regression validation rather than an untouched test set.

The Qwen optimization diagnosis, per-cause counts, before/after latency and acceptance gates are in `reports/qwen-optimization.json`. The two previous HTTP 500 errors were CUDA out-of-memory failures in Ollama’s server log. Previous evidence is preserved under `reports/qwen-before/`. Run `python qwen_report.py` after evaluation to regenerate the comparison report and graph.
