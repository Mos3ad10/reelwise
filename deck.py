"""Refresh the existing local presentation with current real-data measurements."""

import base64
import html
import json
from pathlib import Path


def image(path):
    return "data:image/png;base64," + base64.b64encode(Path(path).read_bytes()).decode()


def chart(name, alt):
    return f'<img src="{image("reports/figures/" + name + ".png")}" alt="{html.escape(alt)}">'


def build():
    pre = json.loads(Path("reports/preprocessing.json").read_text())
    audit = json.loads(Path("reports/audit.json").read_text())
    runs = json.loads(Path("reports/query-verification.json").read_text())
    index = json.loads(Path("reports/index.json").read_text())
    slides = []
    notes = []

    def add(title, body, cues, sources):
        number = len(slides) + 1
        slides.append(f'<section id="s{number}"><h1>{title}</h1>{body}</section>')
        notes.append(
            f"## {number}. {title}\n\n" + cues + "\n\nSources: " + sources + "\n"
        )

    add(
        "Reelwise",
        "<p>Discover real movies<br>with local Qwen 3 8B</p>",
        "This update replaces the synthetic catalog with real TMDb metadata. The existing cinema background is an illustration. Local movie profiles and model inference stay on this machine. Date: 15 December 2026.",
        "reports/index.json. Kaggle: https://www.kaggle.com/datasets/alanvourch/tmdb-movies-daily-updates. Cover: existing AI-generated cinema artwork.",
    )
    add(
        "100,000 real films replace synthetic records",
        '<div class="split">'
        + chart("genre", "Genre memberships in the real TMDb catalog")
        + "<div><strong>1,287,536</strong><p>source rows</p><strong>100,000</strong><p>clean movies retained by vote count</p></div></div>",
        "The source snapshot has 30 columns. The retained catalog has 90,040 distinct titles and unique TMDb IDs. Films with the same title remain separate records. Source counts describe this local snapshot, not today’s online Kaggle release.",
        "reports/tmdb-source-inspection.json, preprocessing.json, audit.json.",
    )
    add(
        "Filtering removes empty and zero-vote noise",
        "<table><tr><th>Cumulative condition</th><th>Rows</th></tr>"
        + "".join(
            f"<tr><td>{label}</td><td>{pre[key]:,}</td></tr>"
            for label, key in [
                ("Title and overview", "nonempty_overview"),
                ("Valid poster path", "valid_poster"),
                ("Valid release date", "valid_date"),
                ("Released by 15 December 2026", "released"),
                ("At least ten TMDb votes", "votes_at_least_10"),
                ("Most-voted retained subset", "retained"),
            ]
        )
        + "</table>",
        "Every count is cumulative. All 103,130 qualifying records have unique positive IDs. The cap removes 3,130 qualifying low-vote records. Optional keywords and credits can remain empty. Original IMDb fields remain separate from displayed TMDb ratings.",
        "build.py prepare(); reports/preprocessing.json.",
    )
    add(
        "BM25 and BGE search real movie profiles",
        "<ol><li><b>Prepare</b><span>Real overview, keywords, cast, director and genres</span></li><li><b>Retrieve</b><span>BM25 and normalized BGE cosine similarity in FAISS</span></li><li><b>Combine</b><span>Reciprocal rank fusion, real quality priors and diversity</span></li><li><b>Rerank</b><span>Qwen scores 12 candidates with 120-character snippets</span></li></ol>",
        f"BM25 uses k1=1.5 and b=.75 with {index['tokens']:,} terms. BGE-base-en-v1.5 uses 768-dimensional normalized vectors and a 512-token context. Profiles include the first 15 cast credits and full overview before context truncation. Hard filters check all credits. Build took {index['build_seconds']:.1f} seconds on {index['hardware']}.",
        "build.py; engine.py; reports/index.json.",
    )
    add(
        "Names and exclusions remain explicit",
        "<blockquote>Show me films starring Tom Holland, excluding Spider-Man films</blockquote><p>Match the full cast list. Preserve the actor role. Keep exclusions mandatory during fallback.</p>",
        "The parser must distinguish the actor request from a director with the same name. Literal matches require role context and full name boundaries. Exclusion checks include title, overview, keywords and credits. Name-only CSV credits still cannot resolve every homonym. Missing catalog entities produce a visible notice.",
        "intent.py; engine.py checks(); tests/test_real_catalog.py; reports/query-verification.json.",
    )
    holland = next(r for r in runs if "Tom Holland" in r["prompt"])
    add(
        "The Tom Holland query now finds real matches",
        f'<div class="split"><div><strong>{holland["strict"]}</strong><p>exact qualifying records</p><strong>{holland["displayed_poster_hits"]}/10</strong><p>displayed posters</p></div><div><p>'
        + html.escape(", ".join(holland["titles"][:5]))
        + "</p><p>Every displayed film uses its CSV TMDb ID.</p></div></div>",
        "This is a live Qwen request with provider enrichment enabled. Check raw intent, exclusions, model scores and source cast in the saved JSON. The poster count measures returned paths and browser checks verify remote loading separately. If fewer than ten exact films remain after broad exclusions, the UI marks relaxed picks.",
        "reports/query-verification.json; logs/requests.jsonl.",
    )
    add(
        "Poster identity no longer depends on title search",
        f'<div class="split"><div><strong>{audit["poster"]}/{audit["sample"]}</strong><p>sampled records have direct posters</p><strong>{audit["provider"]}/{audit["sample"]}</strong><p>have a provider watch page</p></div><div><p>CSV poster_path supplies the artwork URL.</p><p>CSV TMDb ID supplies the movie page and provider endpoint.</p><p>SQLite caches regional availability for 14 days.</p></div></div>',
        "There were zero provider HTTP errors in the 100-record fixed random sample. The audit counts direct poster paths, not an independent remote image fetch for every sampled film. Region preference is EG, US, then another available region. Provider availability can change. Posters remain available when provider calls fail or credentials are absent.",
        "media.py; reports/audit.json; tests/test_real_catalog.py.",
    )
    add(
        "Dev and held-out evaluation use fixed labels",
        "<p><strong>450</strong> measured responses</p><p>50 Dev prompts and 40 different held-out prompts across Popularity, BM25, Dense, Hybrid and Qwen.</p><p>Metadata labels cover real people, named titles, genres and exclusions. TMDb ratings supply relevance grades.</p>",
        "The prompt set stays fixed. After UI review found an indirectly titled Spider-Man short, the two affected prompts were rerun across every method with a Peter Parker franchise exclusion. Final held-out figures include this functional regression fix. All methods share explicit filters. Qwen cannot invent additional hard constraints. Fusion preserves Hybrid’s selected ten and changes only their order with 80% normalized Hybrid and 20% normalized Qwen scores. Matching metadata rows receive grade 1, or grade 2 when rating is at least 7.5. Labels do not measure subjective viewer satisfaction. Provider HTTP calls are disabled during ranking benchmarks. Live verification measures enrichment separately. Failed model calls and fallback runs remain in measurements.",
        "benchmarks.py; reports/benchmark-prompts.json; evaluate.py; reports/runs.jsonl.",
    )
    add(
        "Compare quality on the two prompt sets",
        chart("heldout", "Dev and held-out ranking quality and constraint compliance"),
        "Read P@10, NDCG@10 and independent constraint compliance together. Small result sets can require labeled relaxation. These measurements compare current methods on real metadata. Historical synthetic results use different data and labels and cannot establish a direct before/after ranking gain.",
        "reports/metrics.json; reports/migration-report.md; reports/figures/heldout.png.",
    )
    add(
        "Compact scoring removes the retry loop",
        chart("qwen-optimization", "Qwen fallback counts and latency before and after"),
        "Previous fallbacks: 20 flat scores and two CUDA OOM HTTP 500 errors, not timeouts or malformed JSON. Compact scores 12 named slots once, with 120-character overview snippets, think=false, format=json and a 4096-token context. Full overviews remain in retrieval and the UI. Transport scores are integers 0–100, normalized for fusion. Explicit intent parsing skips unnecessary model calls. Timings include parsing and retrieval, with network enrichment disabled.",
        "reports/metrics.json; reports/runs.jsonl; reports/figures/qwen-optimization.png; reports/qwen-optimization.json.",
    )
    add(
        "Recall depends on the number of relevant films",
        chart("recall-clarity", "Recall@10 compared with its theoretical maximum"),
        "Recall uses the entire independently relevant catalog set as denominator. A broad genre can contain thousands of relevant films. Even ten correct recommendations then produce low recall. Maximum Recall@10 equals min(10,relevant count) divided by relevant count. Neither metric should be substituted with precision.",
        "evaluate.py score(); reports/metrics.json; reports/figures/recall-clarity.png.",
    )
    add(
        "Run the demo and inspect its evidence",
        "<p>Open <code>Start_Movie_Recommender.bat</code> and visit <code>localhost:8000</code>.</p><p>Try the Tom Holland request, open a film, and inspect its TMDb watch link. Evaluation and Live logs show measured results.</p><p>The four-page technical reference documents preprocessing, equations, validation and reproducible commands.</p>",
        "This is a local snapshot, not an automatic daily sync. Newly released or low-vote titles can be excluded. The dataset lacks subscription-platform fields. Watch availability is regional and time-dependent. No human preference study or user-history personalization is included. TMDb API attribution: this product is not endorsed or certified by TMDb. Availability through TMDb/JustWatch.",
        "README.md; docs/PROJECT_DOCUMENTATION.pdf; reports/migration-report.md; output/playwright/.",
    )
    root = Path("presentation")
    template = (root / "template.html").read_text(encoding="utf8")
    (root / "index.html").write_text(
        template.replace("CINEMA_IMAGE", image("web/public/cinema.png")).replace(
            "SLIDE_CONTENT", "".join(slides)
        ),
        encoding="utf8",
    )
    (root / "slides.md").write_text(
        "# Reelwise speaker notes\n\n" + "\n".join(notes), encoding="utf8"
    )
    print(f"Updated {len(slides)} slides")


if __name__ == "__main__":
    build()
