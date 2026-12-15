# Ranking upgrade comparison

All values are averages over the same 50 development prompts. The catalog and relevance rules are unchanged. The embedding model, profiles, diversity selection, and Qwen scoring changed together. This comparison does not isolate their individual effects.

| Method | P@10 before | P@10 after | NDCG@10 before | NDCG@10 after | Raw Recall@10 before | Raw Recall@10 after | Retrieval Recall@50 | Retrieval Recall@100 | Capped oracle Recall@10 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Popularity | 75.0% | 78.6% | 0.565 | 0.731 | 5.67% | 5.72% | 18.43% | 24.51% | 16.00% |
| TF-IDF | 35.4% | 35.0% | 0.214 | 0.210 | 1.63% | 1.60% | 8.28% | 16.95% | 1.20% |
| Dense | 44.0% | 48.2% | 0.247 | 0.287 | 1.50% | 1.94% | 8.83% | 17.94% | 2.24% |
| Hybrid | 85.6% | 88.8% | 0.737 | 0.750 | 5.29% | 5.54% | 18.11% | 24.06% | 13.92% |
| Qwen | 60.8% | 91.4% | 0.431 | 0.766 | 2.60% | 5.51% | 18.22% | 24.31% | 13.76% |

## Recall definitions

Raw recall retains all relevant movie IDs in the denominator. Broad queries can have thousands of relevant records, so low raw recall at ten is expected. Retrieval recall measures the first 50 or 100 retrieved IDs before Qwen, with the same full denominator. Distinct titles still limit the retrieval list to at most 225 titles.

Capped oracle recall uses a fixed set of at most 25 relevant IDs selected by relevance grade, then rating, votes and movie ID. The set is independent of retrieved results. Numerator and denominator both refer to that same set. It measures recovery of these particular oracle IDs and is not interchangeable with full-catalog recall. Previous runs lack retrieval IDs, so historical Recall@50 and Recall@100 are unavailable.

## Implementation

BGE-base-en-v1.5 encodes natural-language movie profiles. Queries include the published BGE search prefix. All 100,000 profiles remain indexed. MMR uses lambda 0.94 and preserves the initial three titles. Bayesian rating, log votes and top_100_prob contribute to quality scoring and break equal fusion scores.

Qwen scores explicit movie IDs from 0 to 10. Final ranking blends min-max normalized Hybrid scores with Qwen score / 10, at weights 0.70 and 0.30. Filtered queries use weights 0.90 and 0.10. Missing or duplicated scores retain their Hybrid slots. JSON calls disable thinking and reject token-limit completion, with fallbacks recorded in logs. A context of 8,192 and a 1,000-token output budget accommodate candidate metadata.

The benchmark uses synthetic metadata judgments and the existing development prompts. It does not establish viewer satisfaction or unseen-query performance.

The Popularity row also changed because retrieval now collects 100 distinct titles and equal scores use the quality prior as a tie-breaker. This is a pipeline comparison rather than a frozen-baseline ablation. All final Qwen queries completed with two valid calls and no retries or fallback. Average Qwen latency increased from 3.10 to 8.04 seconds because the response now carries explicit candidate IDs and numerical scores.

Validation completed with 23 passing tests and the seven-slide navigation check.
The final Playwright browser check also passed with the real Qwen model. It verified ten qualifying results from 99 matching records, all 18 spotlight posters, mobile layout, dialog interactions, logs and charts. The first live search after startup took 16.47 seconds and used no fallback.
