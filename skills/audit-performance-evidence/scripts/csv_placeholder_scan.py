#!/usr/bin/env python3
"""Detect placeholder, copied or defaulted data in a catalog/scorecard CSV.
Usage: python csv_placeholder_scan.py --csv catalog.csv --key edge_id [--pairs win_rate:oos_win_rate profit_factor:oos_profit_factor] [--ratio-pairs profit_factor:oos_profit_factor] --out placeholder_findings.csv
Checks: constant columns, dominant repeated values, repeated 'round' values, paired columns identical (OOS == IS), ratio clustering (OOS/IS within +-5% for most rows),
status columns with one label, empty rate. Output is a list of LEADS: every hit needs a source trace (script/report) before it is accepted or rejected."""
import argparse, collections, csv, statistics

def num(x):
    try: return float(x)
    except (TypeError, ValueError): return None

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--csv", required=True); ap.add_argument("--key", default=None)
    ap.add_argument("--pairs", nargs="*", default=[]); ap.add_argument("--ratio-pairs", nargs="*", default=[]); ap.add_argument("--out", required=True)
    ap.add_argument("--min-rows", type=int, default=5); a = ap.parse_args()
    rows = list(csv.DictReader(open(a.csv, encoding="utf-8", newline=""))); n = len(rows); F = []
    if n < a.min_rows: print(f"only {n} rows; checks need >= {a.min_rows}")
    cols = list(rows[0].keys()) if rows else []
    for c in cols:
        vals = [r[c] for r in rows]; nonempty = [v for v in vals if v not in ("", None)]
        if len(nonempty) < len(vals) * 0.5 and nonempty: F.append((c, "MEDIUM", "MOSTLY_EMPTY", f"{len(vals)-len(nonempty)}/{len(vals)} empty"))
        cnt = collections.Counter(nonempty)
        if not cnt: continue
        v, k = cnt.most_common(1)[0]
        if n >= a.min_rows and k == len(nonempty) and len(nonempty) >= a.min_rows: F.append((c, "HIGH", "CONSTANT_COLUMN", f"all {k} values = {v!r}"))
        elif k >= max(3, 0.4 * len(nonempty)): F.append((c, "MEDIUM", "DOMINANT_VALUE", f"{v!r} appears in {k}/{len(nonempty)} rows"))
        nums = [num(x) for x in nonempty]
        if all(x is not None for x in nums):
            rep = collections.Counter(round(x, 2) for x in nums)
            for rv, rk in rep.most_common(2):
                if rk >= 3 and rk < len(nums) and k < 0.4 * len(nonempty): F.append((c, "MEDIUM", "REPEATED_VALUE", f"{rv} repeats in {rk} rows (round/default number?)"))
    for p in a.pairs:
        x, y = p.split(":"); same = [r for r in rows if r[x] not in ("", None) and r[x] == r[y]]
        if len(same) >= max(2, 0.2 * n): F.append((p, "HIGH", "PAIRED_COLUMNS_IDENTICAL", f"{len(same)}/{n} rows equal: " + ", ".join((r.get(a.key, "?") if a.key else "?") for r in same[:8])))
    for p in a.ratio_pairs:
        x, y = p.split(":"); rs = [num(r[y]) / num(r[x]) for r in rows if num(r[x]) and num(r[y]) is not None]
        if len(rs) >= a.min_rows:
            near = sum(1 for q in rs if 0.95 <= q <= 1.05)
            if near >= 0.7 * len(rs): F.append((p, "HIGH", "RATIO_CLUSTERING", f"{near}/{len(rs)} rows have {y}/{x} within +-5% (median {statistics.median(rs):.3f}); real out-of-sample data is usually more dispersed, check it is not generated from {x}"))
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["column", "severity", "type", "detail"]); w.writerows(F)
    print(f"{n} rows, {len(cols)} columns, {len(F)} leads -> {a.out}")
    for c, s, t, d in F: print(f"[{s}] {t} {c}: {d}")
if __name__ == "__main__":
    main()
