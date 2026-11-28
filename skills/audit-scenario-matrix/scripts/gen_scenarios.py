#!/usr/bin/env python3
"""Generate a scenario test plan from references/scenario_catalog.json.
Modes:
  pairwise  : smallest set (greedy) in which EVERY pair of values from different chosen dimensions appears together at least once
  singles   : every value of every chosen dimension as its own scenario (all other dims = first/normal value)
Usage:
  python gen_scenarios.py --catalog ../references/scenario_catalog.json --dims time market account_state execution --mode pairwise --out scenarios.csv [--seed 1]
Output CSV: scenario_id, <one column per dimension>. Add boundaries/known failure patterns as separate checklist rows with --with-boundaries."""
import argparse, csv, itertools, json, random, sys

def pairwise(dims, seed):
    rnd = random.Random(seed)
    names = list(dims)
    uncovered = set()
    for (i, a), (j, b) in itertools.combinations(list(enumerate(names)), 2):
        for va in dims[a]:
            for vb in dims[b]:
                uncovered.add((i, va, j, vb))
    tests = []
    while uncovered:
        best = None; best_gain = -1
        seeds = rnd.sample(sorted(uncovered), min(40, len(uncovered)))
        for (i, va, j, vb) in seeds:
            row = {i: va, j: vb}
            order = [k for k in range(len(names)) if k not in row]; rnd.shuffle(order)
            for k in order:
                bestv, bg = None, -1
                for v in dims[names[k]]:
                    gain = sum(1 for kk, vv in row.items() if (min(k, kk), row[min(k, kk)] if min(k, kk) == kk else v, max(k, kk), (v if max(k, kk) == k else row[max(k, kk)])) in uncovered)
                    if gain > bg: bg, bestv = gain, v
                row[k] = bestv
            gain = 0
            for x, y in itertools.combinations(sorted(row), 2):
                if (x, row[x], y, row[y]) in uncovered: gain += 1
            if gain > best_gain: best_gain, best = gain, dict(row)
        for x, y in itertools.combinations(sorted(best), 2):
            uncovered.discard((x, best[x], y, best[y]))
        tests.append([best[k] for k in range(len(names))])
    return names, tests

def singles(dims):
    names = list(dims); base = [dims[n][0] for n in names]; tests = []
    for i, n in enumerate(names):
        for v in dims[n]:
            row = list(base); row[i] = v; tests.append(row)
    return names, tests

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--catalog", required=True); ap.add_argument("--dims", nargs="+", required=True)
    ap.add_argument("--mode", choices=["pairwise", "singles"], default="pairwise"); ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=1); ap.add_argument("--with-boundaries", action="store_true")
    a = ap.parse_args()
    cat = json.load(open(a.catalog, encoding="utf-8")); allD = cat["dimensions"]
    for d in a.dims:
        if d not in allD: sys.exit(f"unknown dimension {d}; available: {', '.join(allD)}")
    dims = {d: allD[d] for d in a.dims}
    names, tests = (pairwise(dims, a.seed) if a.mode == "pairwise" and len(dims) > 1 else singles(dims))
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["scenario_id"] + names)
        for n, t in enumerate(tests, 1): w.writerow([f"S{n:04d}"] + t)
        if a.with_boundaries:
            for n, b in enumerate(cat.get("must_cover_boundaries", []), 1): w.writerow([f"B{n:03d}", b] + [""] * (len(names) - 1))
            for n, b in enumerate(cat.get("known_failure_patterns", []), 1): w.writerow([f"K{n:03d}", b] + [""] * (len(names) - 1))
    tot = sum(len(dims[x]) * len(dims[y]) for x, y in itertools.combinations(dims, 2))
    print(f"{len(tests)} scenarios cover {tot} value pairs across {len(dims)} dimensions -> {a.out}")
if __name__ == "__main__":
    main()
