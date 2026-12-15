import json
from collections import deque
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Lock

from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from engine import Engine
from intent import available, MODEL, COMPACT
from media import log, key, token


@asynccontextmanager
async def lifespan(app):
    app.state.engine = Engine()
    yield


app = FastAPI(title="Reelwise", lifespan=lifespan)
app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=["localhost", "127.0.0.1", "testserver", "*.app.lhr.life"],
)
gate = Lock()


class Query(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    prompt: str = Field(min_length=2, max_length=500)
    qwen: bool = True


@app.get("/api/health")
def health(request: Request) -> dict:
    return dict(
        service="reelwise",
        dataset="alanvourch/tmdb-movies-daily-updates",
        lexical="BM25",
        mode="compact" if COMPACT else "frozen",
        rows=len(request.app.state.engine.df),
        model=MODEL,
        qwen=available(),
        tmdb=bool(token or key),
    )


@app.post("/api/recommend")
def recommend(q: Query, request: Request) -> dict:
    if not gate.acquire(blocking=False):
        raise HTTPException(
            429, "Another recommendation is running. Try again shortly."
        )
    try:
        return request.app.state.engine.recommend(
            q.prompt, "Qwen" if q.qwen else "Hybrid"
        )
    except Exception:
        log.exception("Recommendation failed")
        raise HTTPException(500, "Recommendation failed. See logs/recommender.log.")
    finally:
        gate.release()


@app.get("/api/logs")
def logs() -> list[dict]:
    path = Path("logs/requests.jsonl")
    if not path.exists():
        return []
    from engine import write_lock

    with write_lock, path.open(encoding="utf8") as f:
        return [json.loads(line) for line in reversed(deque(f, 30))]


@app.get("/api/metrics")
def metrics() -> dict:
    path = Path("reports/metrics.json")
    audit = json.loads(Path("reports/audit.json").read_text(encoding="utf8"))
    audit.pop("records")
    return dict(
        audit=audit,
        benchmark=json.loads(path.read_text()) if path.exists() else None,
        charts=[p.name for p in sorted(Path("reports/figures").glob("*.png"))],
    )


@app.get("/api/featured")
def featured() -> list[dict]:
    path = Path("data/featured.json")
    return json.loads(path.read_text()) if path.exists() else []


app.mount("/figures", StaticFiles(directory="reports/figures"), name="figures")
app.mount(
    "/", StaticFiles(directory="web/dist", html=True, check_dir=False), name="web"
)
