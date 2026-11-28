#!/usr/bin/env python3
"""Daily status summary for the quant lab VM (Phase 5).

Writes ``$QUANT_LAB_STATUS_DIR/YYYY-MM-DD.md`` (default ``~/quant-lab-status``)
plus ``latest.md`` with:

- UTC timestamp
- ``systemctl is-active`` for quantlab-api / quantlab-mcp and the lab timers
- ``GET /health`` on the API (bind IP from ``$QUANT_LAB_BIND``, port 8765;
  /health needs no auth header)
- control + engine-ledger DB table row counts (sqlite3 read-only ``mode=ro``;
  control DB resolved exactly like ``control_plane.core``:
  ``$QUANT_LAB_CONTROL_DB`` else ``$QUANT_LAB_STATE_DIR/control.db`` else
  ``<repo>/.state/control.db``; ledger from ``$QUANT_LAB_LEDGER_DB``)
- knowledgebase ``*.md`` count, candidate count
- disk usage (shutil.disk_usage), RAM (/proc/meminfo)
- most recent export dir name under ``$QUANT_LAB_EXPORT_DIR``

Env values are used only to locate things; secrets are never printed (only
non-secret facts like counts, states, and paths appear in the report).
Missing systemctl / DBs / API degrade to explicit "unavailable" lines —
the report is still written (fail-closed reporting, never a crash).

Read-only: no validations, no status changes (owner gate §42). Stdlib only.

Usage:
  python tools/status_summary.py [--status-dir DIR] [--repo DIR]
"""

from __future__ import annotations

import argparse
import os
import shutil
import sqlite3
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

SERVICES = ("quantlab-api.service", "quantlab-mcp.service")
TIMERS = ("quantlab-export.timer", "quantlab-audit.timer",
          "quantlab-kb-reindex.timer", "quantlab-intake.timer",
          "quantlab-status.timer", "quantlab-watchdog.timer")
ENGINE_LEDGER_TABLES = ("epochs", "families", "trials", "stage_results",
                        "vault_accesses", "trial_evaluations", "verdicts")
CONTROL_TABLES = ("jobs", "strategy_status", "chat_usage")
_SKIP_CANDIDATE_NAMES = {"README.md", "conversion_report.md",
                         "validation_report.md", "TRIAGE_REPORT.md"}


def systemctl_is_active(unit: str) -> str:
    """`systemctl is-active <unit>`; 'unavailable' when systemctl is absent."""
    try:
        proc = subprocess.run(["systemctl", "is-active", unit],
                              capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.TimeoutExpired):
        return "unavailable"
    out = (proc.stdout or "").strip()
    return out or "unknown"


def health_check(bind: str | None, port: int = 8765,
                 timeout: float = 10.0) -> dict:
    """GET /health. Returns {url, status} with status an int or error text."""
    host = bind or "127.0.0.1"
    url = f"http://{host}:{port}/health"
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            return {"url": url, "status": resp.status}
    except urllib.error.HTTPError as exc:
        return {"url": url, "status": exc.code}
    except (urllib.error.URLError, OSError, ValueError) as exc:
        return {"url": url, "status": f"unreachable ({exc})"}


def table_counts(db_path: Path | None, tables: tuple[str, ...]) -> dict:
    """Row counts per table via sqlite3 read-only URI. Missing -> note."""
    if db_path is None:
        return {"path": None, "tables": {}, "note": "env not set"}
    if not Path(db_path).is_file():
        return {"path": str(db_path), "tables": {}, "note": "file missing"}
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=15.0)
    try:
        existing = {r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        counts = {}
        for table in tables:
            if table in existing:
                counts[table] = conn.execute(
                    f"SELECT COUNT(*) FROM {table}"  # noqa: S608 - fixed allowlist
                ).fetchone()[0]
            else:
                counts[table] = None
        return {"path": str(db_path), "tables": counts, "note": None}
    except sqlite3.Error as exc:
        return {"path": str(db_path), "tables": {}, "note": f"error: {exc}"}
    finally:
        conn.close()


def control_db_path(repo: Path) -> Path:
    """Same resolution as control_plane.core.control_db_path (no yaml import)."""
    env = os.environ.get("QUANT_LAB_CONTROL_DB")
    if env:
        return Path(env)
    state = os.environ.get("QUANT_LAB_STATE_DIR")
    if state:
        return Path(state) / "control.db"
    return repo / ".state" / "control.db"


def kb_md_count(repo: Path) -> int:
    root = repo / "knowledgebase"
    if not root.is_dir():
        return 0
    return sum(1 for p in root.rglob("*.md") if "graphify-out" not in p.parts)


def candidate_count(repo: Path) -> int:
    """Mirror control_plane.core._candidate_entries counting (files only)."""
    cand_dir = repo / "strategies" / "candidate"
    if not cand_dir.is_dir():
        return 0
    n = sum(1 for p in cand_dir.glob("*.md")
            if p.name not in _SKIP_CANDIDATE_NAMES)
    manual = cand_dir / "_manual_review"
    if manual.is_dir():
        n += sum(1 for p in manual.glob("*.md")
                 if p.name not in _SKIP_CANDIDATE_NAMES)
    return n


def ram_info() -> dict:
    info = {}
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            key, _, rest = line.partition(":")
            if key in ("MemTotal", "MemAvailable"):
                info[key] = int(rest.split()[0])  # KiB
    except (OSError, ValueError, IndexError):
        return {}
    return info


def last_export_name(export_dir: Path | None) -> str | None:
    if export_dir is None or not Path(export_dir).is_dir():
        return None
    names = sorted(p.name for p in Path(export_dir).iterdir() if p.is_dir())
    return names[-1] if names else None


def collect(repo: Path) -> dict:
    """Gather every fact for the report. Pure reads; injectable in tests."""
    ledger_env = os.environ.get("QUANT_LAB_LEDGER_DB")
    export_env = os.environ.get("QUANT_LAB_EXPORT_DIR")
    disk = shutil.disk_usage(repo if repo.is_dir() else Path.home())
    return {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "services": {u: systemctl_is_active(u) for u in SERVICES},
        "timers": {u: systemctl_is_active(u) for u in TIMERS},
        "health": health_check(os.environ.get("QUANT_LAB_BIND")),
        "control_db": table_counts(control_db_path(repo), CONTROL_TABLES),
        "ledger_db": table_counts(
            Path(ledger_env) if ledger_env else None, ENGINE_LEDGER_TABLES),
        "kb_md_files": kb_md_count(repo),
        "candidates": candidate_count(repo),
        "disk": {"total": disk.total, "used": disk.used, "free": disk.free},
        "ram_kib": ram_info(),
        "last_export": last_export_name(
            Path(export_env) if export_env else None),
    }


def _gib(n_bytes: float) -> str:
    return f"{n_bytes / (1024 ** 3):.2f} GiB"


def render_markdown(data: dict) -> str:
    lines = [
        "# Quant Lab status",
        "",
        f"- Generated (UTC): {data['generated_utc']}",
        "",
        "## Services",
        "",
        "| Unit | State |",
        "|---|---|",
    ]
    for unit, state in data["services"].items():
        lines.append(f"| {unit} | {state} |")
    for unit, state in data["timers"].items():
        lines.append(f"| {unit} | {state} |")
    health = data["health"]
    lines += [
        "",
        "## API health",
        "",
        f"- GET {health['url']} -> {health['status']}",
        "",
        "## Databases (read-only row counts)",
        "",
    ]
    for label, key in (("Control DB", "control_db"),
                       ("Engine ledger", "ledger_db")):
        entry = data[key]
        lines.append(f"### {label}")
        lines.append("")
        if entry["note"]:
            lines.append(f"- {entry['note']} (path: {entry['path']})")
        else:
            lines.append(f"- Path: `{entry['path']}`")
            for table, count in entry["tables"].items():
                lines.append(f"- {table}: {count}")
        lines.append("")
    disk = data["disk"]
    ram = data["ram_kib"]
    ram_line = (f"MemTotal {_gib(ram['MemTotal'] * 1024)}, "
                f"MemAvailable {_gib(ram['MemAvailable'] * 1024)}"
                if ram else "unavailable")
    lines += [
        "## Content",
        "",
        f"- Knowledgebase markdown files: {data['kb_md_files']}",
        f"- Candidate files: {data['candidates']}",
        f"- Last export: {data['last_export'] or 'none'}",
        "",
        "## Host",
        "",
        f"- Disk: {_gib(disk['used'])} used / {_gib(disk['total'])} total "
        f"({_gib(disk['free'])} free)",
        f"- RAM: {ram_line}",
        "",
    ]
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--status-dir",
                    default=os.environ.get("QUANT_LAB_STATUS_DIR")
                    or str(Path.home() / "quant-lab-status"))
    ap.add_argument("--repo", default=os.environ.get("QUANT_LAB_ROOT")
                    or str(REPO))
    args = ap.parse_args(argv)

    status_dir = Path(args.status_dir)
    status_dir.mkdir(parents=True, exist_ok=True)
    data = collect(Path(args.repo))
    markdown = render_markdown(data)
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    dated = status_dir / f"{day}.md"
    dated.write_text(markdown, encoding="utf-8")
    (status_dir / "latest.md").write_text(markdown, encoding="utf-8")
    print(f"status written: {dated}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
