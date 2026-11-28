#!/usr/bin/env python3
"""Behavioral probes for strategy code (live edges). You write a small adapter module for the repo; this harness runs generic tests.

ADAPTER CONTRACT (adapter module, importable from --path):
    def evaluate(ctx) -> dict | None
        ctx = {"bars": {"M15": [bar,...], "H1": [...], ...},   # ascending; bar = {"time": epoch_seconds_utc_open_time, "open","high","low","close","volume"}
               "now_index": i,                                  # index in ctx["bars"][primary_tf] of the JUST-CLOSED bar to decide on
               "primary_tf": "M15", "gmt_offset_sec": 7200 (optional), "symbol": "NAS100"}
        returns a signal dict (direction, entry, sl, tp, ...) or None. It MUST use only bars with index <= now_index (and HTF bars closed before that bar's close).
    Optional: PRIMARY_TF = "M15"; HTF_KEYS = ["H4","D1"] (data the edge depends on).
PROBES:
  lookahead   : for sampled i, perturb every bar after i (random scale/shuffle) and require the signal at i is unchanged.
  determinism : same ctx twice -> identical output.
  liveness    : slide over the history; count signals per month; zero signals = NEVER FIRES.
  failclosed  : for each HTF key, call with that timeframe EMPTY, then TRUNCATED to 5 bars: a signal must NOT be returned (returning one = fail-open).
  timeshift   : evaluate with times shifted by +-1h (simulates wrong GMT offset/DST); report how many signals change (informational: time-basis sensitivity).
Usage: python edge_probe.py --path ADAPTER_DIR --adapter my_adapter --bars bars.csv --probes lookahead determinism liveness failclosed timeshift [--htf-csv H4=h4.csv D1=d1.csv] [--samples 300] [--seed 1]
bars.csv columns: time,open,high,low,close,volume (time = epoch seconds UTC, or ISO). Exit 1 if any probe fails."""
import argparse, copy, csv, importlib, random, sys
from datetime import datetime, timezone

def load_bars(p):
    out = []
    for r in csv.DictReader(open(p, encoding="utf-8")):
        t = r["time"]
        try: ts = int(float(t))
        except ValueError: ts = int(datetime.fromisoformat(t.replace("Z", "+00:00")).replace(tzinfo=timezone.utc).timestamp())
        out.append({"time": ts, "open": float(r["open"]), "high": float(r["high"]), "low": float(r["low"]), "close": float(r["close"]), "volume": float(r.get("volume", 0) or 0)})
    return out

def mk_ctx(bars_by_tf, i, tf, offset=0, symbol="TEST"):
    return {"bars": bars_by_tf, "now_index": i, "primary_tf": tf, "gmt_offset_sec": offset, "symbol": symbol}

def key(sig):
    if sig is None: return None
    return tuple(sorted((k, round(v, 8) if isinstance(v, float) else v) for k, v in sig.items() if k in ("direction", "entry", "sl", "tp", "stop_loss", "take_profit", "side")))

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--path", default="."); ap.add_argument("--adapter", required=True); ap.add_argument("--bars", required=True)
    ap.add_argument("--probes", nargs="+", default=["lookahead", "determinism", "liveness", "failclosed"]); ap.add_argument("--htf-csv", nargs="*", default=[])
    ap.add_argument("--samples", type=int, default=300); ap.add_argument("--seed", type=int, default=1); ap.add_argument("--warmup", type=int, default=250); a = ap.parse_args()
    sys.path.insert(0, a.path); ad = importlib.import_module(a.adapter); rnd = random.Random(a.seed)
    tf = getattr(ad, "PRIMARY_TF", "M15"); bars = load_bars(a.bars); by = {tf: bars}
    for kv in a.htf_csv: k, p = kv.split("="); by[k] = load_bars(p)
    n = len(bars); idxs = sorted(rnd.sample(range(min(a.warmup, n - 1), n), min(a.samples, max(1, n - a.warmup)))) if n > a.warmup else list(range(n))
    failed = 0
    if "lookahead" in a.probes:
        bad = []
        for i in idxs:
            base = key(ad.evaluate(mk_ctx(by, i, tf)))
            mod = {k: copy.deepcopy(v) for k, v in by.items()}
            for b in mod[tf][i + 1:]:
                s = rnd.uniform(0.5, 1.5); b["open"] *= s; b["high"] *= s * 1.01; b["low"] *= s * 0.99; b["close"] *= s
            for k in mod:
                if k != tf:
                    cut = bars[i]["time"]
                    for b in mod[k]:
                        if b["time"] > cut: s = rnd.uniform(0.5, 1.5); b["open"] *= s; b["high"] *= s * 1.01; b["low"] *= s * 0.99; b["close"] *= s
            if key(ad.evaluate(mk_ctx(mod, i, tf))) != base: bad.append(i)
        print(f"lookahead: {'FAIL' if bad else 'PASS'} ({len(bad)}/{len(idxs)} sampled decisions changed when FUTURE bars changed)" + (f" e.g. indices {bad[:5]}" if bad else "")); failed += bool(bad)
    if "determinism" in a.probes:
        bad = [i for i in idxs[:100] if key(ad.evaluate(mk_ctx(by, i, tf))) != key(ad.evaluate(mk_ctx(by, i, tf)))]
        print(f"determinism: {'FAIL' if bad else 'PASS'} ({len(bad)} non-deterministic of {min(100, len(idxs))})"); failed += bool(bad)
    sigs = None
    if "liveness" in a.probes or "timeshift" in a.probes:
        sigs = {}
        for i in range(min(a.warmup, n - 1), n):
            s = ad.evaluate(mk_ctx(by, i, tf))
            if s is not None: sigs[i] = key(s)
    if "liveness" in a.probes:
        months = {}
        for i in sigs: m = datetime.fromtimestamp(bars[i]["time"], tz=timezone.utc).strftime("%Y-%m"); months[m] = months.get(m, 0) + 1
        print(f"liveness: {'FAIL (NEVER FIRES)' if not sigs else 'PASS'}: {len(sigs)} signals over {n - min(a.warmup, n - 1)} bars; per month {dict(sorted(months.items()))}"); failed += not sigs
    if "failclosed" in a.probes:
        keys = getattr(ad, "HTF_KEYS", [k for k in by if k != tf]); bad = []
        if not keys: print("failclosed: SKIPPED (adapter defines no HTF_KEYS and none loaded)")
        for k in keys:
            for mode in ("empty", "short"):
                hit = 0
                for i in idxs[:200]:
                    mod = {kk: vv for kk, vv in by.items()}
                    mod[k] = [] if mode == "empty" else (by.get(k, [])[:5])
                    if ad.evaluate(mk_ctx(mod, i, tf)) is not None: hit += 1
                if hit: bad.append((k, mode, hit))
        if keys: print(f"failclosed: {'FAIL (fail-open: signal produced with missing data) ' + str(bad) if bad else 'PASS'}"); failed += bool(bad)
    if "timeshift" in a.probes and sigs is not None:
        for sh in (3600, -3600):
            moved = {kk: [dict(b, time=b["time"] + sh) for b in vv] for kk, vv in by.items()}; chg = 0
            for i in list(sigs)[:300]:
                if key(ad.evaluate(mk_ctx(moved, i, tf, offset=sh))) != sigs[i]: chg += 1
            print(f"timeshift {sh:+d}s: {chg}/{min(300, len(sigs))} signals changed (time-basis sensitivity; large values mean hour-dependent logic)")
    sys.exit(1 if failed else 0)
if __name__ == "__main__":
    main()
