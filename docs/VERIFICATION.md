# Real TMDb migration verification

Verified on 15 December 2026.

- Source inspection: 1,287,536 rows, 30 exact column names and three complete sample rows in `reports/tmdb-source-inspection.json`.
- Cleaning: 103,130 rows pass cumulative content/date/status/vote checks; 100,000 most-voted films retained. Counts and checksums are in `reports/preprocessing.json`.
- Index: 100,000 normalized 768-D BGE vectors; 287,733 BM25 terms. Build: 257.26 seconds on RTX 4070.
- Media audit: 100/100 direct poster paths, 86/100 provider watch pages, zero provider errors. Movie identity uses CSV TMDb IDs without title search.
- Live Qwen queries: Tom Hanks drama has 42 exact rows; Tom Holland excluding Spider-Man has 40. Both return 10 displayed poster URLs and zero missing-entity notices.
- Exclusion regression: Peter's To-Do List is a Spider-Man short ([MUBI](https://mubi.com/en/us/films/peter-s-to-do-list)). The filter now recognizes Peter Parker / Spider-Verse aliases. Both affected benchmark prompts were rerun across all five methods. Original evidence remains in `reports/tmdb-pre-franchise-fix/`. Final held-out results include this functional fix and are regression validation, not an untouched test-set claim.
- Evaluation: 450 saved responses, 250 Dev and 200 Held-out. All metrics independently recomputed from catalog labels, saved IDs and FAISS vectors. Final Qwen fallback count is 0/50 Dev and 0/40 Held-out. Archived baseline causes: 20 flat-score rejections and two HTTP 500 CUDA out-of-memory errors; zero timeout, invalid_json or missing_ids failures. Mean ranking latency is 2.464s Dev and 2.820s Held-out. Held-out P@10 remains 0.9825; NDCG@10 improves from 0.86575 Hybrid to 0.87398 Qwen. Exact evidence: `reports/qwen-optimization.json`.
- Tests: 46 passed, no skips, including real Compact and Frozen launcher start/stop checks. The PowerShell 7 date-deserialization stop branch also passed an actual port-release assertion.
- Additional post-suite filter-cache regression run: 11 passed, including startup cache reuse and unchanged exclusion masks.
- Frontend production build and Python lint passed.
- Final localhost browser check: 40 exact rows, all ten poster images loaded, ten provider links, no indirect Spider-Man short, all 15 then-current evaluation images loaded (prior UI migration check), and no horizontal page overflow. Evidence: `reports/ui-verification.json`.
- Documentation: exactly four PDF pages; content, footer and credential checks passed. All four rendered pages were visually inspected. Page layout checks found no overflow or footer overlap.
- Presentation: 12 updated slides, all rendered and visually inspected. Geometry checks include negative-position clipping and footer clearance. Speaker notes cite current reports.
- Figures: all 16 active PNGs regenerated from the real catalog and current measurements. Historical synthetic figures remain archived.

The dataset is a local snapshot with manual refresh. Relevance labels are metadata judgments, not human preference judgments. The source has no subscription-platform field. Provider availability varies by region and cache age.
