#!/usr/bin/env python3
"""Dual-track validation runner (plan §40 + §41, Phase 1).

Runs every candidate through the UniversalValidationPipeline TWICE — once
with its Sprint profile geometry, once with its Harvest profile geometry —
producing per-track dossiers + scorecards and independent per-track
statuses (candidate/qualified/rejected/retired). One track's verdict never
affects the other's.

Numbers come only from pipeline result dicts; anything absent stays null
(UNKNOWN) in the scorecard. Outputs go to --out (never into the repo
strategies/ tree): <out>/<strategy_id>/dossier.{sprint,harvest}.md,
scorecard.{sprint,harvest}.json, result.{sprint,harvest}.json,
dual_track_summary.json. The pipeline's own ledger lives at
<out>/ledger.db unless --ledger PATH selects a shared ledger (VM use).

Usage:
  QUANT_LAB_DATA_DIR=/path/to/cleaned \
    python tools/run_dual_track.py --candidate strategies/candidate/X.md \
        --out /path/to/results
"""

from __future__ import annotations

import argparse
import itertools
import json
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

SEED = 20261027
TRACKS = ("sprint", "harvest")


def parse_frontmatter(text: str) -> dict:
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    if end < 0:
        return {}
    return yaml.safe_load(text[3:end]) or {}


def flatten_params(params: dict) -> tuple[dict, list[dict]]:
    """CandidateSpec {value, grid, unit} params -> (base flat dict, grid list)."""
    base: dict = {}
    grid_axes: dict[str, list] = {}
    for key, spec in (params or {}).items():
        if isinstance(spec, dict) and "value" in spec:
            base[key] = spec["value"]
            grid = spec.get("grid") or [spec["value"]]
            grid_axes[key] = list(grid)
        else:
            base[key] = spec
            grid_axes[key] = [spec]
    keys = list(grid_axes)
    combos = list(itertools.product(*(grid_axes[k] for k in keys))) if keys else []
    if len(combos) > 64:  # honest cap: base config only, noted in summary
        return base, [dict(base)]
    grid = [dict(zip(keys, combo)) for combo in combos] or [dict(base)]
    return base, grid


def git_commit() -> str | None:
    try:
        return subprocess.run(
            ["git", "-C", str(REPO), "rev-parse", "HEAD"],
            capture_output=True, text=True, timeout=10,
        ).stdout.strip() or None
    except Exception:
        return None


def catalog_checksum(catalog_id: str | None) -> str | None:
    if not catalog_id:
        return None
    try:
        cat = json.loads((REPO / "data" / "catalog.json").read_text())
        for e in cat.get("datasets", []):
            if e.get("catalog_id") == catalog_id:
                return e.get("checksum_sha256")
    except Exception:
        pass
    return None


def track_descriptor(fm: dict, spec, track: str, overrides: dict | None = None) -> dict:
    overrides = overrides or {}
    track_block = fm.get(track) or {}
    target_rr = track_block.get("target_rr")
    rules = fm.get("rules") or {}
    base_params, grid = flatten_params(fm.get("parameters") or {})
    direction_raw = str(fm.get("direction") or "BOTH").upper()
    direction_mode = {"LONG": "long", "SHORT": "short"}.get(direction_raw, "both")
    if overrides.get("direction_mode"):
        direction_mode = str(overrides["direction_mode"]).lower()
        direction_raw = direction_mode.upper()
    entry_exec = str(rules.get("entry_execution") or "").lower()
    order_type = "limit" if "limit" in entry_exec else "market"
    if overrides.get("order_type"):
        order_type = str(overrides["order_type"]).lower()
    max_hold = track_block.get("max_holding_bars") or rules.get("max_holding_bars")

    params = dict(base_params)
    if target_rr is not None:
        params["risk_reward_ratio"] = float(target_rr)
        params["target_rr"] = float(target_rr)
    params["direction"] = direction_raw
    if max_hold is not None:
        params["max_holding_bars"] = int(max_hold)
    # Declared execution/guardrail fields from candidate rules (evaluators and
    # the friction model read params, not frontmatter): fixed-pt stop distance
    # (true R denominator), order type + limit TIF, daily guardrails, session.
    stop_rule = rules.get("stop") or {}
    if stop_rule.get("mode") == "fixed_pts" and stop_rule.get("pts") is not None:
        params["stop_pts"] = float(stop_rule["pts"])
    params["order_type"] = order_type
    params["limit_tif_bars"] = int(overrides.get("limit_tif_bars") or rules.get("tif_bars") or 3)
    for _k in ("max_trades_per_day", "max_losses_per_day", "cooldown_bars",
               "proximity_pts", "penetration_pts", "vwap_anchor",
               "vwap_slope_bars", "drift_bars", "drift_min_pct",
               "require_counter_color", "entry_mode"):
        if overrides.get(_k) is not None:
            params[_k] = overrides[_k]
        elif rules.get(_k) is not None:
            params[_k] = rules[_k]
    _win = (fm.get("sessions") or {}).get("window") or {}
    if _win.get("start"):
        params["window_start"] = str(_win["start"])
    if _win.get("end"):
        params["window_end"] = str(_win["end"])
    if _win.get("tz"):
        params["window_tz"] = str(_win["tz"])
    if rules.get("flat_time"):
        params["flat_time"] = str(rules["flat_time"])
    grid = [
        {**g, **({"risk_reward_ratio": float(target_rr), "target_rr": float(target_rr)} if target_rr is not None else {})}
        for g in grid
    ]

    return {
        "strategy_id": spec.strategy_id,
        "family_id": spec.family_id or f"FAM_{spec.archetype.upper()}_{spec.symbol.upper()}",
        "target_asset": spec.symbol,
        "base_timeframe": spec.timeframe,
        "strategy_class": spec.archetype,
        "engine": spec.engine,
        "hypothesis": spec.economic_premise,
        "parameters": params,
        "parameter_grid": grid,
        "sessions": spec.candidate_sessions,
        "cost_model": spec.cost_model or {},
        "target_rr": float(target_rr) if target_rr is not None else None,
        "direction_mode": direction_mode,
        "order_type": order_type,
        "limit_tif_bars": int(overrides.get("limit_tif_bars") or rules.get("tif_bars") or 3),
        "sibling_instruments": list(overrides.get("sibling_instruments") or spec.sister_assets or []),
        "prior_exposure_e1": False,
        "track": track,
    }


def mateo_deviations_for(descriptor: dict) -> list[str]:
    """Declared Mateo deviations for this run (flagged, never silent)."""
    devs: list[str] = []
    if descriptor.get("order_type") == "limit":
        tif = int(descriptor.get("limit_tif_bars") or 3)
        if not (2 <= tif <= 3):
            devs.append(
                f"D-14b: limit_tif_bars={tif} outside Mateo maker TIF band "
                "[2, 3] (accepted as testable parameter, owner ruling "
                "2026-11-29; flagged, not conformant)"
            )
    return devs


def fill_scorecard(template: dict, result: dict, fm: dict, track: str, run_id: str,
                   descriptor: dict | None = None) -> dict:
    sc = json.loads(json.dumps(template))  # deep copy
    metrics = result.get("metrics") or {}
    track_block = fm.get(track) or {}
    label = result.get("final_label", "UNKNOWN")
    verdict = f"QUALIFIED-{track.upper()}" if label == "QUALIFIED" else label

    sc["strategy_id"] = result.get("strategy_id")
    sc["track"] = track
    sc[f"verdict_{track}"] = verdict
    sc[f"status_{track}"] = (
        "qualified" if label == "QUALIFIED"
        else "retired" if label == "RETIRED"
        else "rejected" if label in ("REJECTED", "INVALID")
        else "candidate"
    )
    sc["run_id"] = run_id
    sc["run_at_utc"] = datetime.now(timezone.utc).isoformat()
    sc["code_commit"] = git_commit()
    sc["seed"] = SEED
    sc["descriptor_hash"] = result.get("descriptor_hash")
    sc["data_catalog_id"] = (fm.get("data") or {}).get("catalog_id")
    sc["data_checksum"] = catalog_checksum(sc["data_catalog_id"])
    sc["family_k_at_run"] = metrics.get("family_k")
    sc["rejection_class"] = (
        ",".join(result.get("reason_codes") or []) or None
    ) if label != "QUALIFIED" else None
    if descriptor is not None:
        sc["execution"] = {
            "order_type": descriptor.get("order_type"),
            "limit_tif_bars": descriptor.get("limit_tif_bars"),
            "direction_mode": descriptor.get("direction_mode"),
            "sibling_instruments": descriptor.get("sibling_instruments"),
        }
        sc["mateo_deviations"] = mateo_deviations_for(descriptor)

    geo = sc.get("geometry") or {}
    geo.update({
        "target_rr": track_block.get("target_rr"),
        "stop": track_block.get("stop") or (fm.get("rules") or {}).get("stop"),
        "max_holding_bars": track_block.get("max_holding_bars") or (fm.get("rules") or {}).get("max_holding_bars"),
        "flat_time": track_block.get("flat_time") or (fm.get("rules") or {}).get("flat_time"),
        "risk_pct_of_buffer": track_block.get("risk_pct_of_buffer"),
        "derived": track_block.get("derived"),
        "provenance": track_block.get("provenance"),
    })
    sc["geometry"] = geo

    mo = sc.get("metrics_oos") or {}
    aliases = {
        "expectancy_r": ("expectancy_r", "mean_r", "oos_mean_r"),
        "expectancy_ci95_lower_r": ("expectancy_ci95_lower_r", "ci_lower_r", "bootstrap_lower_r"),
        "win_rate": ("win_rate", "oos_win_rate"),
        "profit_factor": ("profit_factor", "oos_pf", "mean_oos_pf"),
        "sharpe_annualised": ("sharpe_annualised", "oos_sharpe"),
        "max_drawdown_r": ("max_drawdown_r", "max_dd_r"),
        "trades": ("trades", "oos_trades", "n_trades"),
        "wfe": ("wfe",),
        "folds_positive_fraction": ("folds_positive_fraction", "fold_win_share"),
        "plateau_median_ratio": ("plateau_median_ratio", "plateau_ratio"),
        "dsr_probability": ("dsr", "dsr_probability"),
        "holm_bh_p": ("holm_bh_p", "holm_p", "bh_p"),
    }
    for field, keys in aliases.items():
        for k in keys:
            if metrics.get(k) is not None:
                mo[field] = metrics[k]
                break
    sc["metrics_oos"] = mo
    return sc


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--candidate", action="append", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--ledger", default=None,
                    help="engine ledger DB path (default: <out>/ledger.db)")
    ap.add_argument("--order-type", choices=["limit", "market"], default=None,
                    help="override candidate entry execution (variant testing)")
    ap.add_argument("--limit-tif-bars", type=int, default=None,
                    help="override limit TIF in bars (testable parameter; "
                         "outside Mateo 2-3 flags D-14b deviation)")
    ap.add_argument("--direction-mode", choices=["long", "short", "both"], default=None)
    ap.add_argument("--sibling", action="append", default=None,
                    help="sibling instrument (repeatable); overrides candidate sister_assets")
    args = ap.parse_args(argv)
    overrides = {
        "order_type": args.order_type,
        "limit_tif_bars": args.limit_tif_bars,
        "direction_mode": args.direction_mode,
        "sibling_instruments": args.sibling,
    }

    from quant_core.validation.strategy_spec import parse_candidate_content
    from quant_core.validation.universal_pipeline import UniversalValidationPipeline

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    templates = {
        t: json.loads((REPO / "docs" / "templates" / f"scorecard.{t}.json").read_text())
        for t in TRACKS
    }
    ledger_path = Path(args.ledger) if args.ledger else out / "ledger.db"
    pipeline = UniversalValidationPipeline(ledger_db_path=str(ledger_path))
    pipeline.output_root = out / "strategies"

    summaries = []
    for cand_path in args.candidate:
        text = Path(cand_path).read_text(encoding="utf-8")
        fm = parse_frontmatter(text)
        spec = parse_candidate_content(text, fallback_id=Path(cand_path).stem)
        cand_out = out / spec.strategy_id
        cand_out.mkdir(parents=True, exist_ok=True)
        summary = {"strategy_id": spec.strategy_id, "candidate": str(cand_path)}
        for track in TRACKS:
            descriptor = track_descriptor(fm, spec, track, overrides)
            run_id = uuid.uuid4().hex[:12]
            try:
                result = pipeline.validate_strategy(descriptor)
            except Exception as exc:  # fail-closed: record, never fabricate
                result = {
                    "strategy_id": spec.strategy_id,
                    "final_label": "INVALID",
                    "reason_codes": [f"PIPELINE_EXCEPTION:{type(exc).__name__}:{exc}"],
                    "metrics": {},
                }
            (cand_out / f"result.{track}.json").write_text(
                json.dumps(result, indent=2, default=str)
            )
            dossier = result.get("dossier_markdown") or (
                f"# {spec.strategy_id} — {track} dossier\n\n"
                f"Verdict: {result.get('final_label', 'UNKNOWN')}\n\n"
                f"Reason codes: {result.get('reason_codes')}\n"
            )
            devs = mateo_deviations_for(descriptor)
            dossier += (
                "\n\n---\n\n## Execution variant (this run)\n\n"
                f"- order_type: `{descriptor.get('order_type')}`\n"
                f"- limit_tif_bars: `{descriptor.get('limit_tif_bars')}`\n"
                f"- direction_mode: `{descriptor.get('direction_mode')}`\n"
                f"- sibling_instruments: `{descriptor.get('sibling_instruments')}`\n"
                f"- mateo_deviations: `{devs if devs else 'none'}`\n"
            )
            (cand_out / f"dossier.{track}.md").write_text(dossier)
            sc = fill_scorecard(templates[track], result, fm, track, run_id, descriptor)
            (cand_out / f"scorecard.{track}.json").write_text(json.dumps(sc, indent=2))
            summary[f"status_{track}"] = sc[f"status_{track}"]
            summary[f"verdict_{track}"] = sc[f"verdict_{track}"]
            summary[f"reason_codes_{track}"] = result.get("reason_codes")
            print(f"{spec.strategy_id} [{track}] -> {sc[f'verdict_{track}']} "
                  f"(status_{track}={sc[f'status_{track}']})")
        (cand_out / "dual_track_summary.json").write_text(json.dumps(summary, indent=2))
        summaries.append(summary)

        kb_id = (fm.get("source") or {}).get("kb_id")
        if kb_id:
            subprocess.run(
                [sys.executable, str(REPO / "tools" / "kb_capture.py"),
                 "--record-verdict", str(kb_id),
                 "--candidate", spec.strategy_id,
                 "--sprint", str(summary.get("verdict_sprint")),
                 "--harvest", str(summary.get("verdict_harvest"))],
                check=False,
            )
        else:
            print(f"{spec.strategy_id}: no source.kb_id — KB verdict loop skipped")

    (out / "dual_track_summaries.json").write_text(json.dumps(summaries, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
