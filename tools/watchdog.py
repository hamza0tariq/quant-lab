#!/usr/bin/env python3
"""Watchdog: keep quantlab-api / quantlab-mcp alive (Phase 5).

Checks ``systemctl is-active`` for both units plus ``GET /health`` on the API
(bind IP from ``$QUANT_LAB_BIND``, port 8765). When a unit is unhealthy it runs
``sudo systemctl restart <unit>``, re-checks, and appends one log line per
action to ``~/quant-lab-status/watchdog.log`` (``$QUANT_LAB_STATUS_DIR``
overrides the directory).

Exit 0 when everything is healthy (after any restart), nonzero when a unit is
still down after a restart attempt. Healthy runs write nothing (the 15-minute
timer would otherwise fill the log); only actions/failures are logged.

Scope: service liveness only. This tool never runs validations, never touches
candidates or the ledger (owner gate §42). Stdlib only.

Usage:
  python tools/watchdog.py [--status-dir DIR]
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

UNITS = ("quantlab-api.service", "quantlab-mcp.service")
API_UNIT = "quantlab-api.service"
HEALTH_PORT = 8765
RESTART_SETTLE_SECONDS = 5


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def systemctl_is_active(unit: str) -> str:
    try:
        proc = subprocess.run(["systemctl", "is-active", unit],
                              capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.TimeoutExpired):
        return "unavailable"
    return (proc.stdout or "").strip() or "unknown"


def health_ok(bind: str | None, port: int = HEALTH_PORT,
              timeout: float = 10.0) -> bool:
    url = f"http://{bind or '127.0.0.1'}:{port}/health"
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            return resp.status == 200
    except (urllib.error.URLError, OSError, ValueError):
        return False


def restart_unit(unit: str) -> subprocess.CompletedProcess:
    """`sudo systemctl restart <unit>`. Monkeypatchable in tests."""
    return subprocess.run(["sudo", "systemctl", "restart", unit],
                          capture_output=True, text=True, timeout=120)


def unit_healthy(unit: str, bind: str | None) -> bool:
    if systemctl_is_active(unit) != "active":
        return False
    if unit == API_UNIT:
        return health_ok(bind)
    return True


def _log(status_dir: Path, message: str) -> None:
    line = f"{_now()} {message}"
    print(line, flush=True)
    try:
        status_dir.mkdir(parents=True, exist_ok=True)
        with open(status_dir / "watchdog.log", "a", encoding="utf-8") as fh:
            fh.write(line + "\n")
    except OSError:
        pass


def run(status_dir: Path, bind: str | None,
        settle_seconds: float = RESTART_SETTLE_SECONDS) -> int:
    """Check all units; restart the unhealthy ones. 0 = healthy at the end."""
    still_down = []
    for unit in UNITS:
        if unit_healthy(unit, bind):
            continue
        state = systemctl_is_active(unit)
        _log(status_dir, f"{unit} unhealthy (is-active={state}); restarting")
        try:
            proc = restart_unit(unit)
            if proc.returncode != 0:
                _log(status_dir,
                     f"{unit} restart FAILED (exit {proc.returncode}): "
                     f"{(proc.stderr or proc.stdout).strip()[-300:]}")
                still_down.append(unit)
                continue
        except (OSError, subprocess.TimeoutExpired) as exc:
            _log(status_dir, f"{unit} restart FAILED: {exc}")
            still_down.append(unit)
            continue
        if settle_seconds:
            time.sleep(settle_seconds)
        if unit_healthy(unit, bind):
            _log(status_dir, f"{unit} recovered after restart")
        else:
            _log(status_dir, f"{unit} STILL DOWN after restart")
            still_down.append(unit)
    return 1 if still_down else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--status-dir",
                    default=os.environ.get("QUANT_LAB_STATUS_DIR")
                    or str(Path.home() / "quant-lab-status"))
    args = ap.parse_args(argv)
    return run(Path(args.status_dir), os.environ.get("QUANT_LAB_BIND"))


if __name__ == "__main__":
    raise SystemExit(main())
