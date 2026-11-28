#!/usr/bin/env python3
"""Read-only weekly audit: recompute stored run metrics, flag drift (Phase 5).

For every run directory under the results dir (``$QUANT_LAB_RESULTS_DIR`` or
``--results-dir``), loads each ``result.<track>.json`` + ``scorecard.<track>.json``
pair and verifies, using ONLY the numbers already stored in those files:

1. Identity checks inside ``result.metrics`` (the deterministic engine's own
   outputs): ``mean_R ~= net_sum_r / total_trades``,
   ``stress_1_5x_mean_R ~= mean_R - 0.5 * cost_per_trade_r`` (1.5x cost stress),
   CI ordering ``ci_lower <= mean_R <= ci_upper``, ``win_rate`` in [0, 1],
   ``win_rate == 0`` implies ``profit_factor == 0``,
   ``mfe_horizon.total_trades_profiled == total_trades``, and the directional
   (long/short) breakdown sums to the totals (loose 2% tolerance: the engine
   measures directions separately, so the partition is not exact).
2. Cross-checks ``scorecard.metrics_oos`` against ``result.metrics`` for every
   non-null field (profit_factor, win_rate, expectancy_r <-> mean_R,
   expectancy_ci95_lower_r <-> ci_lower, trades <-> total_trades). The runner
   (tools/run_dual_track.py ``fill_scorecard``) copies these verbatim, so any
   mismatch is drift.
3. Provenance: ``descriptor_hash`` result == scorecard, ``strategy_id`` equal,
   ``data_checksum`` / ``seed`` / ``code_commit`` present in the scorecard,
   ``seed`` == ``metrics.bootstrap_seed`` when both exist.
4. Verdict consistency with the scorecard ``gates`` block (template schema in
   docs/templates/scorecard.<track>.json; gate values are true/false/null,
   null = not evaluated): any gate ``false`` forbids a QUALIFIED verdict, and
   a QUALIFIED verdict forbids any gate ``false``. ``verdict_<track>`` and
   ``status_<track>`` must match the mapping the runner applies to
   ``result.final_label`` (QUALIFIED -> ``QUALIFIED-<TRACK>``/qualified,
   RETIRED -> retired, REJECTED/INVALID -> rejected, else candidate).

Writes a JSON + Markdown drift report to ``--out-dir`` (default:
``$QUANT_LAB_STATE_DIR/audit`` else ``~/quant-lab-status/audit``). Exit 0 when
clean, 1 when drift is found, 2 on usage/IO errors (fail-closed).

READ-ONLY by construction: this tool never writes to the ledger, the results
tree, or candidate files, and never runs a validation (owner gate §42).

Stdlib only. Usage:
  python tools/audit_recompute.py [--results-dir DIR] [--out-dir DIR]
                                  [--limit N] [--abs-tol X] [--rel-tol X]
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

TRACKS = ("sprint", "harvest")

# scorecard.metrics_oos field -> result.metrics key (runner alias map,
# tools/run_dual_track.py fill_scorecard).
OOS_TO_RESULT = {
    "profit_factor": "profit_factor",
    "win_rate": "win_rate",
    "expectancy_r": "mean_R",
    "expectancy_ci95_lower_r": "ci_lower",
    "trades": "total_trades",
}


def _close(a, b, abs_tol: float, rel_tol: float) -> bool:
    try:
        fa, fb = float(a), float(b)
    except (TypeError, ValueError):
        return a == b
    return abs(fa - fb) <= max(abs_tol, rel_tol * max(abs(fa), abs(fb)))


def _expected_verdict_status(final_label: str, track: str) -> tuple[str, str]:
    """Mirror tools/run_dual_track.py fill_scorecard exactly."""
    label = final_label or "UNKNOWN"
    verdict = f"QUALIFIED-{track.upper()}" if label == "QUALIFIED" else label
    status = (
        "qualified" if label == "QUALIFIED"
        else "retired" if label == "RETIRED"
        else "rejected" if label in ("REJECTED", "INVALID")
        else "candidate"
    )
    return verdict, status


def _finding(run: str, track: str, check: str, detail: str,
             severity: str = "drift") -> dict:
    return {"run": run, "track": track, "check": check,
            "detail": detail, "severity": severity}


def audit_track(run_label: str, track: str, result: dict | None,
                scorecard: dict | None, abs_tol: float,
                rel_tol: float) -> list[dict]:
    """All checks for one (run, track) pair. Pure: dicts in, findings out."""
    findings: list[dict] = []

    def drift(check, detail):
        findings.append(_finding(run_label, track, check, detail, "drift"))

    def note(check, detail):
        findings.append(_finding(run_label, track, check, detail, "note"))

    if result is None:
        drift("missing_result", f"result.{track}.json missing or unparseable")
        return findings
    if scorecard is None:
        drift("missing_scorecard",
              f"scorecard.{track}.json missing or unparseable")
        return findings

    metrics = result.get("metrics") or {}
    # An INVALID run (e.g. PIPELINE_EXCEPTION before any hashing) legitimately
    # has no descriptor/provenance; missing provenance there is a note, while
    # a *mismatch* between present values is always drift.
    invalid_run = (result.get("final_label") or "") == "INVALID"
    missing = note if invalid_run else drift

    # --- provenance -----------------------------------------------------
    if result.get("strategy_id") != scorecard.get("strategy_id"):
        drift("strategy_id_mismatch",
              f"result={result.get('strategy_id')!r} "
              f"scorecard={scorecard.get('strategy_id')!r}")
    r_hash, s_hash = result.get("descriptor_hash"), scorecard.get("descriptor_hash")
    if not r_hash or not s_hash:
        missing("descriptor_hash_missing",
                f"result={r_hash!r} scorecard={s_hash!r}")
    elif r_hash != s_hash:
        drift("descriptor_hash_mismatch",
              f"result={r_hash} scorecard={s_hash}")
    for field in ("data_checksum", "seed", "code_commit"):
        if scorecard.get(field) in (None, ""):
            missing(f"{field}_missing", f"scorecard.{field} is null/empty")
    boot_seed = metrics.get("bootstrap_seed")
    if boot_seed is not None and scorecard.get("seed") is not None \
            and int(boot_seed) != int(scorecard["seed"]):
        drift("seed_mismatch",
              f"scorecard.seed={scorecard['seed']} "
              f"metrics.bootstrap_seed={boot_seed}")

    # --- identities inside result.metrics -------------------------------
    trades = metrics.get("total_trades")
    net = metrics.get("net_sum_r")
    mean_r = metrics.get("mean_R")
    if trades and net is not None and mean_r is not None:
        recomputed = float(net) / float(trades)
        if not _close(recomputed, mean_r, abs_tol, rel_tol):
            drift("mean_r_identity",
                  f"net_sum_r/total_trades={recomputed:.6f} != mean_R={mean_r}")
    cost = metrics.get("cost_per_trade_r")
    stress = metrics.get("stress_1_5x_mean_R")
    if mean_r is not None and cost is not None and stress is not None:
        recomputed = float(mean_r) - 0.5 * float(cost)
        if not _close(recomputed, stress, abs_tol, rel_tol):
            drift("stress_identity",
                  f"mean_R-0.5*cost_per_trade_r={recomputed:.6f} "
                  f"!= stress_1_5x_mean_R={stress}")
    lo, hi = metrics.get("ci_lower"), metrics.get("ci_upper")
    if None not in (lo, hi, mean_r):
        if not (float(lo) <= float(mean_r) <= float(hi)):
            drift("ci_ordering",
                  f"ci_lower={lo} mean_R={mean_r} ci_upper={hi}")
    wr = metrics.get("win_rate")
    pf = metrics.get("profit_factor")
    if wr is not None and not (0.0 <= float(wr) <= 1.0):
        drift("win_rate_range", f"win_rate={wr} outside [0, 1]")
    if wr is not None and float(wr) == 0.0 and pf is not None and float(pf) != 0.0:
        drift("win_rate_zero_pf",
              f"win_rate=0 but profit_factor={pf}")
    mfe = metrics.get("mfe_horizon") or {}
    profiled = mfe.get("total_trades_profiled")
    if profiled is not None and trades is not None and int(profiled) != int(trades):
        drift("mfe_trades_identity",
              f"mfe_horizon.total_trades_profiled={profiled} "
              f"!= total_trades={trades}")
    breakdown = metrics.get("directional_breakdown") or {}
    sides = [breakdown.get(s) or {} for s in ("long", "short")]
    if all(s.get("status") == "MEASURED" for s in sides) and trades:
        side_trades = sum(int(s.get("trades") or 0) for s in sides)
        # Engine measures directions separately; partition is approximate.
        if not _close(side_trades, trades, 0.0, 0.02):
            drift("directional_trades_sum",
                  f"long+short trades={side_trades} vs total_trades={trades} "
                  f"(>2% apart)")
        if net is not None:
            side_net = sum(float(s.get("net_sum_R") or 0.0) for s in sides)
            if not _close(side_net, net, abs_tol, 0.02):
                drift("directional_net_sum",
                      f"long+short net_sum_R={side_net:.4f} vs "
                      f"net_sum_r={net} (>2% apart)")

    # --- scorecard.metrics_oos vs result.metrics ------------------------
    mo = scorecard.get("metrics_oos") or {}
    for oos_field, result_key in OOS_TO_RESULT.items():
        oos_val = mo.get(oos_field)
        if oos_val is None:
            continue
        res_val = metrics.get(result_key)
        if res_val is None:
            drift(f"oos_{oos_field}_orphan",
                  f"scorecard.metrics_oos.{oos_field}={oos_val} but "
                  f"result.metrics.{result_key} is missing")
        elif not _close(oos_val, res_val, abs_tol, rel_tol):
            drift(f"oos_{oos_field}_mismatch",
                  f"scorecard.metrics_oos.{oos_field}={oos_val} != "
                  f"result.metrics.{result_key}={res_val}")

    # --- verdict / status / gates consistency ---------------------------
    label = result.get("final_label") or "UNKNOWN"
    exp_verdict, exp_status = _expected_verdict_status(label, track)
    verdict = scorecard.get(f"verdict_{track}")
    status = scorecard.get(f"status_{track}")
    if verdict != exp_verdict:
        drift("verdict_mismatch",
              f"scorecard.verdict_{track}={verdict!r} != expected "
              f"{exp_verdict!r} from final_label={label!r}")
    if status != exp_status:
        drift("status_mismatch",
              f"scorecard.status_{track}={status!r} != expected "
              f"{exp_status!r} from final_label={label!r}")
    gates = scorecard.get("gates") or {}
    false_gates = sorted(k for k, v in gates.items() if v is False)
    qualified = isinstance(verdict, str) and verdict.startswith("QUALIFIED")
    if qualified and false_gates:
        drift("qualified_with_failed_gates",
              f"verdict={verdict} but gates false: {false_gates}")
    if false_gates and status == "qualified":
        drift("qualified_status_with_failed_gates",
              f"status_{track}=qualified but gates false: {false_gates}")
    if gates and all(v is None for v in gates.values()):
        note("gates_not_evaluated",
             "all scorecard gates are null (not evaluated by runner)")
    if not qualified and not scorecard.get("rejection_class"):
        note("rejection_class_missing",
             "non-qualified verdict without rejection_class")
    return findings


def find_run_pairs(results_dir: Path) -> list[tuple[str, str, Path, Path]]:
    """(run_label, track, result_path, scorecard_path) for every stored pair.

    Layout: <results>/<job_id>/<strategy_id>/result.<track>.json. The legacy
    <job_id>/strategies/... subtree has no result.<track>.json and is skipped.
    """
    pairs = []
    for track in TRACKS:
        for result_path in sorted(results_dir.rglob(f"result.{track}.json")):
            scorecard_path = result_path.parent / f"scorecard.{track}.json"
            try:
                rel = result_path.parent.relative_to(results_dir)
            except ValueError:
                rel = result_path.parent
            pairs.append((str(rel), track, result_path, scorecard_path))
    pairs.sort(key=lambda p: (p[0], p[1]))
    return pairs


def _load_json(path: Path) -> dict | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def run_audit(results_dir: Path, limit: int | None = None,
              abs_tol: float = 0.01, rel_tol: float = 0.001) -> dict:
    """Audit all (or the first ``limit``) run dirs. Returns the report dict."""
    pairs = find_run_pairs(results_dir)
    run_dirs = sorted({p[0] for p in pairs})
    if limit is not None:
        keep = set(run_dirs[:limit])
        pairs = [p for p in pairs if p[0] in keep]
        run_dirs = sorted(keep)
    findings: list[dict] = []
    for run_label, track, result_path, scorecard_path in pairs:
        result = _load_json(result_path)
        scorecard = _load_json(scorecard_path) if scorecard_path.is_file() else None
        findings.extend(audit_track(run_label, track, result, scorecard,
                                    abs_tol, rel_tol))
    drift = [f for f in findings if f["severity"] == "drift"]
    return {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "results_dir": str(results_dir),
        "run_dirs_audited": len(run_dirs),
        "track_pairs_audited": len(pairs),
        "drift_count": len(drift),
        "note_count": len(findings) - len(drift),
        "clean": not drift,
        "findings": findings,
    }


def render_markdown(report: dict) -> str:
    lines = [
        "# Quant Lab audit — recompute drift report",
        "",
        f"- Generated (UTC): {report['generated_utc']}",
        f"- Results dir: `{report['results_dir']}`",
        f"- Run dirs audited: {report['run_dirs_audited']}",
        f"- Track pairs audited: {report['track_pairs_audited']}",
        f"- Drift findings: {report['drift_count']}",
        f"- Notes: {report['note_count']}",
        f"- Verdict: **{'CLEAN' if report['clean'] else 'DRIFT FOUND'}**",
        "",
    ]
    if report["findings"]:
        lines += ["| Severity | Run | Track | Check | Detail |",
                  "|---|---|---|---|---|"]
        for f in report["findings"]:
            detail = str(f["detail"]).replace("|", "\\|")
            lines.append(f"| {f['severity']} | {f['run']} | {f['track']} "
                         f"| {f['check']} | {detail} |")
    else:
        lines.append("No findings. Every stored metric recomputes cleanly.")
    lines.append("")
    return "\n".join(lines)


def default_out_dir() -> Path:
    state = os.environ.get("QUANT_LAB_STATE_DIR")
    if state:
        return Path(state) / "audit"
    return Path.home() / "quant-lab-status" / "audit"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--results-dir",
                    default=os.environ.get("QUANT_LAB_RESULTS_DIR"),
                    help="results root (default: $QUANT_LAB_RESULTS_DIR)")
    ap.add_argument("--out-dir", default=None,
                    help="report dir (default: $QUANT_LAB_STATE_DIR/audit "
                         "or ~/quant-lab-status/audit)")
    ap.add_argument("--limit", type=int, default=None,
                    help="audit only the first N run dirs (sorted)")
    ap.add_argument("--abs-tol", type=float, default=0.01)
    ap.add_argument("--rel-tol", type=float, default=0.001)
    args = ap.parse_args(argv)

    if not args.results_dir:
        print("ERROR: --results-dir or $QUANT_LAB_RESULTS_DIR is required.",
              file=sys.stderr)
        return 2
    results_dir = Path(args.results_dir)
    if not results_dir.is_dir():
        print(f"ERROR: results dir not found: {results_dir}", file=sys.stderr)
        return 2
    out_dir = Path(args.out_dir) if args.out_dir else default_out_dir()

    report = run_audit(results_dir, limit=args.limit,
                       abs_tol=args.abs_tol, rel_tol=args.rel_tol)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    json_path = out_dir / f"audit_{stamp}.json"
    md_path = out_dir / f"audit_{stamp}.md"
    payload = json.dumps(report, indent=2) + "\n"
    markdown = render_markdown(report)
    json_path.write_text(payload, encoding="utf-8")
    md_path.write_text(markdown, encoding="utf-8")
    (out_dir / "audit_latest.json").write_text(payload, encoding="utf-8")
    (out_dir / "audit_latest.md").write_text(markdown, encoding="utf-8")
    print(f"audited {report['track_pairs_audited']} track pairs in "
          f"{report['run_dirs_audited']} run dirs: "
          f"{report['drift_count']} drift, {report['note_count']} notes")
    print(f"report: {json_path}")
    print(f"report: {md_path}")
    return 0 if report["clean"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
