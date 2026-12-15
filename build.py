"""Prepare real TMDb movies and build BM25 + normalized BGE/FAISS indexes."""

import hashlib
from datetime import date
import json
from pathlib import Path

import faiss
import numpy as np
import pandas as pd
from scipy.sparse import save_npz
from sklearn.feature_extraction.text import CountVectorizer

DATA = Path("data")
SOURCE = DATA / "alanvourchtmdb-movies-daily-updates/TMDB_all_movies.csv"
CSV = DATA / "movies_clean.csv"
MODEL = "BAAI/bge-base-en-v1.5"
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "
LIMIT = 100000
LANGUAGES = {
    "en": "English",
    "fr": "French",
    "ja": "Japanese",
    "ko": "Korean",
    "hi": "Hindi",
    "es": "Spanish",
    "zh": "Mandarin",
    "it": "Italian",
    "de": "German",
    "ar": "Arabic",
    "ru": "Russian",
    "pt": "Portuguese",
    "fi": "Finnish",
    "sv": "Swedish",
    "da": "Danish",
    "no": "Norwegian",
    "tr": "Turkish",
    "ta": "Tamil",
    "te": "Telugu",
    "ml": "Malayalam",
    "bn": "Bengali",
    "pl": "Polish",
    "nl": "Dutch",
    "th": "Thai",
    "id": "Indonesian",
    "fa": "Persian",
    "he": "Hebrew",
    "cn": "Cantonese",
}


def prepare():
    if not SOURCE.exists():
        raise FileNotFoundError(f"Place the Kaggle TMDB_all_movies.csv at {SOURCE}")
    as_of = date.today().isoformat()
    counts = dict(
        source_rows=0,
        nonempty_title=0,
        nonempty_overview=0,
        valid_poster=0,
        valid_date=0,
        released=0,
        votes_at_least_10=0,
    )
    chunks = []
    for chunk in pd.read_csv(
        SOURCE, dtype=str, keep_default_na=False, chunksize=100000
    ):
        counts["source_rows"] += len(chunk)
        mask = pd.Series(True, index=chunk.index)
        for label, valid in [
            ("nonempty_title", chunk.title.str.strip().ne("")),
            ("nonempty_overview", chunk.overview.str.strip().ne("")),
            ("valid_poster", chunk.poster_path.str.fullmatch(r"/[A-Za-z0-9_.-]+")),
            ("valid_date", pd.to_datetime(chunk.release_date, errors="coerce").notna()),
            ("released", chunk.status.eq("Released") & chunk.release_date.le(as_of)),
            (
                "votes_at_least_10",
                pd.to_numeric(chunk.vote_count, errors="coerce").ge(10),
            ),
        ]:
            mask &= valid
            counts[label] += int(mask.sum())
        chunks.append(chunk.loc[mask].copy())
    raw = pd.concat(chunks, ignore_index=True)
    raw["id"] = pd.to_numeric(raw.id, errors="coerce")
    raw = raw[raw.id.gt(0)].drop_duplicates("id")
    counts["unique_valid_ids"] = len(raw)
    raw["vote_count"] = pd.to_numeric(raw.vote_count)
    raw = raw.sort_values(
        ["vote_count", "id"], ascending=[False, True], kind="stable"
    ).head(LIMIT)
    d = raw.copy()
    d["movie_id"] = raw.id.astype("int64")
    d["tmdb_id"] = d.movie_id
    d["release_year"] = raw.release_date.str[:4].astype(int)
    d["decade"] = d.release_year // 10 * 10
    d["cast"] = raw.cast.str.replace(", ", "|", regex=False)
    d["director"] = raw.director.str.replace(", ", "|", regex=False)
    d["genre"] = raw.genres.str.replace(", ", "|", regex=False).str.replace(
        "Science Fiction", "Sci-Fi", regex=False
    )
    d["keywords"] = raw.keywords
    d["subgenre"] = raw.keywords.str.split("|").str[:4].str.join("|")
    d["country"] = (
        raw.production_countries.str.replace(", ", "|", regex=False)
        .str.replace("United States", "USA", regex=False)
        .str.replace("United Kingdom", "UK", regex=False)
    )
    d["language"] = raw.original_language.map(LANGUAGES).fillna(raw.original_language)
    for dest, src in [
        ("rating", "vote_average"),
        ("votes", "vote_count"),
        ("runtime_min", "runtime"),
        ("popularity_score", "popularity"),
        ("imdb_rating", "imdb_rating"),
        ("imdb_votes", "imdb_votes"),
    ]:
        d[dest] = pd.to_numeric(raw[src], errors="coerce").fillna(0)
    d["rating_source"] = "TMDb"
    d["lead_actor"] = d.cast.str.split("|").str[0].fillna("")
    d["lead_actress"] = (
        d.cast.str.split("|").str[1].fillna("")
    )  # Legacy UI aliases: first two cast members, no gender inference.
    d["streaming_platform"] = ""  # Provider availability is fetched live by TMDb ID.
    keep = [
        "movie_id",
        "tmdb_id",
        "title",
        "original_title",
        "release_date",
        "release_year",
        "decade",
        "cast",
        "director",
        "genre",
        "keywords",
        "subgenre",
        "overview",
        "rating",
        "rating_source",
        "vote_average",
        "votes",
        "imdb_rating",
        "imdb_votes",
        "runtime_min",
        "country",
        "production_countries",
        "language",
        "original_language",
        "poster_path",
        "popularity_score",
        "lead_actor",
        "lead_actress",
        "streaming_platform",
    ]
    d = d[keep].sort_values("movie_id").reset_index(drop=True)
    d.to_csv(CSV, index=False)
    counts["retained"] = len(d)
    counts["cap"] = LIMIT
    counts["minimum_votes"] = 10
    counts["as_of"] = as_of
    counts["source_sha256"] = (
        hashlib.file_digest(SOURCE.open("rb"), "sha256").hexdigest()
        if hasattr(hashlib, "file_digest")
        else hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    )
    counts["clean_sha256"] = hashlib.sha256(CSV.read_bytes()).hexdigest()
    counts["stage_counts_are_cumulative"] = True
    Path("reports").mkdir(exist_ok=True)
    Path("reports/preprocessing.json").write_text(
        json.dumps(counts, indent=2), encoding="utf8"
    )
    print(json.dumps(counts, indent=2), flush=True)
    return d


def catalog():
    if not CSV.exists():
        return prepare()
    d = pd.read_csv(CSV, keep_default_na=False)
    if not d.movie_id.is_unique or (d.votes < 10).any() or d.poster_path.eq("").any():
        raise ValueError("Invalid prepared catalog; run build.py --prepare")
    return d


def profiles(df):
    return df.apply(
        lambda m: f"{m.title} ({m.release_year}). Genres: {m.genre}. Keywords: {m.keywords}. "
        f"Directed by {m.director}. Cast: {'|'.join(m.cast.split('|')[:15])}. "
        f"Overview: {m.overview} Language: {m.language}. Country: {m.country}.",
        axis=1,
    )


def encoder(device):
    from sentence_transformers import SentenceTransformer

    local = DATA / "bge-encoder"
    return SentenceTransformer(
        str(local.resolve()) if (local / "model.safetensors").exists() else MODEL,
        device=device,
    )


def bm25_matrix(counts, k1=1.5, b=0.75):
    x = counts.astype(np.float32).tocsr()
    lengths = np.asarray(x.sum(axis=1)).ravel()
    frequencies = np.bincount(x.indices, minlength=x.shape[1])
    idf = np.log1p((x.shape[0] - frequencies + 0.5) / (frequencies + 0.5))
    norms = k1 * (1 - b + b * lengths / max(float(lengths.mean()), 1))
    x.data = (
        x.data
        * (k1 + 1)
        / (x.data + np.repeat(norms, np.diff(x.indptr)))
        * idf[x.indices]
    )
    return x


def build():
    import torch
    import time

    start = time.perf_counter()
    df = prepare()
    texts = profiles(df).tolist()
    vec = CountVectorizer(dtype=np.float32)
    x = bm25_matrix(vec.fit_transform(texts))
    save_npz(DATA / "lexical.npz", x)
    (DATA / "lexical.json").write_text(
        json.dumps(vec.get_feature_names_out().tolist()), encoding="utf8"
    )
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = encoder(device)
    if device == "cuda":
        model.half()
    # A 512-token profile includes synopsis and credited people without exceeding BGE's context.
    model.max_seq_length = 512
    matrix = model.encode(
        texts,
        batch_size=32 if device == "cuda" else 16,
        normalize_embeddings=True,
        show_progress_bar=True,
    ).astype("float32")
    faiss.normalize_L2(matrix)
    index = faiss.IndexFlatIP(matrix.shape[1])
    index.add(matrix)
    assert index.ntotal == len(df) and np.isfinite(matrix).all()
    faiss.write_index(index, str(DATA / "movies.faiss"))
    info = dict(
        rows=len(df),
        dimension=index.d,
        tokens=x.shape[1],
        device=device,
        hardware=torch.cuda.get_device_name() if device == "cuda" else "CPU",
        model=MODEL,
        lexical="BM25",
        k1=1.5,
        b=0.75,
        profile_version=2,
        sha256=hashlib.sha256(CSV.read_bytes()).hexdigest(),
        build_seconds=round(time.perf_counter() - start, 2),
        source="alanvourch/tmdb-movies-daily-updates",
    )
    Path("reports/index.json").write_text(json.dumps(info, indent=2), encoding="utf8")
    print(json.dumps(info, indent=2), flush=True)


if __name__ == "__main__":
    import sys

    prepare() if "--prepare" in sys.argv else build()
