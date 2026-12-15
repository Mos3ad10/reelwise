# Reelwise speaker notes

## 1. Reelwise

This update replaces the synthetic catalog with real TMDb metadata. The existing cinema background is an illustration. Local movie profiles and model inference stay on this machine. Date: 15 December 2026.

Sources: reports/index.json. Kaggle: https://www.kaggle.com/datasets/alanvourch/tmdb-movies-daily-updates. Cover: existing AI-generated cinema artwork.

## 2. 100,000 real films replace synthetic records

The source snapshot has 30 columns. The retained catalog has 90,040 distinct titles and unique TMDb IDs. Films with the same title remain separate records. Source counts describe this local snapshot, not today’s online Kaggle release.

Sources: reports/tmdb-source-inspection.json, preprocessing.json, audit.json.

## 3. Filtering removes empty and zero-vote noise

Every count is cumulative. All 103,130 qualifying records have unique positive IDs. The cap removes 3,130 qualifying low-vote records. Optional keywords and credits can remain empty. Original IMDb fields remain separate from displayed TMDb ratings.

Sources: build.py prepare(); reports/preprocessing.json.

## 4. BM25 and BGE search real movie profiles

BM25 uses k1=1.5 and b=.75 with 287,733 terms. BGE-base-en-v1.5 uses 768-dimensional normalized vectors and a 512-token context. Profiles include the first 15 cast credits and full overview before context truncation. Hard filters check all credits. Build took 257.3 seconds on NVIDIA GeForce RTX 4070.

Sources: build.py; engine.py; reports/index.json.

## 5. Names and exclusions remain explicit

The parser must distinguish the actor request from a director with the same name. Literal matches require role context and full name boundaries. Exclusion checks include title, overview, keywords and credits. Name-only CSV credits still cannot resolve every homonym. Missing catalog entities produce a visible notice.

Sources: intent.py; engine.py checks(); tests/test_real_catalog.py; reports/query-verification.json.

## 6. The Tom Holland query now finds real matches

This is a live Qwen request with provider enrichment enabled. Check raw intent, exclusions, model scores and source cast in the saved JSON. The poster count measures returned paths and browser checks verify remote loading separately. If fewer than ten exact films remain after broad exclusions, the UI marks relaxed picks.

Sources: reports/query-verification.json; logs/requests.jsonl.

## 7. Poster identity no longer depends on title search

There were zero provider HTTP errors in the 100-record fixed random sample. The audit counts direct poster paths, not an independent remote image fetch for every sampled film. Region preference is EG, US, then another available region. Provider availability can change. Posters remain available when provider calls fail or credentials are absent.

Sources: media.py; reports/audit.json; tests/test_real_catalog.py.

## 8. Dev and held-out evaluation use fixed labels

The prompt set stays fixed. After UI review found an indirectly titled Spider-Man short, the two affected prompts were rerun across every method with a Peter Parker franchise exclusion. Final held-out figures include this functional regression fix. All methods share explicit filters. Qwen cannot invent additional hard constraints. Fusion preserves Hybrid’s selected ten and changes only their order with 80% normalized Hybrid and 20% normalized Qwen scores. Matching metadata rows receive grade 1, or grade 2 when rating is at least 7.5. Labels do not measure subjective viewer satisfaction. Provider HTTP calls are disabled during ranking benchmarks. Live verification measures enrichment separately. Failed model calls and fallback runs remain in measurements.

Sources: benchmarks.py; reports/benchmark-prompts.json; evaluate.py; reports/runs.jsonl.

## 9. Compare quality on the two prompt sets

Read P@10, NDCG@10 and independent constraint compliance together. Small result sets can require labeled relaxation. These measurements compare current methods on real metadata. Historical synthetic results use different data and labels and cannot establish a direct before/after ranking gain.

Sources: reports/metrics.json; reports/migration-report.md; reports/figures/heldout.png.

## 10. Compact scoring removes the retry loop

Previous fallbacks: 20 flat scores and two CUDA OOM HTTP 500 errors, not timeouts or malformed JSON. Compact scores 12 named slots once, with 120-character overview snippets, think=false, format=json and a 4096-token context. Full overviews remain in retrieval and the UI. Transport scores are integers 0–100, normalized for fusion. Explicit intent parsing skips unnecessary model calls. Timings include parsing and retrieval, with network enrichment disabled.

Sources: reports/metrics.json; reports/runs.jsonl; reports/figures/qwen-optimization.png; reports/qwen-optimization.json.

## 11. Recall depends on the number of relevant films

Recall uses the entire independently relevant catalog set as denominator. A broad genre can contain thousands of relevant films. Even ten correct recommendations then produce low recall. Maximum Recall@10 equals min(10,relevant count) divided by relevant count. Neither metric should be substituted with precision.

Sources: evaluate.py score(); reports/metrics.json; reports/figures/recall-clarity.png.

## 12. Run the demo and inspect its evidence

This is a local snapshot, not an automatic daily sync. Newly released or low-vote titles can be excluded. The dataset lacks subscription-platform fields. Watch availability is regional and time-dependent. No human preference study or user-history personalization is included. TMDb API attribution: this product is not endorsed or certified by TMDb. Availability through TMDb/JustWatch.

Sources: README.md; docs/PROJECT_DOCUMENTATION.pdf; reports/migration-report.md; output/playwright/.
