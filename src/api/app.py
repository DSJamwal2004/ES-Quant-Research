"""
src.api.app
===========
Research API (FastAPI). HTTP, validation, auth and serialisation only; all quantitative
logic lives in src/ research modules.

Run locally:
    uvicorn src.api.app:app --port 8000 --reload

Environment:
    ES_RESEARCH_DB          SQLite path (default data/private/research.db)
    RESEARCH_API_TOKEN      if set, POST/DELETE require "Authorization: Bearer <token>"
    RESEARCH_API_CORS       comma-separated allowed origins (default http://localhost:3000)
    RESEARCH_API_RATE       max experiment runs per client per minute (default 30)
"""

from __future__ import annotations

import csv
import io
import logging
import os
import re
import secrets
import threading
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from typing import Any, Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field, field_validator, model_validator

from src.data.registry import dataset_path, get_dataset, list_datasets, load_canonical, seed_default_datasets
from src.evaluation.performance import clean_for_json
from src.research import runner
from src.store.db import connect

log = logging.getLogger("es_research.api")
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"),
                    format='{"ts":"%(asctime)s","level":"%(levelname)s","logger":"%(name)s","msg":"%(message)s"}')

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ID_RE = r"^[a-z0-9][a-z0-9\-]{1,63}$"


# ---------------------------------------------------------------------------
# Request models (bounds are deliberate: they cap compute and reject nonsense)
# ---------------------------------------------------------------------------

class StrategyIn(BaseModel):
    lookback: int = Field(20, ge=5, le=250)
    allow_long: bool = True
    allow_short: bool = True
    profit_multiplier: float = Field(2.0, gt=0.1, le=10)
    stop_multiplier: float = Field(2.0, gt=0.1, le=10)
    horizon: int = Field(10, ge=1, le=120)
    vol_window: int = Field(20, ge=5, le=250)
    min_daily_vol: float = Field(0.001, ge=0, le=0.05)

    @model_validator(mode="after")
    def _one_side(self) -> "StrategyIn":
        if not (self.allow_long or self.allow_short):
            raise ValueError("At least one of allow_long / allow_short must be true.")
        return self


class SizingIn(BaseModel):
    mode: Literal["vol_target", "fixed"] = "vol_target"
    target_annual_vol: float = Field(0.125, ge=0.01, le=1.0)
    fixed_contracts: int = Field(1, ge=1, le=50)
    min_contracts: int = Field(1, ge=0, le=50)
    max_contracts: int = Field(2, ge=1, le=100)
    base: Literal["equity", "initial"] = "equity"

    @model_validator(mode="after")
    def _bounds(self) -> "SizingIn":
        if self.min_contracts > self.max_contracts:
            raise ValueError("min_contracts must be <= max_contracts.")
        return self


class CostsIn(BaseModel):
    point_value: float = Field(50.0, gt=0, le=1000)
    tick_size: float = Field(0.25, gt=0, le=100)
    commission_per_side: float = Field(0.50, ge=0, le=100)
    fees_per_side: float = Field(1.35, ge=0, le=100)
    slippage_ticks_per_side: float = Field(0.25, ge=0, le=50)


class MetaFilterIn(BaseModel):
    enabled: bool = False
    threshold: float = Field(0.5, ge=0.0, le=1.0)
    retrain_every: int = Field(252, ge=21, le=2520)
    min_train_events: int = Field(40, ge=10, le=5000)
    warmup_policy: Literal["take", "skip"] = "take"
    include_side_feature: bool = False
    n_estimators: int = Field(100, ge=10, le=500)
    max_depth: int = Field(3, ge=1, le=12)
    min_samples_leaf: int = Field(5, ge=1, le=200)
    random_state: int = Field(42, ge=0, le=2**31 - 1)


class ConfigIn(BaseModel):
    strategy: StrategyIn = StrategyIn()
    sizing: SizingIn = SizingIn()
    costs: CostsIn = CostsIn()
    meta_filter: MetaFilterIn = MetaFilterIn()
    initial_capital: float = Field(100_000.0, ge=1_000, le=1e9)
    risk_free_annual: float = Field(0.0, ge=-0.05, le=0.25)
    start: str | None = None
    end: str | None = None

    @field_validator("start", "end")
    @classmethod
    def _date(cls, v: str | None) -> str | None:
        if v in (None, ""):
            return None
        if not DATE_RE.match(v):
            raise ValueError("dates must be YYYY-MM-DD")
        return v

    @model_validator(mode="after")
    def _order(self) -> "ConfigIn":
        if self.start and self.end and self.start >= self.end:
            raise ValueError("start must be before end.")
        return self


class ExperimentIn(BaseModel):
    dataset_id: str = Field(pattern=ID_RE)
    name: str = Field(min_length=1, max_length=120)
    notes: str | None = Field(None, max_length=2000)
    config: ConfigIn = ConfigIn()


# ---------------------------------------------------------------------------
# App, dependencies, security
# ---------------------------------------------------------------------------

def get_conn():
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()


def require_token(authorization: str | None = Header(default=None)) -> None:
    token = os.environ.get("RESEARCH_API_TOKEN")
    if not token:
        return
    if not authorization or not authorization.startswith("Bearer ") or \
            not secrets.compare_digest(authorization[7:], token):
        raise HTTPException(status_code=401, detail="Missing or invalid bearer token.")


_rate_lock = threading.Lock()
_rate: dict[str, deque] = defaultdict(deque)


def rate_limit(request: Request) -> None:
    limit = int(os.environ.get("RESEARCH_API_RATE", "30"))
    key = request.client.host if request.client else "anon"
    now = time.monotonic()
    with _rate_lock:
        q = _rate[key]
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= limit:
            raise HTTPException(status_code=429, detail="Too many experiment runs; try again in a minute.")
        q.append(now)


@asynccontextmanager
async def lifespan(_: FastAPI):
    conn = connect()
    try:
        seeded = seed_default_datasets(conn)
        log.info("seeded datasets: %s", seeded)
    finally:
        conn.close()
    yield


app = FastAPI(title="ES-Quant-Research API", version=runner.ENGINE_VERSION, lifespan=lifespan,
              docs_url="/api/docs", openapi_url="/api/openapi.json")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in os.environ.get("RESEARCH_API_CORS", "http://localhost:3000").split(",") if o.strip()],
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.exception_handler(runner.ExperimentError)
async def _exp_err(_: Request, exc: runner.ExperimentError):
    return JSONResponse(status_code=422, content={"detail": str(exc)})


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get("/api/health")
def health(conn=Depends(get_conn)) -> dict[str, Any]:
    n = conn.execute("SELECT COUNT(*) FROM datasets").fetchone()[0]
    return {"status": "ok", "engine": runner.ENGINE_VERSION, "datasets": n,
            "auth_required_for_writes": bool(os.environ.get("RESEARCH_API_TOKEN"))}


@app.get("/api/datasets")
def datasets(conn=Depends(get_conn)) -> list[dict[str, Any]]:
    return list_datasets(conn)


@app.get("/api/datasets/{dataset_id}")
def dataset(dataset_id: str, conn=Depends(get_conn)) -> dict[str, Any]:
    import json
    ds = get_dataset(conn, dataset_id)
    if ds is None:
        raise HTTPException(404, "Unknown dataset.")
    ds["quality"] = json.loads(ds.pop("quality_json") or "null")
    ds.pop("path", None)
    return ds


@app.get("/api/datasets/{dataset_id}/bars")
def bars(dataset_id: str, start: str | None = None, end: str | None = None,
         max_points: int = Query(1500, ge=50, le=10000), conn=Depends(get_conn)) -> dict[str, Any]:
    ds = get_dataset(conn, dataset_id)
    if ds is None:
        raise HTTPException(404, "Unknown dataset.")
    df = load_canonical(dataset_path(ds))
    day = df["timestamp"].dt.strftime("%Y-%m-%d")
    m = (day >= (start or "0000")) & (day <= (end or "9999"))
    df, day = df[m], day[m]
    step = max(1, len(df) // max_points)
    sel = df.iloc[::step]
    return clean_for_json({"date": day.iloc[::step].tolist(), "open": sel["open"].tolist(),
                           "high": sel["high"].tolist(), "low": sel["low"].tolist(),
                           "close": sel["close"].tolist(), "volume": sel["volume"].tolist(),
                           "step": step, "n_total": int(len(df)), "provenance": ds["provenance"]})


@app.post("/api/experiments", dependencies=[Depends(require_token), Depends(rate_limit)], status_code=201)
def create_experiment(body: ExperimentIn, conn=Depends(get_conn)) -> dict[str, Any]:
    log.info("run experiment dataset=%s name=%s", body.dataset_id, body.name)
    return runner.run_experiment(conn, body.dataset_id, body.config.model_dump(), name=body.name, notes=body.notes)


@app.get("/api/experiments")
def experiments(limit: int = Query(50, ge=1, le=500), offset: int = Query(0, ge=0),
                conn=Depends(get_conn)) -> list[dict[str, Any]]:
    return runner.list_experiments(conn, limit, offset)


@app.get("/api/experiments/{exp_id}")
def experiment(exp_id: str, max_points: int = Query(6000, ge=100, le=20000), conn=Depends(get_conn)) -> dict[str, Any]:
    d = runner.get_experiment(conn, exp_id, max_points=max_points)
    if d is None:
        raise HTTPException(404, "Unknown experiment.")
    return d


@app.post("/api/experiments/{exp_id}/rerun", dependencies=[Depends(require_token), Depends(rate_limit)], status_code=201)
def rerun(exp_id: str, conn=Depends(get_conn)) -> dict[str, Any]:
    return runner.rerun_experiment(conn, exp_id)


@app.delete("/api/experiments/{exp_id}", dependencies=[Depends(require_token)])
def delete(exp_id: str, conn=Depends(get_conn)) -> dict[str, Any]:
    if not runner.delete_experiment(conn, exp_id):
        raise HTTPException(404, "Unknown experiment.")
    return {"deleted": exp_id}


def _csv(rows: list[dict[str, Any]], filename: str) -> PlainTextResponse:
    buf = io.StringIO()
    if rows:
        w = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    return PlainTextResponse(buf.getvalue(), media_type="text/csv",
                             headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@app.get("/api/experiments/{exp_id}/trades.csv")
def trades_csv(exp_id: str, conn=Depends(get_conn)):
    d = runner.get_experiment(conn, exp_id, include_series=False)
    if d is None:
        raise HTTPException(404, "Unknown experiment.")
    return _csv(d.get("trades", []), f"trades_{exp_id[:8]}.csv")


@app.get("/api/experiments/{exp_id}/equity.csv")
def equity_csv(exp_id: str, conn=Depends(get_conn)):
    eq = runner.full_equity(conn, exp_id)
    if eq is None:
        raise HTTPException(404, "Unknown experiment.")
    keys = list(eq.keys())
    rows = [dict(zip(keys, vals)) for vals in zip(*[eq[k] for k in keys])]
    return _csv(rows, f"equity_{exp_id[:8]}.csv")


@app.get("/api/compare")
def compare(ids: str = Query(..., min_length=1, max_length=400), conn=Depends(get_conn)) -> dict[str, Any]:
    id_list = [i for i in ids.split(",") if i][:6]
    out = []
    for i in id_list:
        d = runner.get_experiment(conn, i, max_points=600)
        if d is None:
            raise HTTPException(404, f"Unknown experiment {i}.")
        eq = d.get("equity") or {}
        e0 = eq.get("equity", [None])[0]
        out.append({"id": i, "name": d["name"], "dataset_id": d["dataset_id"],
                    "dataset_provenance": d["dataset_provenance"], "config": d["config"],
                    "metrics": d.get("metrics"), "ml": d.get("ml"),
                    "curve": {"date": eq.get("date", []),
                              "growth": [x / e0 for x in eq.get("equity", [])] if e0 else []}})
    return {"experiments": out}
