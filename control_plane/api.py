"""FastAPI control-plane API (Phase 2).

Auth (fail-closed):
- ``GET /health`` — no auth, minimal ``{status, commit}``.
- ``/api/*`` and ``/jobs*`` — ``X-API-Key`` header must equal
  ``QUANT_LAB_API_KEY``.
- Dashboard pages (``GET /``) — HTTP Basic against
  ``QUANT_LAB_DASH_USER`` / ``QUANT_LAB_DASH_PASSWORD``.

Unset auth env vars reject requests (503), never allow them.

Jobs run in a background thread (minutes-scale); poll ``GET /jobs/{id}``.
Numbers in responses are copied from tool outputs only.
"""

from __future__ import annotations

import base64
import os
import subprocess
import threading
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from control_plane import chat_router, core

app = FastAPI(title="Quant Lab Control Plane", version="phase2")


# --------------------------------------------------------------------------
# Auth
# --------------------------------------------------------------------------

def _unauthorized(detail: str, status_code: int = 401,
                  www_authenticate: str | None = None) -> JSONResponse:
    headers = {"WWW-Authenticate": www_authenticate} if www_authenticate else {}
    return JSONResponse({"detail": detail}, status_code=status_code, headers=headers)


@app.middleware("http")
async def auth_middleware(request: Request, call_next):
    path = request.url.path
    if path == "/health":
        return await call_next(request)
    if path.startswith("/api/") or path.startswith("/jobs"):
        expected = os.environ.get("QUANT_LAB_API_KEY")
        if not expected:
            return _unauthorized("API key auth not configured", status_code=503)
        if request.headers.get("x-api-key") != expected:
            return _unauthorized("missing or invalid X-API-Key")
        return await call_next(request)
    # Everything else (dashboard pages) uses HTTP Basic.
    user = os.environ.get("QUANT_LAB_DASH_USER")
    password = os.environ.get("QUANT_LAB_DASH_PASSWORD")
    if not user or not password:
        return _unauthorized("dashboard auth not configured", status_code=503,
                             www_authenticate="Basic")
    header = request.headers.get("authorization", "")
    ok = False
    if header.lower().startswith("basic "):
        try:
            decoded = base64.b64decode(header[6:]).decode("utf-8")
            got_user, _, got_pass = decoded.partition(":")
            ok = (got_user == user and got_pass == password)
        except Exception:
            ok = False
    if not ok:
        return _unauthorized("missing or invalid dashboard credentials",
                             www_authenticate="Basic")
    return await call_next(request)


def _git_commit() -> str:
    try:
        out = subprocess.run(
            ["git", "-C", str(core.repo_root()), "rev-parse", "HEAD"],
            capture_output=True, text=True, timeout=10,
        ).stdout.strip()
        return out or "unknown"
    except Exception:
        return "unknown"


# --------------------------------------------------------------------------
# Schemas
# --------------------------------------------------------------------------

class JobSpec(BaseModel):
    """Structured validation job spec (plan §41). Unknown fields rejected."""

    model_config = ConfigDict(extra="forbid")

    candidate_id: str
    tracks: Optional[list[str]] = None
    target_rr: Optional[float] = None  # any value (§41: no band constraint)
    direction_mode: Optional[str] = None
    order_type: Optional[str] = None
    limit_tif_bars: Optional[int] = None
    sibling_instruments: list[str] = Field(default_factory=list)
    seed: int = 20261027

    @field_validator("tracks")
    @classmethod
    def _tracks_valid(cls, v):
        if v is None:
            return v
        bad = [t for t in v if t not in core.TRACKS]
        if bad or not v:
            raise ValueError(f"tracks must be a non-empty subset of {core.TRACKS}")
        return v

    @field_validator("direction_mode")
    @classmethod
    def _direction_valid(cls, v):
        if v is not None and v not in ("long", "short", "both"):
            raise ValueError("direction_mode must be long|short|both")
        return v

    @field_validator("order_type")
    @classmethod
    def _order_valid(cls, v):
        if v is not None and v not in ("limit", "market"):
            raise ValueError("order_type must be limit|market")
        return v

    @model_validator(mode="after")
    def _tif_valid(self):
        # Mateo maker doctrine: limit TIF is 2-3 bars. Any declared
        # limit_tif_bars outside 2-3 is rejected (fail-closed).
        if self.limit_tif_bars is not None and not (2 <= self.limit_tif_bars <= 3):
            raise ValueError("limit_tif_bars must be 2-3 bars for maker limit orders")
        return self


class KbCaptureRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: Optional[str] = None
    file: Optional[str] = None
    url: Optional[str] = None
    transcript_file: Optional[str] = None
    title: Optional[str] = None
    source_type: Optional[str] = None
    source_id: Optional[str] = None
    author: Optional[str] = None
    channel: Optional[str] = None
    tags: Optional[list[str]] = None
    strategy_id: Optional[list[str]] = None
    hypothesis_id: Optional[list[str]] = None


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    backend: Optional[str] = None
    model: Optional[str] = None
    message: Optional[str] = None


# --------------------------------------------------------------------------
# Endpoints
# --------------------------------------------------------------------------

@app.get("/health")
def health():
    return {"status": "ok", "commit": _git_commit()}


@app.get("/")
def dashboard():
    index = core.repo_root() / "web_dashboard" / "frontend" / "index.html"
    if not index.is_file():
        return JSONResponse({"detail": "frontend not found"}, status_code=404)
    return FileResponse(str(index), media_type="text/html")


@app.get("/api/candidates")
def api_candidates():
    return {"candidates": core.list_candidates()}


@app.get("/api/candidates/{candidate_id}")
def api_candidate(candidate_id: str):
    try:
        return core.get_candidate(candidate_id)
    except KeyError:
        return JSONResponse({"detail": f"unknown candidate: {candidate_id}"},
                            status_code=404)


@app.post("/jobs/validate", status_code=202)
def jobs_validate(spec: JobSpec):
    jobspec = spec.model_dump()
    try:
        job_id = core.create_job(jobspec)
    except KeyError:
        return JSONResponse(
            {"detail": f"unknown candidate: {spec.candidate_id}"}, status_code=404
        )
    thread = threading.Thread(target=_run_job_quietly, args=(job_id,), daemon=True)
    thread.start()
    return {"job_id": job_id, "status": "queued", "candidate_id": spec.candidate_id}


def _run_job_quietly(job_id: str) -> None:
    try:
        core.run_job(job_id)
    except Exception:
        pass  # failure already recorded on the job row


@app.get("/jobs/{job_id}")
def jobs_get(job_id: str):
    try:
        return core.get_job(job_id)
    except KeyError:
        return JSONResponse({"detail": f"unknown job: {job_id}"}, status_code=404)


@app.get("/jobs")
def jobs_list(limit: int = Query(default=50, ge=1, le=500)):
    return {"jobs": core.list_jobs(limit=limit)}


@app.get("/api/runs/{job_id}/artifacts")
def api_run_artifacts(job_id: str):
    try:
        return core.get_run_artifacts(job_id)
    except KeyError:
        return JSONResponse({"detail": f"unknown job: {job_id}"}, status_code=404)


@app.get("/api/ledger/summary")
def api_ledger_summary():
    return core.ledger_summary()


@app.get("/api/kb/search")
def api_kb_search(q: str = Query(...), limit: int = Query(default=10, ge=1, le=100),
                  type: str = Query(default="all")):
    if type not in ("all", "md", "transcript", "graph"):
        return JSONResponse({"detail": "type must be all|md|transcript|graph"},
                            status_code=422)
    try:
        return core.kb_search(q, limit=limit, type_filter=type)
    except Exception as exc:
        return JSONResponse({"detail": f"{type(exc).__name__}: {exc}"},
                            status_code=500)


@app.get("/api/kb/entry")
def api_kb_entry(path: str = Query(...)):
    try:
        return core.kb_get(path)
    except ValueError as exc:
        return JSONResponse({"detail": str(exc)}, status_code=400)
    except KeyError:
        return JSONResponse({"detail": f"KB entry not found: {path}"},
                            status_code=404)


@app.post("/api/kb/capture")
def api_kb_capture(req: KbCaptureRequest):
    result = core.kb_capture(req.model_dump(exclude_none=True))
    if not result["ok"]:
        return JSONResponse(result, status_code=422)
    return result


@app.post("/api/chat")
def api_chat(req: ChatRequest):
    try:
        return chat_router.route_chat(req.model_dump())
    except ValueError as exc:
        return JSONResponse({"detail": str(exc)}, status_code=422)
