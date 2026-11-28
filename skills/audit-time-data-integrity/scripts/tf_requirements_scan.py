#!/usr/bin/env python3
"""Data-availability scan for strategy files: which timeframes and indicator lookbacks does each edge request?
Usage: python tf_requirements_scan.py --root backend/edges --available M15 M30 H1 --out tf_requirements.csv [--buffer-bars 500]
Flags: UNAVAILABLE_TF (edge references a timeframe the live pipeline does not build), LOOKBACK_EXCEEDS_BUFFER (period > buffer bars).
Heuristic: string literals that look like timeframes + numeric 'period'/'lookback'/'n' arguments of indicator-like calls. Verify hits by reading code."""
import argparse, ast, csv, os, re
TF = re.compile(r"^(M1|M2|M3|M4|M5|M6|M10|M12|M15|M20|M30|H1|H2|H3|H4|H6|H8|H12|D1|W1|MN1)$")
IND = re.compile(r"(ema|sma|atr|rsi|adx|bollinger|bb_|donchian|highest|lowest|stdev|macd|kalman|sma200|ma_)", re.I)
BARS = re.compile(r"(get_bars|get_candles|copy_rates|get_rates|bars_for|history)", re.I)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--root", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--available", nargs="*", default=[]); ap.add_argument("--buffer-bars", type=int, default=None)
    a = ap.parse_args(); rows = []; per_file = {}
    for dp, dn, fn in os.walk(a.root):
        dn[:] = [d for d in dn if d not in ("__pycache__", ".git", "node_modules", "venv", ".venv")]
        for f in fn:
            if not f.endswith(".py"): continue
            p = os.path.join(dp, f)
            try: tree = ast.parse(open(p, encoding="utf-8", errors="replace").read())
            except SyntaxError: continue
            tfs = set(); looks = set()
            for n in ast.walk(tree):
                if isinstance(n, ast.Constant) and isinstance(n.value, str) and TF.match(n.value):
                    tfs.add(n.value); rows.append([p, n.lineno, "timeframe_literal", n.value, "", ""])
                if isinstance(n, ast.Call):
                    name = ast.unparse(n.func)
                    nums = [c.value for c in n.args if isinstance(c, ast.Constant) and isinstance(c.value, int) and not isinstance(c.value, bool)]
                    nums += [k.value.value for k in n.keywords if k.arg in ("period", "lookback", "length", "n", "min_bars", "limit", "count") and isinstance(k.value, ast.Constant) and isinstance(k.value.value, int)]
                    if IND.search(name) and nums:
                        looks.update(nums); rows.append([p, n.lineno, "indicator_call", name, max(nums), ""])
                    elif BARS.search(name):
                        tfa = [c.value for c in n.args if isinstance(c, ast.Constant) and isinstance(c.value, str) and TF.match(c.value)]
                        rows.append([p, n.lineno, "bars_request", name, max(nums) if nums else "", ",".join(tfa)])
                        looks.update(nums)
            per_file[p] = (tfs, looks)
    for r in rows:
        flags = []
        if r[2] == "timeframe_literal" and a.available and r[3] not in a.available: flags.append("UNAVAILABLE_TF")
        if r[2] == "bars_request" and r[5] and a.available and any(t not in a.available for t in r[5].split(",")): flags.append("UNAVAILABLE_TF")
        if a.buffer_bars and r[4] != "" and int(r[4]) > a.buffer_bars: flags.append("LOOKBACK_EXCEEDS_BUFFER")
        r[5] = (r[5] + " " + " ".join(flags)).strip() if r[2] == "bars_request" else " ".join(flags)
    with open(a.out, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(["file", "line", "kind", "detail", "lookback_or_period", "flags"]); w.writerows(rows)
    print(f"{len(per_file)} files, {len(rows)} references -> {a.out}")
    for p, (tfs, looks) in sorted(per_file.items()):
        if tfs or looks:
            bad = [t for t in tfs if a.available and t not in a.available]
            print(f"{os.path.basename(p):55s} TFs={sorted(tfs)} max_lookback={max(looks) if looks else '-'}" + (f"  UNAVAILABLE={bad}" if bad else ""))
if __name__ == "__main__":
    main()
