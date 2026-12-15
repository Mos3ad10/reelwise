"""Generate the four-page reference from the current catalog and measured results."""

import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def table(headers, rows):
    return (
        "<table><thead><tr>"
        + "".join("<th>" + html.escape(str(h)) + "</th>" for h in headers)
        + "</tr></thead><tbody>"
        + "".join(
            "<tr>"
            + "".join("<td>" + html.escape(str(v)) + "</td>" for v in row)
            + "</tr>"
            for row in rows
        )
        + "</tbody></table>"
    )


def build():
    pre = json.loads((ROOT / "reports/preprocessing.json").read_text())
    index = json.loads((ROOT / "reports/index.json").read_text())
    metrics = json.loads((ROOT / "reports/metrics.json").read_text())
    audit = json.loads((ROOT / "reports/audit.json").read_text())
    examples = json.loads((ROOT / "reports/query-verification.json").read_text())
    pages = []

    def add(title, body):
        pages.append(
            f'<section class="page"><h1>{title}</h1>{body}<footer>Reelwise · TMDb migration · 15 December 2026 <span>Page {len(pages) + 1} of 4</span></footer></section>'
        )

    add(
        "Real movie catalog and preprocessing",
        '<p class="sub">Source: alanvourch/tmdb-movies-daily-updates · Local snapshot, not a live daily sync</p>'
        "<p>The source CSV has <b>1,287,536 rows and 30 columns</b>. The application retains the 100,000 most-voted clean released films, with unique TMDb IDs. Cast credits cover every listed actor. No synthetic metadata enters the active catalog.</p>"
        + "<h2>Cumulative cleaning counts</h2>"
        + table(
            ["Stage", "Rows"],
            [
                (label, f"{pre[key]:,}")
                for label, key in [
                    ("Source rows", "source_rows"),
                    ("Non-empty title", "nonempty_title"),
                    ("Also non-empty overview", "nonempty_overview"),
                    ("Also valid poster path", "valid_poster"),
                    ("Also valid release date", "valid_date"),
                    ("Also Released, by 15 December 2026", "released"),
                    ("Also TMDb vote_count ≥ 10", "votes_at_least_10"),
                    ("Unique positive TMDb IDs", "unique_valid_ids"),
                    ("Retained, ordered by votes then ID", "retained"),
                ]
            ],
        )
        + "<h2>Column mapping and provenance</h2>"
        + table(
            ["CSV source", "Application representation"],
            [
                ("id", "movie_id and tmdb_id, identical integers"),
                ("title, original_title, overview", "Preserved as source text"),
                ("release_date", "ISO date, release_year and decade"),
                (
                    "cast, director",
                    "Comma-separated source credits become pipe-separated names",
                ),
                (
                    "genres",
                    "genre memberships, Science Fiction canonicalized to Sci-Fi",
                ),
                (
                    "keywords",
                    "Pipe-separated source terms, plus subgenre display excerpt",
                ),
                (
                    "vote_average, vote_count",
                    "rating (TMDb), votes for ranking and quality prior",
                ),
                (
                    "imdb_rating, imdb_votes",
                    "Separate source IMDb fields, never relabeled as TMDb",
                ),
                ("runtime", "runtime_min, zero means unknown"),
                (
                    "production_countries, original_language",
                    "country memberships, language name/code",
                ),
                ("poster_path", "Direct image.tmdb.org/t/p/w500 path"),
                ("popularity", "popularity_score, no fabricated quality/award flags"),
            ],
        )
        + "<p><b>Missing fields:</b> empty optional credits and keywords remain empty. IMDb nulls map to zero and never drive ranking. Unknown runtime cannot satisfy runtime filters. The source has no platform column. Watch availability comes from TMDb providers, not inferred subscription labels.</p>"
        + "<p>Evidence: reports/tmdb-source-inspection.json, preprocessing.json and index.json. The cleaned CSV SHA-256 is <code>"
        + pre["clean_sha256"]
        + "</code>.</p>",
    )
    add(
        "Retrieval, intent and real artwork",
        "<h2>Offline index</h2><p>build.py creates a profile from title/year, genres, keywords, director, the first 15 cast credits and the full overview, followed by language/country. BGE truncates at 512 tokens. Full source cast remains available to hard filters and the UI. BAAI/bge-base-en-v1.5 creates normalized 768-dimensional vectors. FAISS IndexFlatIP searches cosine similarity exactly. Only queries receive the BGE retrieval instruction prefix.</p>"
        + f"<p>The rebuilt index has <b>{index['rows']:,} vectors</b> and <b>{index['tokens']:,} lexical terms</b>. Build time: {index['build_seconds']:.1f} seconds on {index['hardware']}. CountVectorizer tokenization supplies term counts to BM25.</p>"
        + '<div class="eq">BM25(t,d) = IDF(t) · tf(t,d)(k₁+1) / [tf(t,d)+k₁(1−b+b·|d|/avgdl)]<br>IDF(t) = ln[1 + (N−df(t)+0.5)/(df(t)+0.5)], k₁=1.5, b=0.75</div>'
        + "<p>The quality prior is .80 × Bayesian rating/10 + .15 × log(1+votes)/log(1+max votes) + .05 × popularity/max popularity. Bayesian rating blends the film rating with the catalog mean using m = the 75th percentile vote count.</p><h2>Request pipeline</h2>"
        + table(
            ["Stage", "Behavior"],
            [
                (
                    "Intent",
                    "Server startup prepares the exclusion text cache. Literal parsing plus local Qwen 3 8B. Fields include cast, directors, titles, keywords, genres, years, runtime, minimum rating, country/language and exclusions. Explicit constraints override model inference. Compact parses explicit entities, filters and simple topic requests without an intent-model call.",
                ),
                (
                    "Hard checks",
                    "Exact member matching over full cast, multiple directors, countries and genres. Exclusions inspect normalized title, original title, overview, keywords and credits. Every retrieval method obeys negatives, including fallback groups.",
                ),
                (
                    "Retrieval",
                    "BM25, BGE cosine and real rating/votes/popularity priors combine through weighted reciprocal rank fusion. Metadata weights: .22/.23/.55. Otherwise .43/.42/.15. RRF denominator: 60 + rank, equal values share ranks.",
                ),
                (
                    "Candidate selection",
                    "Process groups by number of positive constraints missed. Never relax exclusions. Diversify distinct titles using .94 normalized relevance minus .06 maximum cosine similarity after the first three slots. Retrieve 100 and retain 25.",
                ),
                (
                    "Qwen scoring",
                    "Score the top 12 candidates once. Overview snippets are at most 120 characters; full index/UI overviews stay intact. Ollama uses think=false, format=json, 4096 context and a 120-second client timeout. Twelve named slots carry integer 0–100 scores (equivalent to 0–10 at one decimal). Reject flat, incomplete or invalid output with an exact logged cause; no corrective retry.",
                ),
                (
                    "Final ranking",
                    "Preserve the pre-rerank selected ten IDs. Reorder only these films with .80 × minmax(Hybrid) + .20 × minmax(Qwen). This preserves P@10 membership while allowing better graded ordering. Inferred keywords/exclusions cannot become unrequested hard filters. A single exact candidate needs no scoring call.",
                ),
                (
                    "Artwork and providers",
                    "CSV poster_path supplies artwork without search HTTP calls. TMDb ID supplies movie page and /movie/{id}/watch/providers. SQLite caches provider responses for 14 days, including valid empty availability. Prefer EG, then US, then another available region.",
                ),
                (
                    "Audit/UI",
                    "JSONL records intent, exact counts, notices, raw model responses, selected scores, poster counts and timings. Missing catalog entities show a visible banner. Poster availability survives provider failures.",
                ),
            ],
        )
        + f"<p><b>Media audit:</b> {audit['poster']}/{audit['sample']} sampled records have direct posters and TMDb pages. {audit['provider']}/{audit['sample']} have a provider watch page. HTTP errors: {audit['error']}. TMDb latency measures lookup duration separately from remaining wait.</p>",
    )
    rows = []
    for split, label in [("dev", "Dev (50)"), ("test", "Held-out (40)")]:
        for method, row in metrics["splits"][split].items():
            rows.append(
                [
                    label,
                    method,
                    f"{row['P@10']:.3f}",
                    f"{row['NDCG@10']:.3f}",
                    f"{row['Recall@10']:.4f}",
                    f"{row['Constraint rate']:.3f}",
                    f"{row['Mean ms']:.0f}",
                    f"{row['Fallback rate']:.1%}",
                ]
            )
    add(
        "Development and held-out evaluation",
        '<p class="sub">450 measured responses · 50 Dev and 40 Held-out prompts · five retrieval methods</p>'
        "<p>benchmarks.py fixes prompt text and independent metadata labels before evaluation. The splits use different prompts and include real people, named titles and negative constraints. Every method uses the same filter implementation. Both methods retain explicit constraints. Inferred themes remain soft. All matching rows count as relevant. Relevance grade is 2 for TMDb rating ≥7.5, otherwise 1. These are reproducible metadata judgments, not human preference labels.</p>"
        + table(
            [
                "Split",
                "Method",
                "P@10",
                "NDCG@10",
                "Recall@10",
                "Constraint",
                "Mean ms",
                "Fallback",
            ],
            rows,
        )
        + "<p><b>Fallback diagnosis:</b> the previous 90 requests contained 20 flat-score rejections and two HTTP 500 CUDA out-of-memory errors. There were no timeouts, invalid JSON or missing IDs. Shorter prompts, named slots, single-line JSON and a smaller context replace the expensive retry path. Exact before/after causes and target gates are in reports/qwen-optimization.json.</p>"
        + "<h2>Metric definitions and protocol</h2><p><b>P@k:</b> relevant results divided by k. <b>Recall@k:</b> relevant results divided by the entire relevant catalog set. <b>NDCG@10:</b> linear relevance grades discounted by log₂(rank+1), normalized by the best ten grades. <b>MRR:</b> reciprocal first relevant rank. <b>ILD:</b> mean pairwise cosine distance. <b>Coverage:</b> distinct selected IDs divided by catalog size. <b>Constraint rate:</b> fraction satisfying the independent oracle.</p>"
        + "<p>The capped oracle contains the best 25 relevant catalog IDs ordered by grade, rating, votes and ID. Its recall denominator is the capped set size. Maximum Recall@10 = min(10, relevant count) / relevant count. Small recall can reflect a large relevant set.</p>"
        + "<p>Evaluation warms the embedding encoder. Provider HTTP enrichment is disabled to isolate ranking time. All Qwen failures and Hybrid fallbacks remain in the results. Ranking uses a single call with no flat-score retries. Separate live queries verify direct artwork and providers. Historical synthetic measurements are archived and do not mix with current results.</p>"
        + '<div class="plots"><img src="../reports/figures/heldout.png"><img src="../reports/figures/recall-clarity.png"></div>'
        + "<p>Evidence: reports/benchmark-prompts.json, runs.jsonl, metrics.json and figures/*.png. After UI review identified an indirectly titled Spider-Man short, the two affected prompts were rerun across all methods with a Peter Parker franchise exclusion. Final held-out results include this functional regression fix.</p>",
    )
    ex = []
    for r in examples:
        ex.append(
            [
                r["prompt"],
                r["strict"],
                r["displayed_poster_hits"],
                r["hits"],
                r["notice"] or "None",
            ]
        )
    add(
        "Verification, file map and operation",
        "<h2>Live query checks</h2>"
        + table(["Prompt", "Exact", "Posters shown", "TMDb candidates", "Notice"], ex)
        + "<p>Provider availability can vary by region and time. Direct poster paths establish identity from the snapshot, but a remote image may later disappear. The catalog excludes low-vote films and may omit valid rare or new titles. Missing people/titles produce explicit notices instead of pretending fallback results are exact.</p>"
        + "<h2>Active project files</h2>"
        + table(
            ["File", "Purpose"],
            [
                (
                    "build.py; data/movies_clean.csv",
                    "Chunked source cleaning, schema mapping, BGE encoding and BM25 construction",
                ),
                (
                    "engine.py; intent.py",
                    "Full entity checks, RRF/MMR retrieval, local parsing/scoring and degradation logs",
                ),
                (
                    "media.py; featured.py",
                    "Direct CSV artwork, ID-based provider cache and discovery cards",
                ),
                (
                    "app.py; server.py; launch.ps1",
                    "FastAPI routes, localhost serving and launcher lifecycle",
                ),
                (
                    "web/src.jsx; style.css; web/smoke.mjs",
                    "React UI, visible notices and browser regression checks",
                ),
                (
                    "benchmarks.py; evaluate.py",
                    "Fixed Dev/Held-out labels and all five-method evaluation",
                ),
                (
                    "charts.py; migration_report.py",
                    "Source distributions and evaluation PNGs from current measurements",
                ),
                (
                    "verify_queries.py; verify_evaluation.py; tests/",
                    "Live model/media evidence, metric recomputation and automated regressions",
                ),
                (
                    "docs/build_documentation.py; web/export-docs.mjs",
                    "Four-page HTML reference and browser PDF export",
                ),
                (
                    "deck.py; presentation/",
                    "Updated local HTML slides and sourced speaker notes",
                ),
                (
                    "reports/synthetic-archive/; reports/polish/",
                    "Historical synthetic evidence only; excluded from current evaluation",
                ),
            ],
        )
        + "<h2>Reproduce and run</h2><pre>python build.py\npython media.py\npython featured.py\npython evaluate.py  # --resume for an interrupted run\npython charts.py\npython migration_report.py\npython verify_queries.py\npython docs/build_documentation.py\nnode web/export-docs.mjs\npython deck.py\npython -m pytest tests -q\nnpm --prefix web run build\n./launch.ps1 -Action Start -NoBrowser\nnode web/smoke.mjs --qwen</pre>"
        + "<p>Use the configured reco-gpu Python environment. Ollama must serve qwen3:8b. The .env file supports TMDB_API_KEY or TMDB_ACCESS_TOKEN and local inference settings. Credential values never enter reports. Old upgrade/finalize/polish scripts describe historical synthetic experiments and must not publish over the current real-data measurements.</p>"
        + '<p>Source: <a href="https://www.kaggle.com/datasets/alanvourch/tmdb-movies-daily-updates">Kaggle snapshot</a>. This product uses the TMDb API but is not endorsed or certified by TMDb. Streaming availability data is supplied through TMDb/JustWatch.</p>',
    )
    css = """@page{size:A4;margin:12mm}*{box-sizing:border-box}body{margin:0;width:186mm;color:#172b43;font:9pt/1.26 Arial,sans-serif}.page{height:272mm;position:relative;break-after:page;padding-bottom:10mm}.page:last-child{break-after:auto}h1{font-size:19pt;margin:0 0 3mm;color:#173957}h2{font-size:11pt;margin:4mm 0 2mm;color:#173957}.sub{color:#526479}p{margin:2mm 0}table{width:100%;border-collapse:collapse;font-size:8pt;margin:2mm 0}td,th{border:1px solid #bbc8d4;padding:1.4mm;vertical-align:top;text-align:left}th{background:#e9eff5}code{font-size:7pt;overflow-wrap:anywhere}footer{position:absolute;bottom:0;left:0;right:0;border-top:1px solid #b9c5d1;padding-top:2mm;font-size:8pt;color:#526479}footer span{float:right}.eq,pre{background:#edf2f7;padding:3mm;font:8pt/1.3 Consolas,monospace;white-space:pre-wrap}.plots{display:flex;gap:2mm}.plots img{width:49%;object-fit:contain}a{color:#245c8a}"""
    (ROOT / "docs/PROJECT_DOCUMENTATION.html").write_text(
        '<!doctype html><html lang="en"><meta charset="utf-8"><title>Reelwise technical documentation</title><style>'
        + css
        + "</style><body>"
        + "".join(pages)
        + "</body></html>",
        encoding="utf8",
    )
    print("Generated four-page documentation HTML")


if __name__ == "__main__":
    build()
