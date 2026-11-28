#!/usr/bin/env python3
"""Check that numbers in Markdown tables match an evidence CSV, with a mandatory mutation test.
Mapping JSON example:
{ "csv_key": "edge", "doc_key_column": 0,
  "doc_to_csv": {"Trades": "n", "Win Rate": "win_rate", "Mean R": "mean_r_median_loss", "PF": "pf"},
  "tolerance": {"default": 0.006, "Win Rate": 0.06, "Trades": 0.5}, "scale": {"Win Rate": 100},   (tolerance = ABSOLUTE difference in the units shown in the doc, after scaling)
  "key_aliases": {"AFZAL": "EDGE_NAS100_AFZAL_WAVY_BASE_H1"} }
Usage: python doc_csv_consistency.py --csv stats.csv --docs docs_folder --map mapping.json [--mutation-test] [--report out.csv]
A document row is matched to a CSV row by key (exact or substring/alias). Every mapped numeric cell is compared. Coverage lists mapped CSV fields never seen in any doc.
--mutation-test copies the docs to a temp dir, changes N numeric cells (one per mapped column where possible), re-runs, and REQUIRES every mutation to be flagged; exit 2 otherwise.
Exit codes: 0 ok, 1 mismatches, 2 mutation test failed. Run mutation test before trusting a 'zero mismatches' result."""
import argparse, csv, json, os, random, re, shutil, sys, tempfile

NUM = re.compile(r"^[+\-]?\$?\d[\d,]*\.?\d*%?$")

def parse_num(s):
    s = s.strip().replace("**", "").replace("`", "")
    if not NUM.match(s): return None
    return float(s.replace("$", "").replace(",", "").replace("%", "").replace("+", ""))

def tables(text):
    lines = text.splitlines(); i = 0
    while i < len(lines):
        if lines[i].lstrip().startswith("|") and i + 1 < len(lines) and re.match(r"^\s*\|?\s*:?-{2,}", lines[i + 1]):
            hdr = [c.strip().strip("*`") for c in lines[i].strip().strip("|").split("|")]; j = i + 2; rows = []
            while j < len(lines) and lines[j].lstrip().startswith("|"):
                rows.append((j, [c.strip() for c in lines[j].strip().strip("|").split("|")])); j += 1
            yield hdr, rows; i = j
        else: i += 1

def check(csv_path, docs, mp):
    rows = list(csv.DictReader(open(csv_path, encoding="utf-8", newline=""))); key = mp["csv_key"]
    by = {r[key]: r for r in rows}; alias = mp.get("key_aliases", {}); scale = mp.get("scale", {}); tol = mp.get("tolerance", {}); d2c = mp["doc_to_csv"]
    seen_fields = set(); issues = []; checked = 0; cells = []
    for dp, _, fs in os.walk(docs):
        for f in fs:
            if not f.lower().endswith(".md"): continue
            p = os.path.join(dp, f); text = open(p, encoding="utf-8", errors="replace").read()
            for hdr, trs in tables(text):
                cols = {h: k for k, h in enumerate(hdr) if h in d2c}
                if not cols: continue
                for ln, cells_row in trs:
                    if len(cells_row) <= mp.get("doc_key_column", 0): continue
                    raw_key = cells_row[mp.get("doc_key_column", 0)].strip("*` ")
                    k = alias.get(raw_key) or (raw_key if raw_key in by else next((c for c in by if c in raw_key or raw_key in c), None))
                    if not k: continue
                    for h, ci in cols.items():
                        if ci >= len(cells_row): continue
                        dv = parse_num(cells_row[ci])
                        if dv is None: continue
                        cv = rows and by[k].get(d2c[h]); cvn = parse_num(str(cv)) if cv not in (None, "") else None
                        seen_fields.add(d2c[h])
                        if cvn is None: issues.append((p, ln, k, h, dv, cv, "CSV value missing/non-numeric")); continue
                        exp = cvn * scale.get(h, 1); t = tol.get(h, tol.get("default", 0.006)); checked += 1
                        cells.append((p, ln, ci, k, h))
                        if abs(dv - exp) > t:
                            issues.append((p, ln, k, h, dv, exp, "MISMATCH"))
    uncovered = sorted(set(d2c.values()) - seen_fields)
    return issues, checked, uncovered, cells

def mutation_test(csv_path, docs, mp, n=5, seed=7):
    tmp = tempfile.mkdtemp(prefix="mut_"); dst = os.path.join(tmp, "docs"); shutil.copytree(docs, dst)
    _, checked, _, cells = check(csv_path, dst, mp)
    if checked == 0: shutil.rmtree(tmp); return False, "no checkable cells found: mapping does not match the documents"
    rnd = random.Random(seed); by_col = {}
    for c in cells: by_col.setdefault(c[4], []).append(c)
    picks = []
    for col in sorted(by_col):
        picks.append(rnd.choice(by_col[col]))
        if len(picks) >= n: break
    muts = []
    for (p, ln, ci, k, h) in picks:
        lines = open(p, encoding="utf-8").read().split("\n"); parts = lines[ln].split("|")
        old = parts[ci + 1]; v = parse_num(old)
        parts[ci + 1] = old.replace(old.strip(), f"{v * 1.37 + 3.11:.4f}".rstrip("0").rstrip(".") if v is not None else old.strip())
        lines[ln] = "|".join(parts); open(p, "w", encoding="utf-8").write("\n".join(lines)); muts.append((p, ln + 1, k, h))
    issues, _, _, _ = check(csv_path, dst, mp)
    flagged = {(i[0], i[1] - 0, i[2], i[3]) for i in issues if i[6] == "MISMATCH"}
    missed = [m for m in muts if (m[0], m[1] - 1, m[2], m[3]) not in {(f[0], f[1], f[2], f[3]) for f in issues if f[6] == "MISMATCH"}]
    shutil.rmtree(tmp)
    return (not missed), f"{len(muts)} mutations planted, {len(muts) - len(missed)} detected" + (f"; MISSED: {missed}" if missed else "")

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--csv", required=True); ap.add_argument("--docs", required=True); ap.add_argument("--map", required=True)
    ap.add_argument("--report", default=None); ap.add_argument("--mutation-test", action="store_true"); a = ap.parse_args()
    mp = json.load(open(a.map, encoding="utf-8"))
    if a.mutation_test:
        ok, msg = mutation_test(a.csv, a.docs, mp); print("MUTATION TEST:", "PASS" if ok else "FAIL", "-", msg)
        if not ok: sys.exit(2)
    issues, checked, uncovered, _ = check(a.csv, a.docs, mp)
    print(f"cells checked: {checked}; mismatches: {len(issues)}; mapped CSV fields never found in docs: {uncovered or 'none'}")
    for p, ln, k, h, dv, ev, why in issues[:50]: print(f"  {why}: {os.path.basename(p)}:{ln} {k} [{h}] doc={dv} csv={ev}")
    if a.report:
        with open(a.report, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f); w.writerow(["file", "line", "key", "column", "doc_value", "csv_value", "issue"]); w.writerows(issues)
    sys.exit(1 if issues else 0)
if __name__ == "__main__":
    main()
