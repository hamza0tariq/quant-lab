#!/usr/bin/env python3
"""Recompute per-edge trade statistics from a raw trade ledger (CSV or JSON) with identity checks and bootstrap CIs.
Usage: python trade_stats.py --trades trades.json --map edge=engine pnl=profit risk=risk_money time=close_time --out stats.csv [--resamples 10000 --seed 1 --unit trades]
--map: logical=column. Logical fields: edge (group key), pnl (required), risk (optional intended initial risk in money), time (optional).
If the ledger holds DEALS (entry+exit rows), pass --pnl-nonzero-only to keep closing deals, and state the unit; never mix deals and trades.
Reports TWO R definitions: stop_based (pnl/risk, only if risk column exists) and median_loss (pnl / median realized loss; a PROXY - state it as such).
Identity checks run on every group and print FAIL lines if broken. Pure Python."""
import argparse, csv, json, math, random, statistics, sys

def load(path):
    if path.lower().endswith(".json"):
        d = json.load(open(path, encoding="utf-8"))
        if isinstance(d, dict):
            for k in ("trades", "deals", "records", "data"):
                if k in d and isinstance(d[k], list): return d[k]
            raise SystemExit("JSON dict without a trades/deals/records/data list")
        return d
    return list(csv.DictReader(open(path, encoding="utf-8", newline="")))

def fnum(x):
    try: return float(x)
    except (TypeError, ValueError): return None

def boot_ci(xs, n, rnd, lvl=0.95):
    if len(xs) < 2: return (None, None)
    means = sorted(statistics.fmean(rnd.choices(xs, k=len(xs))) for _ in range(n))
    lo = means[int((1 - lvl) / 2 * n)]; hi = means[min(n - 1, int((1 + lvl) / 2 * n))]
    return lo, hi

def max_consec_losses(pnls):
    best = cur = 0
    for p in pnls:
        cur = cur + 1 if p < 0 else 0; best = max(best, cur)
    return best

def stats_for(rows, risk_col, rnd, n_boot):
    pnls = [r["pnl"] for r in rows]; n = len(pnls)
    wins = [p for p in pnls if p > 0]; losses = [p for p in pnls if p < 0]
    gp = sum(wins); gl = -sum(losses); net = sum(pnls)
    out = {"n": n, "wins": len(wins), "losses": len(losses), "win_rate": len(wins) / n if n else None, "gross_profit": gp, "gross_loss": gl, "net": net,
           "pf": gp / gl if gl else None, "avg_trade": net / n if n else None, "max_consec_losses": max_consec_losses(pnls)}
    srt = sorted(pnls, reverse=True)
    out["top2_share_of_net"] = sum(srt[:2]) / net if net > 0 else None
    out["top3_share_of_net"] = sum(srt[:3]) / net if net > 0 else None
    out["top3_share_of_gross_profit"] = sum(srt[:3]) / gp if gp > 0 else None
    med_loss = statistics.median([-p for p in losses]) if losses else None
    out["median_loss"] = med_loss
    for name, xs in (("median_loss", [p / med_loss for p in pnls] if med_loss else None),
                     ("stop_based", [r["pnl"] / r["risk"] for r in rows if r.get("risk")] if risk_col and all(r.get("risk") for r in rows) else None)):
        if not xs or len(xs) < 2:
            for k in ("mean_r", "sd_r", "se_r", "t", "ci_lo", "ci_hi"): out[f"{k}_{name}"] = None
            continue
        m = statistics.fmean(xs); sd = statistics.stdev(xs); se = sd / math.sqrt(len(xs)); lo, hi = boot_ci(xs, n_boot, rnd)
        out.update({f"mean_r_{name}": m, f"sd_r_{name}": sd, f"se_r_{name}": se, f"t_{name}": m / se if se else None, f"ci_lo_{name}": lo, f"ci_hi_{name}": hi})
    return out

def identity_checks(key, s):
    bad = []
    def close(a, b, tol=1e-6): return a is None or b is None or abs(a - b) <= tol * max(1.0, abs(a), abs(b))
    if not close(s["net"], s["gross_profit"] - s["gross_loss"]): bad.append("net != GP - GL")
    if s["gross_loss"] and not close(s["pf"], s["gross_profit"] / s["gross_loss"]): bad.append("PF != GP/GL")
    if s["n"] and not close(s["win_rate"], s["wins"] / s["n"]): bad.append("win_rate != wins/n")
    if s["median_loss"] and s.get("mean_r_median_loss") is not None and not close(s["mean_r_median_loss"], s["avg_trade"] / s["median_loss"], 1e-9): bad.append("mean R != avg_trade/median_loss")
    if s["wins"] + s["losses"] > s["n"]: bad.append("wins+losses > n")
    return bad

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--trades", required=True); ap.add_argument("--map", nargs="+", default=[]); ap.add_argument("--out", required=True)
    ap.add_argument("--resamples", type=int, default=10000); ap.add_argument("--seed", type=int, default=1); ap.add_argument("--unit", default="trades")
    ap.add_argument("--pnl-nonzero-only", action="store_true")
    a = ap.parse_args(); m = dict(x.split("=", 1) for x in a.map); rnd = random.Random(a.seed)
    raw = load(a.trades); groups = {}; skipped = 0
    for r in raw:
        p = fnum(r.get(m.get("pnl", "pnl")))
        if p is None or (a.pnl_nonzero_only and p == 0): skipped += 1; continue
        k = r.get(m.get("edge", "edge"), "ALL")
        groups.setdefault(k, []).append({"pnl": p, "risk": fnum(r.get(m["risk"])) if "risk" in m else None})
    rows = []; failed = 0
    for k, rs in sorted(groups.items()):
        s = stats_for(rs, "risk" in m, rnd, a.resamples); s["edge"] = k; s["unit"] = a.unit
        for msg in identity_checks(k, s): print(f"IDENTITY FAIL {k}: {msg}"); failed += 1
        rows.append(s)
    cols = ["edge", "unit"] + [c for c in rows[0] if c not in ("edge", "unit")] if rows else []
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(rows)
    print(f"{len(rows)} groups, {sum(len(v) for v in groups.values())} records used, {skipped} skipped, unit={a.unit}, identity failures={failed} -> {a.out}")
    print("NOTE: median_loss R is a proxy. Without a per-trade risk column, absolute R-based returns can be overstated or understated; report dollars as tested alongside.")
    sys.exit(1 if failed else 0)
if __name__ == "__main__":
    main()
