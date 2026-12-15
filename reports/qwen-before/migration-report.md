# Real TMDb migration measurements

Fixed metadata labels, graded 1/2 by TMDb rating >=7.5; not human preference judgments. Network enrichment disabled for ranking measurements; degraded runs retained.

## dev

| Method | P@10 | NDCG@10 | Constraints | Mean ms | Fallbacks |
|---|---:|---:|---:|---:|---:|
| Popularity | 0.898 | 0.841 | 0.898 | 688 | 0.0% |
| BM25 | 0.898 | 0.632 | 0.898 | 756 | 0.0% |
| Dense | 0.898 | 0.654 | 0.898 | 685 | 0.0% |
| Hybrid | 0.898 | 0.930 | 0.898 | 826 | 0.0% |
| Qwen | 0.898 | 0.932 | 0.898 | 9544 | 24.0% |

## test

| Method | P@10 | NDCG@10 | Constraints | Mean ms | Fallbacks |
|---|---:|---:|---:|---:|---:|
| Popularity | 0.812 | 0.681 | 0.812 | 673 | 0.0% |
| BM25 | 0.912 | 0.596 | 0.912 | 684 | 0.0% |
| Dense | 0.975 | 0.655 | 0.975 | 909 | 0.0% |
| Hybrid | 0.982 | 0.866 | 0.982 | 1007 | 0.0% |
| Qwen | 0.940 | 0.872 | 0.940 | 12468 | 25.0% |

Source and prompt hashes live in preprocessing.json, index.json and metrics.json. Historical synthetic results remain under synthetic-archive/ and polish/.
No human relevance judgments or personalization study were collected.

Affected Dev/Held-out prompts rerun across all five methods after a functional UI regression fix. Final held-out results are regression validation, not an untouched test-set claim.