#!/usr/bin/env python3
"""Capital-invariance test: percentage results of a replay/simulator must not depend on starting capital when risk is a fixed percent of equity.
It would have caught sibling modes using different capital bases (e.g. 50k vs 100k) for the same dollar sizing.
Usage: python capital_invariance.py --path PROJECT_ROOT --func package.module:function --capitals 5000 10000 50000 100000 --keys return_pct max_dd_pct [--tol 1e-6] [--kwargs '{"cluster":"x"}']
The function must accept initial_capital=<number> (keyword) plus optional kwargs and return a dict (or object with attributes) containing the keys.
Exit code 0 = invariant, 1 = not invariant. If lot rounding is modeled, pass a larger --tol and explain why."""
import argparse, importlib, json, sys

def get(res, k):
    return res[k] if isinstance(res, dict) else getattr(res, k)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--path", default="."); ap.add_argument("--func", required=True)
    ap.add_argument("--capitals", nargs="+", type=float, required=True); ap.add_argument("--keys", nargs="+", required=True)
    ap.add_argument("--tol", type=float, default=1e-6); ap.add_argument("--kwargs", default="{}"); a = ap.parse_args()
    sys.path.insert(0, a.path); mod, fn = a.func.split(":"); f = getattr(importlib.import_module(mod), fn); kw = json.loads(a.kwargs)
    res = {c: f(initial_capital=c, **kw) for c in a.capitals}; bad = 0
    for k in a.keys:
        vals = {c: float(get(r, k)) for c, r in res.items()}; ref = vals[a.capitals[0]]
        spread = max(vals.values()) - min(vals.values())
        status = "PASS" if spread <= a.tol * max(1.0, abs(ref)) else "FAIL"; bad += status == "FAIL"
        print(f"{status} {k}: " + ", ".join(f"{int(c)}={v:.6f}" for c, v in vals.items()))
    print("INVARIANT" if not bad else "NOT INVARIANT: a hidden dependence on starting capital (fixed dollar constants, mixed capital bases, or unit mismatch)")
    sys.exit(1 if bad else 0)
if __name__ == "__main__":
    main()
