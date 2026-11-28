#!/usr/bin/env python3
"""
validate_candidates.py — Stage-0 schema validator for CandidateSpec v6
(plan §23.3). Stdlib + PyYAML only (pydantic not required; runs anywhere).

Checks per file:
  - YAML frontmatter parses; schema_version == "6.0.0"; status == candidate
  - REQUIRED fields present (plan §23.2): strategy_id, family_id, parent_id,
    title, symbol, asset_class, timeframe, direction, archetype, engine,
    economic_premise, source, rules, parameters, sessions, data, cost_model,
    mateo, trial, assumptions (+ v6 extensions: edge_brief, sprint, harvest)
  - Enums valid (asset_class, timeframe, direction, entry_execution,
    stop/target modes, driver_class taxonomy §30, source types)
  - engine in registry: evaluator names extracted live from
    quant_core/validation/strategy_dispatch.py (_eval_* functions) when the
    file is reachable; otherwise the embedded list (documented in output).
  - parameters typed: each {value, grid, unit}; value in grid;
    free-parameter count (grid size > 1) <= cap from quant_constants.yaml
    (statistics.max_free_parameters_single_edge; fallback 3, noted).
  - sessions carry IANA tz (validated via zoneinfo); overnight => swap on
  - mateo.conformant true => checklist fields consistent (all true/non-null)
  - edge_brief completeness: mechanism non-empty, driver_class in taxonomy,
    provenance ref present or explicitly flagged (verbatim_claim_present)
  - NO result/verdict fields anywhere in frontmatter (recursive key scan)
  - legacy.prior_verdict_trusted must be false (plan §25/§32)
  - strategy_id unique across the set; filename == <strategy_id>.md
  - data.catalog_id resolves: data/catalog.json if present, else cleaned
    dataset stems under <lab>/data/cleaned (documented proxy until the
    catalog is built, plan §11). Missing catalog => CATALOG_UNRESOLVED.

Output: validation_report.json + validation_report.md next to the candidate
dir; per-file pass/fail with reason codes; manual-review files reported
separately (expected to fail).

Usage:
  python3 validate_candidates.py [--candidates DIR] [--lab-root DIR]
                                 [--constants FILE] [--dispatch FILE]
"""
import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

import yaml

try:
    from zoneinfo import ZoneInfo
except ImportError:  # pragma: no cover
    ZoneInfo = None

EMBEDDED_ENGINES = {
    "afzal_wavy_base", "connors_mean_reversion", "calendar_anomaly",
    "turn_of_month", "opening_range_breakout", "nr4_compression",
    "supertrend_pullback", "donchian_trend", "asian_sweep", "vwap_drift_pullback",
    "chianti_overnight_trisection", "silfrain_bollinger_reversal",
    "multi_inside_bar_breakout",
}
TIMEFRAMES = {"M1", "M5", "M15", "M30", "H1", "H4", "D1", "W1"}
ASSET_CLASSES = {"index_cfd", "metals_cfd", "fx_major", "fx_cross",
                 "crypto_perp", "equity_cash", "futures"}
DIRECTIONS = {"LONG", "SHORT", "BOTH"}
EXECUTIONS = {"passive_limit", "market_next_open", "pending_stop", "candle_close"}
STOP_MODES = {"atr_mult", "fixed_pts", "swing_extreme", "level_offset"}
TARGET_MODES = {"rr", "mfe_calibrated", "fixed_pts", "time_exit"}
DRIVER_CLASSES = {"overnight_inventory", "session_open_expansion",
                  "intraday_momentum", "mean_reversion", "volatility_regime",
                  "calendar_seasonality", "microstructure_liquidity",
                  "macro_news_drift", "cross_asset_lead_lag", "other"}
SOURCE_TYPES = {"mateo", "ssrn", "youtube", "owner_idea", "owner_discussion",
                "book", "champion", "lab_finding"}
REQUIRED_TOP = ["schema_version", "strategy_id", "family_id", "parent_id",
                "status", "title", "symbol", "asset_class", "timeframe",
                "direction", "archetype", "engine", "economic_premise",
                "source", "edge_brief", "rules", "parameters", "sessions",
                "data", "cost_model", "mateo", "sprint", "harvest", "trial",
                "assumptions"]
RESULT_KEYS = {"verdict", "final_label", "win_rate", "profit_factor",
               "net_sum_r", "net_r", "mean_r", "expectancy", "metrics",
               "score", "scores", "max_drawdown", "drawdown", "pf", "wfe",
               "dsr", "sharpe", "ci_lower", "ci_upper", "total_trades",
               "reason_codes", "stage_results", "validation_status",
               "qualified", "vault_trades", "vault_pf", "verdict_sprint",
               "verdict_harvest"}
HHMM = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def load_engines(dispatch_path):
    if dispatch_path and Path(dispatch_path).exists():
        text = Path(dispatch_path).read_text(errors="ignore")
        names = {m.group(1) for m in re.finditer(r"^def _eval_([a-z0-9_]+)\(", text, re.M)}
        if names:
            names.add("multi_inside_bar_breakout")  # imported from strategy_spec.py
            return names, f"extracted from {dispatch_path}"
    return set(EMBEDDED_ENGINES), "embedded list (dispatch file not reachable)"


def load_free_param_cap(constants_path):
    if constants_path and Path(constants_path).exists():
        try:
            c = yaml.safe_load(Path(constants_path).read_text())
            cap = (c or {}).get("statistics", {}).get("max_free_parameters_single_edge")
            if isinstance(cap, int):
                return cap, f"quant_constants.yaml ({constants_path})"
        except Exception:
            pass
    return 3, "fallback 3 (quant_constants.yaml unreadable; plan §23.2 approach)"


def load_catalog_ids(lab_root):
    ids = set()
    cat = Path(lab_root) / "data" / "catalog.json"
    if cat.exists():
        try:
            data = json.loads(cat.read_text())
            entries = data if isinstance(data, list) else data.get("datasets", [])
            for e in entries:
                if isinstance(e, dict) and e.get("catalog_id"):
                    ids.add(e["catalog_id"])
                elif isinstance(e, str):
                    ids.add(e)
            return ids, "data/catalog.json"
        except Exception:
            pass
    cleaned = Path(lab_root) / "data" / "cleaned"
    if cleaned.exists():
        return {p.stem for p in cleaned.iterdir() if p.is_file()}, \
            "data/cleaned dataset stems (proxy until catalog.json is built, plan §11)"
    return set(), "no catalog available"


def parse_frontmatter(text):
    if not text.startswith("---\n"):
        return None, "NO_FRONTMATTER"
    end = text.find("\n---", 4)
    if end == -1:
        return None, "UNCLOSED_FRONTMATTER"
    try:
        fm = yaml.safe_load(text[4:end])
    except Exception as e:
        return None, f"YAML_PARSE_ERROR: {e}"
    if not isinstance(fm, dict):
        return None, "FRONTMATTER_NOT_MAPPING"
    return fm, None


def find_result_keys(obj, path=""):
    hits = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            p = f"{path}.{k}" if path else str(k)
            if str(k).lower() in RESULT_KEYS:
                hits.append(p)
            hits.extend(find_result_keys(v, p))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            hits.extend(find_result_keys(v, f"{path}[{i}]"))
    return hits


def valid_tz(tz):
    if not tz or not isinstance(tz, str):
        return False
    if tz == "UTC":
        return True
    if "/" not in tz:
        return False
    if ZoneInfo is None:
        return True
    try:
        ZoneInfo(tz)
        return True
    except Exception:
        return False


def check_file(path, engines, cap, catalog_ids):
    reasons = []
    fm, err = parse_frontmatter(path.read_text(errors="ignore"))
    if fm is None:
        return None, [err]
    sid = fm.get("strategy_id")
    if sid and path.stem != sid:
        reasons.append("ID_FILENAME_MISMATCH")
    for f in REQUIRED_TOP:
        if f not in fm:
            reasons.append(f"MISSING_FIELD:{f}")
    if fm.get("schema_version") != "6.0.0":
        reasons.append("BAD_SCHEMA_VERSION")
    if fm.get("status") != "candidate":
        reasons.append("STATUS_NOT_CANDIDATE")
    if fm.get("asset_class") not in ASSET_CLASSES:
        reasons.append("BAD_ENUM:asset_class")
    if fm.get("timeframe") not in TIMEFRAMES:
        reasons.append("BAD_ENUM:timeframe")
    if fm.get("direction") not in DIRECTIONS:
        reasons.append("BAD_ENUM:direction")
    if not fm.get("symbol"):
        reasons.append("MISSING_FIELD:symbol.value")
    if not fm.get("family_id"):
        reasons.append("MISSING_FIELD:family_id.value")
    eng = fm.get("engine")
    if not eng:
        reasons.append("MISSING_FIELD:engine.value")
    elif eng not in engines:
        reasons.append(f"ENGINE_UNKNOWN:{eng}")
    if not (fm.get("economic_premise") or "").strip():
        reasons.append("MISSING_FIELD:economic_premise.value")
    src = fm.get("source") or {}
    if src.get("type") not in SOURCE_TYPES:
        reasons.append("BAD_ENUM:source.type")
    if not src.get("ref"):
        reasons.append("MISSING_FIELD:source.ref")
    eb = fm.get("edge_brief") or {}
    if not (eb.get("mechanism") or "").strip():
        reasons.append("EDGE_BRIEF_INCOMPLETE:mechanism")
    if eb.get("driver_class") not in DRIVER_CLASSES:
        reasons.append("EDGE_BRIEF_INCOMPLETE:driver_class")
    prov = eb.get("source_provenance") or {}
    if not prov.get("ref") and prov.get("verbatim_claim_present") is not False:
        reasons.append("EDGE_BRIEF_INCOMPLETE:provenance")
    rules = fm.get("rules") or {}
    if rules.get("entry_execution") not in EXECUTIONS:
        reasons.append("BAD_ENUM:rules.entry_execution")
    if rules.get("entry_execution") in ("passive_limit", "pending_stop") \
            and not rules.get("tif_bars"):
        reasons.append("MISSING_FIELD:rules.tif_bars")
    stop = rules.get("stop") or {}
    if stop.get("mode") not in STOP_MODES:
        reasons.append("BAD_ENUM:rules.stop.mode")
    tgt = rules.get("target") or {}
    if tgt.get("mode") not in TARGET_MODES:
        reasons.append("BAD_ENUM:rules.target.mode")
    if not rules.get("max_holding_bars"):
        reasons.append("MISSING_FIELD:rules.max_holding_bars")
    params = fm.get("parameters") or {}
    if not isinstance(params, dict):
        reasons.append("PARAMS_NOT_MAPPING")
        params = {}
    free = 0
    for name, spec in params.items():
        if not isinstance(spec, dict) or not {"value", "grid", "unit"} <= set(spec):
            reasons.append(f"PARAM_UNTYPED:{name}")
            continue
        grid = spec.get("grid")
        if not isinstance(grid, list) or spec.get("value") not in grid:
            reasons.append(f"VALUE_NOT_IN_GRID:{name}")
        if isinstance(grid, list) and len(grid) > 1:
            free += 1
    if free > cap:
        reasons.append(f"FREE_PARAM_CAP:{free}>{cap}")
    sess = fm.get("sessions") or {}
    win = sess.get("window") or {}
    if not win:
        reasons.append("MISSING_FIELD:sessions.window")
    else:
        if not valid_tz(win.get("tz")):
            reasons.append("SESSION_TZ_INVALID")
        for k in ("start", "end"):
            if not HHMM.match(str(win.get(k, ""))):
                reasons.append(f"SESSION_TIME_INVALID:{k}")
    cost = fm.get("cost_model") or {}
    swap_on = ((cost.get("swap") or {}).get("enabled") is True)
    if sess.get("overnight") is True:
        if not swap_on:
            reasons.append("OVERNIGHT_NO_SWAP")
        if not sess.get("overnight_justification"):
            reasons.append("OVERNIGHT_NO_JUSTIFICATION")
    mateo = fm.get("mateo") or {}
    if mateo.get("conformant") is True:
        for k in ("anchors_physical", "post_discovery_window", "maker_tif"):
            if mateo.get(k) is not True:
                reasons.append(f"MATEO_INCONSISTENT:{k}")
        if mateo.get("mfe_target_r") is None or mateo.get("sizing_basis") is None:
            reasons.append("MATEO_INCONSISTENT:sizing/mfe")
    data = fm.get("data") or {}
    cid = data.get("catalog_id")
    if not cid:
        reasons.append("CATALOG_UNRESOLVED:null")
    elif catalog_ids and cid not in catalog_ids:
        reasons.append("CATALOG_UNRESOLVED:not_in_catalog")
    trial = fm.get("trial") or {}
    if not trial.get("descriptor_hash"):
        reasons.append("MISSING_FIELD:trial.descriptor_hash")
    legacy = fm.get("legacy") or {}
    if legacy.get("prior_verdict_trusted") is not False:
        reasons.append("LEGACY_TRUSTED")
    for hit in find_result_keys(fm):
        reasons.append(f"RESULT_FIELD_PRESENT:{hit}")
    return sid, reasons


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidates",
                    default="/home/hatch/workspace/quant-lab-import/candidate-staging/strategies/candidate")
    ap.add_argument("--lab-root",
                    default="/home/hatch/workspace/quant-lab-import/unzipped/Quant Lab Upgraded")
    ap.add_argument("--constants", default=None)
    ap.add_argument("--dispatch", default=None)
    args = ap.parse_args()
    cand = Path(args.candidates)
    lab = Path(args.lab_root)
    constants = args.constants or str(lab / "skills" / "_shared" / "quant_constants.yaml")
    dispatch = args.dispatch or str(lab / "quant_core" / "validation" / "strategy_dispatch.py")
    engines, eng_src = load_engines(dispatch)
    cap, cap_src = load_free_param_cap(constants)
    catalog_ids, cat_src = load_catalog_ids(lab)

    groups = {"candidate": sorted(cand.glob("*.md")),
              "_manual_review": sorted((cand / "_manual_review").glob("*.md")),
              "_quarantine": sorted((cand / "_quarantine").glob("*.md"))}
    results = {}
    seen_ids = {}
    for gname, files in groups.items():
        rows = []
        for f in files:
            if f.name == "README.md":
                continue
            sid, reasons = check_file(f, engines, cap, catalog_ids)
            if sid:
                if sid in seen_ids:
                    reasons.append(f"ID_DUPLICATE:also_in_{seen_ids[sid]}")
                else:
                    seen_ids[sid] = gname
            rows.append({"file": f.name, "strategy_id": sid,
                         "pass": not reasons, "reasons": reasons})
        results[gname] = rows
    summary = {}
    for gname, rows in results.items():
        rc = Counter()
        for r in rows:
            for reason in r["reasons"]:
                rc[reason.split(":")[0]] += 1
        summary[gname] = {"total": len(rows),
                          "pass": sum(1 for r in rows if r["pass"]),
                          "fail": sum(1 for r in rows if not r["pass"]),
                          "top_reasons": rc.most_common(12)}
    report = {"engine_registry_source": eng_src, "engines": sorted(engines),
              "free_param_cap": cap, "free_param_cap_source": cap_src,
              "catalog_source": cat_src, "summary": summary, "results": results}
    out_json = cand.parent.parent / "validation_report.json"
    out_md = cand.parent.parent / "validation_report.md"
    out_json.write_text(json.dumps(report, indent=2))
    md = ["# Stage-0 validation report (CandidateSpec v6)", "",
          f"- Engine registry: {eng_src} ({len(engines)} engines)",
          f"- Free-parameter cap: {cap} ({cap_src})",
          f"- Catalog resolution: {cat_src}", ""]
    for gname, s in summary.items():
        md += [f"## {gname}: {s['pass']}/{s['total']} pass, {s['fail']} fail", ""]
        md += [f"- `{k}`: {v}" for k, v in s["top_reasons"]] + [""]
    md += ["## Per-file failures (candidate/)", ""]
    md += [f"- `{r['file']}`: {'; '.join(r['reasons'])}"
           for r in results["candidate"] if not r["pass"]]
    out_md.write_text("\n".join(md) + "\n")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
