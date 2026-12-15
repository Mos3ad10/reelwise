import hashlib
import json
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from threading import Lock
import faiss
import numpy as np
import torch
from scipy.sparse import load_npz
from sklearn.feature_extraction.text import CountVectorizer
from build import CSV, DATA, catalog, encoder, MODEL, QUERY_PREFIX
from intent import parse, rerank, blended_order
from media import log, lookup, search_url

torch.set_num_threads(4)
faiss.omp_set_num_threads(4)
pool = ThreadPoolExecutor(6)
write_lock = Lock()


def timed_lookup(movie):
    result = lookup(movie)
    return result, time.perf_counter()


def elapsed(start):
    return round(1000 * (time.perf_counter() - start), 2)


def prepare_filters(df):
    fields = [
        c
        for c in (
            "title",
            "original_title",
            "genre",
            "keywords",
            "overview",
            "cast",
            "subgenre",
            "lead_actor",
            "lead_actress",
            "director",
            "profile",
            "profile_text",
        )
        if c in df
    ]
    if "_filter_text" not in df.__dict__:
        text = df[fields[0]].astype(str)
        for field in fields[1:]:
            text = text + " " + df[field].astype(str)
        df.__dict__["_filter_text"] = text
        df.__dict__["_filter_normalized"] = text.str.casefold().str.replace(
            r"[\W_]+", "", regex=True
        )
    text = df.__dict__["_filter_text"]
    normalized = df.__dict__["_filter_normalized"]
    return text, normalized


def checks(df, intent):
    import re

    tests = {}

    def members(field, value):
        return (
            ("|" + df[field].str.casefold() + "|")
            .str.contains("|" + value.casefold() + "|", regex=False)
            .values
        )

    for key in ("country", "language", "streaming_platform"):
        value = getattr(intent, key)
        if value:
            tests[value] = members(key, value)
    for value in dict.fromkeys(intent.cast + ([intent.actor] if intent.actor else [])):
        if "cast" in df:
            tests["Cast " + value] = members("cast", value)
        else:
            tests["Cast " + value] = (
                df.lead_actor.eq(value) | df.lead_actress.eq(value)
            ).values
    for value in dict.fromkeys(
        intent.directors + ([intent.director] if intent.director else [])
    ):
        tests["Director " + value] = members("director", value)
    for value in intent.titles:
        tests["Title " + value] = df.title.str.casefold().eq(value.casefold()).values
    if (
        intent.keywords
        or intent.exclude_titles
        or intent.exclude_keywords
        or intent.exclude_genres
        or intent.exclude
    ):
        text, normalized = prepare_filters(df)
        for value in intent.keywords:
            tests["Keyword " + value] = text.str.contains(
                value, case=False, regex=False
            ).values
        for value in dict.fromkeys(
            intent.exclude_titles
            + intent.exclude_keywords
            + intent.exclude_genres
            + intent.exclude
        ):
            term = re.sub(r"[\W_]+", "", value.casefold())
            if term:
                aliases = (
                    [term, "peterparker", "spiderverse"]
                    if term == "spiderman"
                    else [term]
                )
                tests["No " + value] = ~normalized.str.contains(
                    "|".join(aliases), regex=True
                ).values
    for genre in intent.genres:
        tests[genre] = members("genre", genre)
    for key, col in [
        ("year", "release_year"),
        ("runtime", "runtime_min"),
        ("rating", "rating"),
    ]:
        for op in ("min", "max"):
            value = getattr(intent, key + "_" + op, None)
            if value is not None:
                tests[f"{key} {'>=' if op == 'min' else '<='} {value}"] = (
                    df[col].values >= value if op == "min" else df[col].values <= value
                )
                if key == "runtime":
                    tests[f"{key} {'>=' if op == 'min' else '<='} {value}"] &= (
                        df[col].values > 0
                    )
    if intent.min_rating is not None:
        tests["Minimum rating"] = df.rating.values >= intent.min_rating
    return tests


def fuse(scores, ids, metadata_only=False):
    total = np.zeros(len(ids))
    weights = (0.22, 0.23, 0.55) if metadata_only else (0.43, 0.42, 0.15)
    for weight, signal in zip(weights, scores):
        values = signal[ids]
        # Equal scores share rank so absent lexical matches do not favor CSV order.
        rank = len(ids) - np.searchsorted(np.sort(values), values, side="right") + 1
        total += weight / (60 + rank)
    return total


class Engine:
    def __init__(self):
        self.df = d = catalog()
        prepare_filters(d)
        info = json.loads(Path("reports/index.json").read_text())
        if info["model"] != MODEL:
            raise ValueError("Embedding model changed. Run build.py.")
        if info["sha256"] != hashlib.sha256(CSV.read_bytes()).hexdigest():
            raise ValueError("CSV changed. Run build.py again.")
        self.options = {
            key: sorted({v for values in d[key].str.split("|") for v in values if v})
            for key in ("language", "country", "director")
        }
        self.options["director"].sort(key=len, reverse=True)
        self.options["actor"] = sorted(
            {v for values in d.cast.str.split("|") for v in values if v},
            key=len,
            reverse=True,
        )
        self.options["streaming_platform"] = []
        self.index = faiss.read_index(str(DATA / "movies.faiss"))
        self.x = load_npz(DATA / "lexical.npz")
        assert self.index.ntotal == len(d) == self.x.shape[0]
        if info.get("lexical") != "BM25":
            raise ValueError("Rebuild the BM25 index with build.py")
        words = json.loads((DATA / "lexical.json").read_text(encoding="utf8"))
        self.vectorizer = CountVectorizer(
            vocabulary=words, binary=True, dtype=np.float32
        )
        self.model = encoder("cpu")
        v = d.votes
        m = v.quantile(0.75)
        weighted = (v * d.rating + m * d.rating.mean()) / (v + m)
        self.quality = (
            0.80 * weighted / 10
            + 0.15 * np.log1p(v) / np.log1p(v.max())
            + 0.05 * d.popularity_score / max(d.popularity_score.max(), 1)
        ).values
        self.pop = d.popularity_score.values
        self.titles = d.title.values

    def signals(self, text, method):
        lexical = dense = None
        if method in {"BM25", "Hybrid", "Qwen"}:
            lexical = (self.x @ self.vectorizer.transform([text]).T).toarray().ravel()
        if method in {"Dense", "Hybrid", "Qwen"}:
            vector = self.model.encode(
                [QUERY_PREFIX + text],
                normalize_embeddings=True,
                show_progress_bar=False,
            )
            distances, idx = self.index.search(vector, len(self.df))
            dense = np.empty(len(self.df), np.float32)
            dense[idx[0]] = distances[0]
        return lexical, dense

    def candidates(self, prompt, intent, method, n):
        tests = checks(self.df, intent)
        failures = np.zeros(len(self.df), np.int16)
        for label, valid in tests.items():
            failures += (~valid) * (100 if label.startswith("No ") else 1)
        lexical, dense = self.signals(prompt + " " + intent.themes, method)
        ids = []
        raw_scores = {}
        used = set()
        for count in np.unique(failures):
            # Never relax an explicit exclusion.
            if count >= 100 or len(ids) >= n:
                break
            eligible = np.flatnonzero(failures == count)
            if method in {"Hybrid", "Qwen"}:
                # When filters already express the request, term frequency adds less information.
                scores = fuse(
                    [lexical, dense, self.quality],
                    eligible,
                    bool(tests),
                )
            else:
                scores = {"Popularity": self.pop, "BM25": lexical, "Dense": dense}[
                    method
                ][eligible]
            raw_scores.update({int(i): float(v) for i, v in zip(eligible, scores)})
            order = np.lexsort((-self.quality[eligible], -scores))
            shortlist = []
            for j in order:
                title = self.titles[eligible[j]]
                if title not in used:
                    shortlist.append(j)
                    used.add(title)
                if len(shortlist) >= max(100, n):
                    break
            if not shortlist:
                continue
            if method in {"Hybrid", "Qwen"}:
                vectors = self.index.reconstruct_batch(
                    eligible[shortlist].astype(np.int64)
                )
                sims = vectors @ vectors.T
                relevance = scores[shortlist] / max(scores[shortlist[0]], 1e-9)
                penalty = np.zeros(len(shortlist))
                for step in range(min(n - len(ids), len(shortlist))):
                    best = (
                        step
                        if step < 3
                        else int(np.argmax(0.94 * relevance - 0.06 * penalty))
                    )
                    ids.append(eligible[shortlist[best]])
                    penalty = np.maximum(penalty, sims[best])
                    penalty[best] = np.inf
            else:
                ids.extend(eligible[shortlist[: n - len(ids)]])
        movies = self.df.iloc[ids].to_dict("records")
        for rank, (m, i) in enumerate(zip(movies, ids), 1):
            m["hybrid_rank"] = rank
            m["hybrid_score"] = raw_scores[int(i)]
            m["misses"] = [k for k, v in tests.items() if not v[i]]
        return movies, list(tests), int((failures == 0).sum())

    def recommend(self, prompt, method="Qwen", n=10, enrich=True, record=True):
        start = time.perf_counter()
        trace = []
        req = uuid.uuid4().hex[:10]
        log.info(
            "[%s] Request %s | %s", req, method, json.dumps(prompt, ensure_ascii=False)
        )
        intent = parse(prompt, self.options, trace, method == "Qwen")
        notices = []
        for label, mask in checks(self.df, intent).items():
            if label.startswith(("Cast ", "Director ", "Title ")) and not mask.any():
                notices.append(
                    f"{label!r} not found in this filtered TMDb catalog; showing fallback recommendations"
                )
        notice = "; ".join(notices)
        if notice:
            log.warning("[%s] %s", req, notice)
        timing = {"Parsing": elapsed(start)}
        t = time.perf_counter()
        retrieved, filters, strict = self.candidates(prompt, intent, method, 100)
        candidates = retrieved[:25] if method in {"Hybrid", "Qwen"} else retrieved[:n]
        timing["Retrieval"] = elapsed(t)
        log.info(
            "[%s] Intent %s | filters %s | exact %d | candidates %d",
            req,
            intent.model_dump(exclude_defaults=True),
            filters,
            strict,
            len(candidates),
        )
        t = time.perf_counter()
        media_start = time.perf_counter()
        jobs = (
            {m["movie_id"]: pool.submit(timed_lookup, m) for m in candidates}
            if enrich
            else {}
        )
        exact = [m for m in candidates if not m["misses"]]
        picks = {}
        if method == "Qwen" and candidates and not trace[0].get("error"):
            group = exact or candidates
            picks = rerank(prompt, group, min(n, len(group)), trace, intent)
        timing["Reranking"] = elapsed(t)
        t = time.perf_counter()
        completed = {mid: job.result() for mid, job in jobs.items()}
        media = {mid: result for mid, (result, _) in completed.items()}
        timing["TMDb"] = round(
            1000
            * (
                max((end for _, end in completed.values()), default=media_start)
                - media_start
            ),
            2,
        )
        timing["TMDb_wait"] = elapsed(t)
        # Rerank the selected membership, so model scores cannot replace a relevant result.
        selected = sorted(candidates, key=lambda m: len(m["misses"]))[:n]
        movies = blended_order(selected, picks, bool(filters))
        for m in movies:
            mid = m["movie_id"]
            m.update(media.get(mid, {}))
            m["why"] = (
                f"{m['subgenre']} · {m['genre'].replace('|', ', ')} · {m['language']}"
            )
            m["description"] = m["overview"]
            m["link"] = m.get("provider") or m.get("tmdb") or search_url(m)
        stats = dict(
            id=req,
            time=datetime.now().isoformat(timespec="seconds"),
            prompt=prompt,
            method=method,
            intent=intent.model_dump(exclude_defaults=True),
            filters=filters,
            strict=strict,
            candidates=len(candidates),
            retrieval_ids=[m["movie_id"] for m in retrieved],
            notice=notice,
            degraded_reason=notice or None,
            poster_hits=sum(bool(m.get("poster")) for m in media.values()),
            displayed_poster_hits=sum(bool(m.get("poster")) for m in movies),
            hits=sum("tmdb" in m for m in media.values()),
            media_errors=sum("error" in m for m in media.values()),
            fallback_causes=sorted({e["cause"] for e in trace if e.get("cause")}),
            qwen=trace,
            qwen_calls=sum("skipped" not in call for call in trace),
            latency=timing,
            ms=elapsed(start),
            titles=[m["title"] for m in movies],
            degraded=bool(notice) or any("partial" in e or "error" in e for e in trace),
        )
        if stats["fallback_causes"]:
            log.warning(
                "[%s] Qwen fallback causes %s",
                req,
                json.dumps(stats["fallback_causes"]),
            )
        if record:
            with write_lock, open("logs/requests.jsonl", "a", encoding="utf8") as f:
                print(json.dumps(stats, ensure_ascii=False), file=f)
        log.info(
            "[%s] Response %s | TMDb %d/%d (%d errors) | %.1f ms | %s",
            req,
            stats["titles"],
            stats["hits"],
            len(jobs),
            stats["media_errors"],
            stats["ms"],
            timing,
        )
        return dict(stats, movies=movies)
