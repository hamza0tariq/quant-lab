"""Framework-free control-plane core (Phase 2).

All functions here are plain Python + sqlite3 + subprocess. The FastAPI
layer (``control_plane.api``) and the MCP server
(``control_plane.mcp_server``) are thin wrappers over this module.

Path resolution (env first, fail-closed defaults under a state dir):

- Repo root:        ``QUANT_LAB_ROOT`` else parent of this package.
- Control DB:       ``QUANT_LAB_CONTROL_DB`` else
                    ``$QUANT_LAB_STATE_DIR/control.db`` else
                    ``<repo>/.state/control.db``.
- Results dir:      ``QUANT_LAB_RESULTS_DIR`` else
                    ``$QUANT_LAB_STATE_DIR/results`` else
                    ``<repo>/.state/results``.
- Engine ledger:    ``QUANT_LAB_LEDGER_DB`` (no default; ledger reads
                    return an explicit ``missing`` note when unset/absent).
- Candle data dir:  ``QUANT_LAB_DATA_DIR`` (passed through to the runner).

Numbers policy: this module never computes validation metrics. It reads
scorecard JSON files written by ``tools/run_dual_track.py`` and copies
their verdict/status fields verbatim into the control DB.
"""

from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import yaml

TRACKS = ("sprint", "harvest")
VALID_STATUSES = ("candidate", "qualified", "rejected", "retired")
ENGINE_LEDGER_TABLES = (
    "epochs",
    "families",
    "trials",
    "stage_results",
    "vault_accesses",
    "trial_evaluations",
    "verdicts",
)

# Candidate files that are not strategies (docs / generated reports).
_SKIP_CANDIDATE_NAMES = {
    "README.md",
    "conversion_report.md",
    "validation_report.md",
    "TRIAGE_REPORT.md",
}


# --------------------------------------------------------------------------
# Path helpers (resolved per-call so tests can point env at tmp dirs)
# --------------------------------------------------------------------------

def repo_root() -> Path:
    env = os.environ.get("QUANT_LAB_ROOT")
    if env:
        return Path(env)
    return Path(__file__).resolve().parent.parent


def state_dir() -> Path:
    env = os.environ.get("QUANT_LAB_STATE_DIR")
    if env:
        return Path(env)
    return repo_root() / ".state"


def control_db_path() -> Path:
    env = os.environ.get("QUANT_LAB_CONTROL_DB")
    if env:
        return Path(env)
    return state_dir() / "control.db"


def results_dir() -> Path:
    env = os.environ.get("QUANT_LAB_RESULTS_DIR")
    if env:
        return Path(env)
    return state_dir() / "results"


def engine_ledger_path() -> Path | None:
    env = os.environ.get("QUANT_LAB_LEDGER_DB")
    return Path(env) if env else None


def kb_root() -> Path:
    return repo_root() / "knowledgebase"


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


# --------------------------------------------------------------------------
# Control DB
# --------------------------------------------------------------------------

_SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    created_utc TEXT NOT NULL,
    spec_json TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'queued',
    candidate_id TEXT NOT NULL,
    result_json TEXT,
    error TEXT
);
CREATE TABLE IF NOT EXISTS strategy_status (
    strategy_id TEXT PRIMARY KEY,
    status_sprint TEXT NOT NULL DEFAULT 'candidate',
    status_harvest TEXT NOT NULL DEFAULT 'candidate',
    verdict_sprint TEXT,
    verdict_harvest TEXT,
    last_job_id TEXT,
    updated_utc TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS chat_usage (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_utc TEXT NOT NULL,
    backend TEXT NOT NULL,
    model TEXT,
    prompt_tokens INTEGER,
    completion_tokens INTEGER,
    status TEXT NOT NULL,
    note TEXT
);
"""


def _connect_control() -> sqlite3.Connection:
    path = control_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.executescript(_SCHEMA)
    conn.commit()
    return conn


def log_chat_usage(
    backend: str,
    status: str,
    model: str | None = None,
    prompt_tokens: int | None = None,
    completion_tokens: int | None = None,
    note: str | None = None,
) -> None:
    with _connect_control() as conn:
        conn.execute(
            "INSERT INTO chat_usage (created_utc, backend, model, prompt_tokens,"
            " completion_tokens, status, note) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (_utc_now(), backend, model, prompt_tokens, completion_tokens, status, note),
        )
        conn.commit()


def list_chat_usage(limit: int = 50) -> list[dict]:
    with _connect_control() as conn:
        rows = conn.execute(
            "SELECT * FROM chat_usage ORDER BY id DESC LIMIT ?", (int(limit),)
        ).fetchall()
    return [dict(r) for r in rows]


# --------------------------------------------------------------------------
# Candidates
# --------------------------------------------------------------------------

def parse_frontmatter(text: str) -> tuple[dict, str]:
    """Return (frontmatter dict, body) for a candidate .md file."""
    if not text.startswith("---"):
        return {}, text
    end = text.find("\n---", 3)
    if end < 0:
        return {}, text
    fm = yaml.safe_load(text[3:end]) or {}
    body = text[end + 4:]
    if body.startswith("\n"):
        body = body[1:]
    return fm, body


def _candidate_entries() -> list[tuple[Path, str]]:
    """(path, review_state) for every candidate file.

    Top-level ``strategies/candidate/*.md`` are validator-passing
    (``ready``); ``_manual_review/*.md`` are the Phase 0 manual-review
    queue (``manual_review``). Both are real candidates in the registry
    (227 total); review_state is reported, never hidden.
    """
    cand_dir = repo_root() / "strategies" / "candidate"
    if not cand_dir.is_dir():
        return []
    entries: list[tuple[Path, str]] = []
    for p in sorted(cand_dir.glob("*.md")):
        if p.name not in _SKIP_CANDIDATE_NAMES:
            entries.append((p, "ready"))
    manual = cand_dir / "_manual_review"
    if manual.is_dir():
        for p in sorted(manual.glob("*.md")):
            if p.name not in _SKIP_CANDIDATE_NAMES:
                entries.append((p, "manual_review"))
    return entries


def _candidate_files() -> list[Path]:
    return [p for p, _ in _candidate_entries()]


def _candidate_summary(path: Path, fm: dict) -> dict:
    sprint = fm.get("sprint") or {}
    harvest = fm.get("harvest") or {}
    return {
        "strategy_id": fm.get("strategy_id") or path.stem,
        "family_id": fm.get("family_id"),
        "title": fm.get("title"),
        "symbol": fm.get("symbol"),
        "timeframe": fm.get("timeframe"),
        "direction": fm.get("direction"),
        "archetype": fm.get("archetype"),
        "engine": fm.get("engine"),
        "status": fm.get("status"),
        "sprint_target_rr": sprint.get("target_rr") if isinstance(sprint, dict) else None,
        "harvest_target_rr": harvest.get("target_rr") if isinstance(harvest, dict) else None,
        "path": str(path.relative_to(repo_root())),
    }


def _status_for(strategy_id: str) -> dict | None:
    with _connect_control() as conn:
        row = conn.execute(
            "SELECT * FROM strategy_status WHERE strategy_id = ?", (strategy_id,)
        ).fetchone()
    return dict(row) if row else None


def list_candidates() -> list[dict]:
    out = []
    for path, review_state in _candidate_entries():
        try:
            fm, _ = parse_frontmatter(path.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
        if not fm.get("strategy_id"):
            continue
        summary = _candidate_summary(path, fm)
        summary["review_state"] = review_state
        st = _status_for(summary["strategy_id"])
        summary["status_sprint"] = st["status_sprint"] if st else "candidate"
        summary["status_harvest"] = st["status_harvest"] if st else "candidate"
        summary["verdict_sprint"] = st["verdict_sprint"] if st else None
        summary["verdict_harvest"] = st["verdict_harvest"] if st else None
        out.append(summary)
    out.sort(key=lambda c: c["strategy_id"])
    return out


def get_candidate(strategy_id: str) -> dict:
    """Full candidate record. Raises KeyError when unknown."""
    for path, review_state in _candidate_entries():
        if path.stem == strategy_id:
            fm, body = parse_frontmatter(path.read_text(encoding="utf-8", errors="replace"))
            return {
                "strategy_id": fm.get("strategy_id") or path.stem,
                "path": str(path.relative_to(repo_root())),
                "frontmatter": fm,
                "body": body,
                "status": _status_for(fm.get("strategy_id") or path.stem),
                "review_state": review_state,
            }
        try:
            fm, body = parse_frontmatter(path.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
        if fm.get("strategy_id") == strategy_id:
            return {
                "strategy_id": strategy_id,
                "path": str(path.relative_to(repo_root())),
                "frontmatter": fm,
                "body": body,
                "status": _status_for(strategy_id),
                "review_state": review_state,
            }
    raise KeyError(f"unknown candidate: {strategy_id}")


def candidate_path(strategy_id: str) -> Path:
    cand = get_candidate(strategy_id)
    return repo_root() / cand["path"]


# --------------------------------------------------------------------------
# Jobs / validation runner
# --------------------------------------------------------------------------

def create_job(jobspec: dict) -> str:
    """Validate the candidate exists and insert a queued job. Returns job id.

    Owner gate (plan §42): validation executes only on explicit owner
    instruction, one candidate at a time. Every job spec — API, MCP, or
    chat-proposed — must carry ``owner_approved: true``; anything else
    is rejected here, fail-closed, before any job row exists.
    """
    if jobspec.get("owner_approved") is not True:
        raise ValueError(
            "owner_approved=true is required: validation runs execute only "
            "on explicit owner instruction (plan §42)"
        )
    candidate_id = jobspec.get("candidate_id")
    if not candidate_id:
        raise ValueError("jobspec.candidate_id is required")
    get_candidate(candidate_id)  # fail-closed: unknown candidate -> KeyError
    job_id = uuid.uuid4().hex[:16]
    with _connect_control() as conn:
        conn.execute(
            "INSERT INTO jobs (id, created_utc, spec_json, status, candidate_id)"
            " VALUES (?, ?, ?, 'queued', ?)",
            (job_id, _utc_now(), json.dumps(jobspec, sort_keys=True), candidate_id),
        )
        conn.commit()
    return job_id


def _set_job_status(job_id: str, status: str, result: dict | None = None,
                    error: str | None = None) -> None:
    with _connect_control() as conn:
        conn.execute(
            "UPDATE jobs SET status = ?, result_json = ?, error = ? WHERE id = ?",
            (
                status,
                json.dumps(result, sort_keys=True) if result is not None else None,
                error,
                job_id,
            ),
        )
        conn.commit()


def run_dual_track_subprocess(candidate_file: Path, out_dir: Path,
                              jobspec: dict) -> subprocess.CompletedProcess:
    """Invoke tools/run_dual_track.py. Monkeypatchable in tests.

    Environment passthrough: QUANT_LAB_ROOT (repo root) and
    QUANT_LAB_DATA_DIR (if set) are forwarded; QUANT_LAB_LEDGER_DB, when
    set, selects one shared engine ledger via ``--ledger``.
    """
    cmd = [
        sys.executable,
        str(repo_root() / "tools" / "run_dual_track.py"),
        "--candidate", str(candidate_file),
        "--out", str(out_dir),
    ]
    # Variant overrides from the job spec (§41): without these every API
    # variant would silently run the candidate's native config.
    if jobspec.get("order_type"):
        cmd += ["--order-type", str(jobspec["order_type"])]
    if jobspec.get("limit_tif_bars") is not None:
        cmd += ["--limit-tif-bars", str(int(jobspec["limit_tif_bars"]))]
    if jobspec.get("direction_mode"):
        cmd += ["--direction-mode", str(jobspec["direction_mode"])]
    for sib in jobspec.get("sibling_instruments") or []:
        cmd += ["--sibling", str(sib)]
    ledger = engine_ledger_path()
    if ledger is not None:
        cmd += ["--ledger", str(ledger)]
    env = dict(os.environ)
    env["QUANT_LAB_ROOT"] = str(repo_root())
    if os.environ.get("QUANT_LAB_DATA_DIR"):
        env["QUANT_LAB_DATA_DIR"] = os.environ["QUANT_LAB_DATA_DIR"]
    return subprocess.run(cmd, capture_output=True, text=True, env=env)


def _read_json(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _upsert_strategy_status(strategy_id: str, job_id: str,
                            scorecards: dict[str, dict | None],
                            tracks: list[str]) -> dict:
    """Copy per-track status/verdict from scorecards verbatim (no computation)."""
    existing = _status_for(strategy_id) or {
        "status_sprint": "candidate",
        "status_harvest": "candidate",
        "verdict_sprint": None,
        "verdict_harvest": None,
    }
    merged = dict(existing)
    for track in tracks:
        sc = scorecards.get(track)
        if sc is None:
            continue
        status = sc.get(f"status_{track}")
        verdict = sc.get(f"verdict_{track}")
        if status in VALID_STATUSES:
            merged[f"status_{track}"] = status
        if verdict is not None:
            merged[f"verdict_{track}"] = verdict
    with _connect_control() as conn:
        conn.execute(
            "INSERT INTO strategy_status (strategy_id, status_sprint, status_harvest,"
            " verdict_sprint, verdict_harvest, last_job_id, updated_utc)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)"
            " ON CONFLICT(strategy_id) DO UPDATE SET"
            " status_sprint=excluded.status_sprint,"
            " status_harvest=excluded.status_harvest,"
            " verdict_sprint=excluded.verdict_sprint,"
            " verdict_harvest=excluded.verdict_harvest,"
            " last_job_id=excluded.last_job_id,"
            " updated_utc=excluded.updated_utc",
            (
                strategy_id,
                merged["status_sprint"],
                merged["status_harvest"],
                merged["verdict_sprint"],
                merged["verdict_harvest"],
                job_id,
                _utc_now(),
            ),
        )
        conn.commit()
    return _status_for(strategy_id) or merged


def run_job(job_id: str) -> dict:
    """Execute one queued job synchronously (API calls this in a thread)."""
    job = get_job(job_id)
    jobspec = job["spec"]
    candidate_id = job["candidate_id"]
    tracks = jobspec.get("tracks") or list(TRACKS)
    tracks = [t for t in tracks if t in TRACKS] or list(TRACKS)

    _set_job_status(job_id, "running")
    out_dir = results_dir() / job_id
    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        cand_file = candidate_path(candidate_id)
        proc = run_dual_track_subprocess(cand_file, out_dir, jobspec)
        if proc.returncode != 0:
            raise RuntimeError(
                f"run_dual_track exited {proc.returncode}: "
                f"{(proc.stderr or proc.stdout or '').strip()[:2000]}"
            )
        cand_out = out_dir / candidate_id
        scorecards = {
            t: _read_json(cand_out / f"scorecard.{t}.json") for t in TRACKS
        }
        missing = [t for t in tracks if scorecards.get(t) is None]
        if missing:
            raise RuntimeError(f"runner produced no scorecard for track(s): {missing}")
        summary = _read_json(cand_out / "dual_track_summary.json")
        status = _upsert_strategy_status(candidate_id, job_id, scorecards, tracks)
        result = {
            "job_id": job_id,
            "candidate_id": candidate_id,
            "out_dir": str(out_dir),
            "tracks": tracks,
            "scorecards": scorecards,
            "summary": summary,
            "strategy_status": status,
        }
        _set_job_status(job_id, "done", result=result)
        return result
    except Exception as exc:  # fail-closed: record, never fabricate a verdict
        _set_job_status(job_id, "failed", error=f"{type(exc).__name__}: {exc}")
        raise


def submit_validation(jobspec: dict) -> dict:
    """Create + run a validation job synchronously; return the job record."""
    job_id = create_job(jobspec)
    try:
        run_job(job_id)
    except Exception:
        pass  # failure already recorded on the job row
    return get_job(job_id)


def get_job(job_id: str) -> dict:
    with _connect_control() as conn:
        row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
    if row is None:
        raise KeyError(f"unknown job: {job_id}")
    job = dict(row)
    job["spec"] = json.loads(job.pop("spec_json") or "{}")
    raw_result = job.pop("result_json")
    job["result"] = json.loads(raw_result) if raw_result else None
    return job


def list_jobs(limit: int = 50) -> list[dict]:
    with _connect_control() as conn:
        rows = conn.execute(
            "SELECT * FROM jobs ORDER BY created_utc DESC, id DESC LIMIT ?",
            (int(limit),),
        ).fetchall()
    out = []
    for row in rows:
        job = dict(row)
        job["spec"] = json.loads(job.pop("spec_json") or "{}")
        raw_result = job.pop("result_json")
        job["result"] = json.loads(raw_result) if raw_result else None
        out.append(job)
    return out


def get_run_artifacts(job_id: str) -> dict:
    """Artifact paths + scorecard JSON contents for a finished job."""
    job = get_job(job_id)
    out_dir = results_dir() / job_id
    candidate_id = job["candidate_id"]
    cand_out = out_dir / candidate_id
    artifacts: dict[str, dict] = {}
    for track in TRACKS:
        entry = {}
        for kind, fname in (
            ("dossier", f"dossier.{track}.md"),
            ("scorecard", f"scorecard.{track}.json"),
            ("result", f"result.{track}.json"),
        ):
            p = cand_out / fname
            entry[kind] = {"path": str(p), "exists": p.is_file()}
            if kind == "scorecard" and p.is_file():
                entry[kind]["content"] = _read_json(p)
        artifacts[track] = entry
    summary_path = cand_out / "dual_track_summary.json"
    return {
        "job_id": job_id,
        "candidate_id": candidate_id,
        "job_status": job["status"],
        "out_dir": str(out_dir),
        "artifacts": artifacts,
        "summary": _read_json(summary_path) if summary_path.is_file() else None,
        "summary_path": str(summary_path),
    }


def get_strategy_status(strategy_id: str) -> dict | None:
    return _status_for(strategy_id)


def list_strategy_status() -> list[dict]:
    with _connect_control() as conn:
        rows = conn.execute(
            "SELECT * FROM strategy_status ORDER BY strategy_id"
        ).fetchall()
    return [dict(r) for r in rows]


def get_dossier(job_id: str, track: str) -> dict:
    """Dossier markdown text for one track of a job (viewer endpoint)."""
    if track not in TRACKS:
        raise ValueError(f"track must be one of {TRACKS}")
    job = get_job(job_id)  # KeyError when unknown
    path = results_dir() / job_id / job["candidate_id"] / f"dossier.{track}.md"
    exists = path.is_file()
    return {
        "job_id": job_id,
        "candidate_id": job["candidate_id"],
        "track": track,
        "path": str(path),
        "exists": exists,
        "content": path.read_text(encoding="utf-8", errors="replace") if exists else None,
    }


def kb_md_count() -> int:
    root = kb_root()
    if not root.is_dir():
        return 0
    return sum(1 for _ in root.rglob("*.md"))


def overview(commit: str | None = None) -> dict:
    """Dashboard overview: counts copied from files/DBs, nothing computed
    beyond counting rows and files."""
    candidates = list_candidates()
    by_sprint: dict[str, int] = {}
    by_harvest: dict[str, int] = {}
    for c in candidates:
        by_sprint[c["status_sprint"]] = by_sprint.get(c["status_sprint"], 0) + 1
        by_harvest[c["status_harvest"]] = by_harvest.get(c["status_harvest"], 0) + 1
    with _connect_control() as conn:
        job_rows = conn.execute(
            "SELECT status, COUNT(*) AS n FROM jobs GROUP BY status"
        ).fetchall()
    jobs_by_status = {r["status"]: r["n"] for r in job_rows}
    ledger = ledger_summary(recent_limit=0)
    return {
        "commit": commit,
        "generated_utc": _utc_now(),
        "candidates": {
            "total": len(candidates),
            "ready": sum(1 for c in candidates if c["review_state"] == "ready"),
            "manual_review": sum(
                1 for c in candidates if c["review_state"] == "manual_review"
            ),
            "by_status_sprint": by_sprint,
            "by_status_harvest": by_harvest,
        },
        "kb": {"md_files": kb_md_count()},
        "jobs": {"total": sum(jobs_by_status.values()), "by_status": jobs_by_status},
        "ledger": {"tables": ledger.get("tables", {}), "note": ledger.get("note")},
    }


# --------------------------------------------------------------------------
# Engine ledger (read-only)
# --------------------------------------------------------------------------

def ledger_summary(recent_limit: int = 10) -> dict:
    """Counts per engine-ledger table + recent verdicts (sqlite3 ro mode)."""
    path = engine_ledger_path()
    if path is None:
        return {"ledger_db": None, "tables": {}, "recent_verdicts": [],
                "note": "QUANT_LAB_LEDGER_DB not set"}
    if not path.is_file():
        return {"ledger_db": str(path), "tables": {}, "recent_verdicts": [],
                "note": "ledger file missing"}
    uri = f"file:{path}?mode=ro"
    conn = sqlite3.connect(uri, uri=True, timeout=30.0)
    try:
        conn.row_factory = sqlite3.Row
        existing = {
            r[0] for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        tables = {}
        for table in ENGINE_LEDGER_TABLES:
            if table in existing:
                tables[table] = conn.execute(
                    f"SELECT COUNT(*) FROM {table}"  # noqa: S608 - fixed allowlist
                ).fetchone()[0]
            else:
                tables[table] = None
        recent = []
        if "verdicts" in existing:
            recent = [
                dict(r) for r in conn.execute(
                    "SELECT * FROM verdicts ORDER BY id DESC LIMIT ?",
                    (int(recent_limit),),
                ).fetchall()
            ]
        return {"ledger_db": str(path), "tables": tables, "recent_verdicts": recent}
    finally:
        conn.close()


# --------------------------------------------------------------------------
# Knowledgebase
# --------------------------------------------------------------------------

def kb_search(query: str, limit: int = 10, type_filter: str = "all") -> dict:
    """Run tools/kb_query.py and parse its JSON contract."""
    cmd = [
        sys.executable,
        str(repo_root() / "tools" / "kb_query.py"),
        "--query", query,
        "--limit", str(int(limit)),
        "--type", type_filter,
    ]
    env = dict(os.environ)
    env["QUANT_LAB_ROOT"] = str(repo_root())
    proc = subprocess.run(cmd, capture_output=True, text=True, env=env)
    if proc.returncode != 0:
        raise RuntimeError(
            f"kb_query exited {proc.returncode}: {(proc.stderr or '').strip()[:2000]}"
        )
    return json.loads(proc.stdout)


def kb_get(rel_path: str) -> dict:
    """Read one KB file. Path-traversal safe: must stay inside the KB root."""
    root = kb_root().resolve()
    target = (root / rel_path).resolve()
    if root not in target.parents and target != root:
        raise ValueError(f"path escapes knowledgebase root: {rel_path!r}")
    if not target.is_file():
        raise KeyError(f"KB entry not found: {rel_path}")
    return {
        "path": str(target.relative_to(root)),
        "content": target.read_text(encoding="utf-8", errors="replace"),
    }


def kb_capture(payload: dict) -> dict:
    """Stage-A capture via tools/kb_capture.py (its real argparse flags)."""
    cmd = [sys.executable, str(repo_root() / "tools" / "kb_capture.py")]
    flag_map = {
        "text": "--text",
        "file": "--file",
        "url": "--url",
        "transcript_file": "--transcript-file",
        "title": "--title",
        "source_type": "--source-type",
        "source_id": "--source-id",
        "author": "--author",
        "channel": "--channel",
    }
    for key, flag in flag_map.items():
        if payload.get(key) is not None:
            cmd += [flag, str(payload[key])]
    if payload.get("tags"):
        cmd += ["--tags", *[str(t) for t in payload["tags"]]]
    for key, flag in (("strategy_id", "--strategy-id"),
                      ("hypothesis_id", "--hypothesis-id")):
        value = payload.get(key)
        if value is None:
            continue
        values = value if isinstance(value, list) else [value]
        for v in values:
            cmd += [flag, str(v)]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    return {
        "returncode": proc.returncode,
        "stdout": proc.stdout.strip(),
        "stderr": proc.stderr.strip(),
        "ok": proc.returncode == 0,
    }
