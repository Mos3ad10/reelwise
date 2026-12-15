import React, { useState, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import { motion, MotionConfig } from "framer-motion";
import {
  Clapperboard,
  Sparkles,
  ArrowUpRight,
  ChevronLeft,
  ChevronRight,
  Star,
  X,
  Film,
  LoaderCircle,
  RotateCcw,
  RefreshCw,
  Search,
  Popcorn,
  Orbit,
  Heart,
  ScanEye,
} from "lucide-react";
import "@fontsource-variable/manrope";
import "@fontsource-variable/space-grotesk";
import "./style.css";

const suggestions = [
  [
    Orbit,
    "Mind-bending sci-fi",
    "Mind-bending sci-fi with time travel, rated 7+",
  ],
  [Heart, "Cozy romance", "Cozy romance under 110 minutes"],
  [ScanEye, "90s thrillers", "Suspenseful thrillers from the 1990s"],
  [Popcorn, "Family night", "Family animation with a feel-good ending"],
];
const chartNames = {
  "qwen-optimization": "Qwen fallback and latency before and after",
  release_year: "Release year",
  genre: "Genres",
  country: "Countries",
  original_language: "Original languages",
  rating: "TMDb ratings",
  correlations: "Metadata correlations",
  ranking: "Ranking quality",
  diversity: "Diversity & coverage",
  latency: "Latency",
  breakdown: "Pipeline timing",
  retrieval: "Retrieval recall and capped oracle recall",
  comparison: "Hybrid and Qwen ranking quality",
  heldout: "Development and held-out test quality",
  "polish-latency": "Latency by split and method",
  "recall-clarity": "Recall and its theoretical ceiling",
};
async function api(path, options) {
  const res = await fetch("/api/" + path, options);
  if (!res.ok)
    throw Error(
      res.status === 429
        ? "A search is already running. Please try again shortly."
        : "Could not load " + path + ". Check the local server.",
    );
  return res.json();
}
function Artwork({ m }) {
  const [failed, setFailed] = useState(false);
  return m.poster && !failed ? (
    <img
      src={m.poster}
      alt={m.title + " poster"}
      onError={() => setFailed(true)}
    />
  ) : (
    <div className="missing">
      <Film size={24} /> No poster available
    </div>
  );
}
function Source({ m }) {
  return (
    <a href={m.link} target="_blank" rel="noreferrer" className="source">
      {m.provider
        ? "Watch options · " + m.region
        : m.tmdb
          ? "View on TMDb"
          : "Search · " + m.streaming_platform}
      <ArrowUpRight size={14} />
    </a>
  );
}
function MovieDialog({ m, close }) {
  const ref = useRef();
  useEffect(() => {
    ref.current.showModal();
  }, []);
  return (
    <dialog
      aria-label={m.title}
      ref={ref}
      onClose={close}
      onClick={(e) => {
        if (e.target === ref.current) ref.current.close();
      }}
    >
      <section className="dialogbody">
        <button
          aria-label="Close"
          className="round exit"
          onClick={() => ref.current.close()}
        >
          <X size={18} />
        </button>
        <div className="art">
          <Artwork m={m} />
        </div>
        <div>
          <div className="eyebrow">Catalog #{m.movie_id}</div>
          <h2>{m.title}</h2>
          <div className="meta">
            <Star size={14} fill="currentColor" />
            {m.rating.toFixed(1)} · {m.release_year} · {m.runtime_min > 0 ? m.runtime_min + " min" : "Runtime unknown"}
            · {m.language}
          </div>
          {m.why && <p className="note">{m.why}</p>}
          <p>
            {m.genre.split("|").join(" · ")}
            <br />
            Directed by {m.director.split("|").join(", ")} · {m.country.split("|").join(", ")}
            <br />
            {m.cast.split("|").slice(0, 8).join(", ")}
          </p>
          {m.overview && (
            <>
              <h3>TMDb overview · {m.matched_year}</h3>
              <p>{m.overview}</p>
            </>
          )}
          <small>
            Real movie metadata from the TMDb Kaggle snapshot.{" "}
            {m.tmdb
              ? "Posters and watch links use the movie’s TMDb ID."
              : "Provider availability can change."}
          </small>
          <Source m={m} />
        </div>
      </section>
    </dialog>
  );
}
function Card({ m, i, open, featured = false }) {
  return (
    <motion.article
      className={featured ? "cover" : "result"}
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: Math.min(i, 6) * 0.045 }}
    >
      <button className="cardmain" onClick={() => open(m)}>
        {(featured || m.poster) && (
          <div className="art">
            <Artwork m={m} />
            {featured && (
              <span className="rating">
                <Star size={12} fill="currentColor" />
                {m.rating.toFixed(1)}
              </span>
            )}
          </div>
        )}
        <div className="copy">
          {!featured && (
            <div className="flex justify-between items-center gap-2">
              <span className="eyebrow">
                Pick {String(i + 1).padStart(2, "0")}
              </span>
              <span className="score">
                <Star size={13} fill="currentColor" />
                {m.rating.toFixed(1)}
              </span>
            </div>
          )}
          <h3>{m.title}</h3>
          <div className="meta">
            {m.release_year} <b>·</b>{" "}
            {featured
              ? m.genre.split("|")[0]
              : (m.runtime_min > 0 ? m.runtime_min + " min" : "Runtime unknown") + " · " + m.language}
          </div>
          {!featured && (
            <>
              {m.misses.length > 0 && (
                <div className="near">
                  Outside filter · {m.misses.join(", ")}
                </div>
              )}
              <p className="line-clamp-3">{m.description}</p>
              <p className="note">{m.why}</p>
              {!m.poster && <small>No poster available</small>}
            </>
          )}
        </div>
      </button>
      {!featured && <Source m={m} />}
    </motion.article>
  );
}
function Shelf({ movies, open }) {
  const shelf = useRef();
  const [ends, setEnds] = useState([true, false]);
  function sync() {
    const s = shelf.current;
    setEnds([
      s.scrollLeft < 2,
      s.scrollLeft + s.clientWidth >= s.scrollWidth - 2,
    ]);
  }
  useEffect(() => {
    sync();
    window.addEventListener("resize", sync);
    return () => window.removeEventListener("resize", sync);
  }, [movies]);
  return (
    <section className="wrap shelf">
      <div className="row">
        <h2>In the spotlight</h2>
        <div className="flex gap-2">
          {[ChevronLeft, ChevronRight].map((Icon, i) => (
            <button
              key={i}
              disabled={ends[i]}
              className="round"
              aria-label={i ? "Next films" : "Previous films"}
              onClick={() =>
                shelf.current.scrollBy({
                  left: (i ? 1 : -1) * shelf.current.clientWidth,
                  behavior: "smooth",
                })
              }
            >
              <Icon size={18} />
            </button>
          ))}
        </div>
      </div>
      <div ref={shelf} onScroll={sync} className="rail">
        {movies.map((m, i) => (
          <Card key={m.movie_id} {...{ m, i, open }} featured />
        ))}
      </div>
    </section>
  );
}

function Discover({ health, open, state }) {
  const { movies, prompt, setPrompt, run, busy, error, result, reset } = state;

  return (
    <>
      <section className="hero">
        <div className="wrap">
          <div className="eyebrow flex items-center gap-2">
            <span className="dash" /> Personalized movie discovery
          </div>
          <h1>
            What are you
            <br />
            in the mood <em>for?</em>
          </h1>
          <p>
            Describe a vibe, a favorite film, or exactly what you want to watch.
          </p>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              run(prompt);
            }}
          >
            <Search size={21} className="shrink-0" />
            <input
              aria-label="Your movie request"
              placeholder="A slow-burn mystery…"
              required
              maxLength={500}
              minLength={2}
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
            />
            <button
              className="primary"
              disabled={busy || prompt.trim().length === 1}
            >
              {busy ? (
                <LoaderCircle className="animate-spin" size={18} />
              ) : (
                <Sparkles size={17} />
              )}{" "}
              {busy ? "Finding…" : "Find movies"}
            </button>
          </form>
          <div className="chips">
            {suggestions.map(([Icon, name, q]) => (
              <button key={name} disabled={busy} onClick={() => run(q)}>
                <Icon size={15} />
                {name}
              </button>
            ))}
          </div>
        </div>
      </section>
      <div aria-live="polite">
        {error && (
          <p className="wrap near" role="alert">
            {error}
          </p>
        )}
        {busy ? (
          <section className="wrap pending">
            <LoaderCircle className="animate-spin" />
            <h2>Finding your matches…</h2>
            <p>
              Searching 100,000 real movie records
              {health.qwen ? " and ranking with Qwen 3 8B" : ""}.
            </p>
          </section>
        ) : result ? (
          <section className="wrap shelf">
            <div className="row">
              <h2>Your picks</h2>
              <button className="plain" onClick={reset}>
                <RotateCcw size={15} /> Clear
              </button>
            </div>
            <p>
              {result.strict.toLocaleString()} exact records ·{" "}
              {result.degraded
                ? "Hybrid fallback"
                : result.method === "Qwen"
                  ? "Qwen 3 8B + hybrid"
                  : "Hybrid search"}{" "}
              · {(result.ms / 1000).toFixed(1)}s
            </p>
            {result.notice && <p className="near" role="alert">{result.notice}</p>}
            <div className="chips tags">
              {[...result.filters, result.intent.themes]
                .filter(Boolean)
                .map((f, i) => (
                  <span key={i}>{f}</span>
                ))}
            </div>
            {result.movies.some((m) => m.misses.length > 0) && (
              <p className="near">
                Some picks are close matches. Each shows which filters it
                misses.
              </p>
            )}
            {result.media_errors > 0 && (
              <p>
                Some TMDb data could not be loaded. Catalog details are still
                available.
              </p>
            )}
            <div className="results">
              {result.movies.map((m, i) => (
                <Card key={m.movie_id} {...{ m, i, open }} />
              ))}
            </div>
            {!result.movies.length && (
              <p>No titles meet your exclusions. Try fewer exclusions.</p>
            )}
          </section>
        ) : movies.length > 0 ? (
          <Shelf movies={movies} open={open} />
        ) : (
          <section className="wrap shelf">
            <h2>Explore the catalog</h2>
            <p>Search 100,000 movies by mood, genre, director or platform.</p>
          </section>
        )}
      </div>
    </>
  );
}

function Insights({ page }) {
  const [data, set] = useState(null),
    [error, fail] = useState("");
  function load() {
    fail("");
    api(page === "Evaluation" ? "metrics" : "logs")
      .then(set)
      .catch((e) => fail(e.message));
  }
  useEffect(() => {
    load();
    if (page === "Live logs") {
      const id = setInterval(load, 5000);
      return () => clearInterval(id);
    }
  }, [page]);
  const rows = data?.benchmark?.results;
  return (
    <section className="wrap insights">
      <div className="row">
        <h2>{page}</h2>
        <button className="plain" onClick={load}>
          <RefreshCw size={15} /> Refresh
        </button>
      </div>
      {error && <p role="alert">{error}</p>}
      {!data && !error && <p>Loading…</p>}
      {Array.isArray(data) && (
        <>
          <p>Latest 30 requests on this machine · Updates every 5 seconds</p>
          {!data.length && (
            <p>No searches yet. Try a movie request in Discover.</p>
          )}
          {data.map((r) => (
            <details key={r.id}>
              <summary>
                {r.prompt}{" "}
                <small>
                  {r.time.replace("T", " ")} · {r.ms} ms
                </small>
              </summary>
              <p>{r.titles.join(" · ")}</p>
              <pre>{JSON.stringify(r, null, 2)}</pre>
            </details>
          ))}
        </>
      )}
      {data?.audit && (
        <>
          <p>
            {data.audit.rows.toLocaleString()} catalog records ·{" "}
            {data.audit.titles} unique titles · {data.audit.tmdb} of{" "}
            {data.audit.sample} sampled records use direct TMDb IDs
          </p>
          {rows ? (
            <>
              <h3>
                {data.benchmark.prompts} prompts · metadata-based benchmark
              </h3>
              <div className="overflow-x-auto">
                <table>
                  <thead>
                    <tr>
                      <th>Method</th>
                      {Object.keys(Object.values(rows)[0]).map((k) => (
                        <th key={k}>{k}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {Object.entries(rows).map(([name, r]) => (
                      <tr key={name}>
                        <th>{name}</th>
                        {Object.values(r).map((v, i) => (
                          <td key={i}>{Number(v.toPrecision(4))}</td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          ) : (
            <p>Benchmark results pending.</p>
          )}
          <div className="charts">
            {data.charts.map((file) => (
              <a
                key={file}
                href={"/figures/" + file}
                target="_blank"
                rel="noreferrer"
              >
                <img
                  src={"/figures/" + file}
                  alt={chartNames[file.split(".")[0]]}
                />
              </a>
            ))}
          </div>
        </>
      )}
    </section>
  );
}

function App() {
  const [page, go] = useState("Discover"),
    [health, status] = useState({}),
    [movies, show] = useState([]),
    [movie, open] = useState(null);
  const [busy, wait] = useState(false),
    [prompt, setPrompt] = useState(""),
    [result, setResult] = useState(null),
    [error, fail] = useState("");
  useEffect(() => {
    function update() {
      api("health")
        .then(status)
        .catch(() => status({ offline: true }));
    }
    update();
    const id = setInterval(update, 30000);
    api("featured")
      .then(show)
      .catch((e) => fail(e.message));
    return () => clearInterval(id);
  }, []);
  async function run(q) {
    if (q.trim().length < 2 || busy) return;
    setPrompt(q);
    wait(true);
    fail("");
    try {
      setResult(
        await api("recommend", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ prompt: q, qwen: health.qwen !== false }),
        }),
      );
    } catch (e) {
      fail(e.message);
      setResult(null);
    } finally {
      wait(false);
    }
  }
  function reset() {
    setPrompt("");
    setResult(null);
    fail("");
  }
  return (
    <MotionConfig reducedMotion="user">
      <header>
        <div className="wrap">
          <button
            className="brand"
            onClick={() => {
              go("Discover");
              reset();
            }}
          >
            <Clapperboard size={28} strokeWidth={2.4} />
            Reelwise
          </button>
          <nav>
            {["Discover", "Evaluation", "Live logs"].map((p) => (
              <button
                key={p}
                aria-current={p === page ? "page" : undefined}
                onClick={() => go(p)}
              >
                {p}
              </button>
            ))}
          </nav>
          <span className="status">
            <i className={health.qwen ? "online" : ""} />
            {health.offline
              ? "Offline"
              : health.qwen
                ? `Qwen 3 8B · ${health.mode === "frozen" ? "Frozen" : "Compact"}`
                : health.rows
                  ? "Hybrid mode"
                  : "Connecting"}
          </span>
        </div>
      </header>
      <main>
        {page === "Discover" ? (
          <Discover
            {...{
              health,
              open,
              state: {
                movies,
                prompt,
                setPrompt,
                run,
                busy,
                error,
                result,
                reset,
              },
            }}
          />
        ) : (
          <Insights page={page} key={page} />
        )}
      </main>
      <footer className="wrap">
        <span>
          100,000 real films · TMDb ratings, cast and artwork.
        </span>
        <span>
          This product uses the TMDB API but is not endorsed or certified by
          TMDB. Watch data by JustWatch.
        </span>
      </footer>
      {movie && <MovieDialog m={movie} close={() => open(null)} />}
    </MotionConfig>
  );
}
createRoot(document.getElementById("root")).render(<App />);
