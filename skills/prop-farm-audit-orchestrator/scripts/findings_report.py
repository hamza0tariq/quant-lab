#!/usr/bin/env python3
"""Merge findings.csv into a ranked Markdown report.
CSV columns (header required): id,severity,category,title,file,lines,scenario,evidence,impact,recommendation,status
severity in {CRITICAL,HIGH,MEDIUM,LOW,INFO}. Usage: python findings_report.py findings.csv report.md"""
import csv, sys, collections
ORDER = ["CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO"]
def main(src, dst):
    rows = list(csv.DictReader(open(src, encoding="utf-8", newline="")))
    for r in rows:
        r["severity"] = (r.get("severity") or "INFO").strip().upper()
    rows.sort(key=lambda r: (ORDER.index(r["severity"]) if r["severity"] in ORDER else 9, r.get("id", "")))
    cnt = collections.Counter(r["severity"] for r in rows)
    with open(dst, "w", encoding="utf-8") as f:
        f.write("# Audit findings\n\n")
        f.write("Counts: " + ", ".join(f"{s}={cnt.get(s,0)}" for s in ORDER) + f", total={len(rows)}\n\n")
        for s in ORDER:
            grp = [r for r in rows if r["severity"] == s]
            if not grp:
                continue
            f.write(f"## {s}\n\n")
            for r in grp:
                f.write(f"### {r.get('id','?')} {r.get('title','')}\n")
                for k in ("category", "file", "lines", "scenario", "status"):
                    if r.get(k):
                        f.write(f"- {k}: {r[k]}\n")
                for k in ("evidence", "impact", "recommendation"):
                    if r.get(k):
                        f.write(f"- {k}: {r[k]}\n")
                f.write("\n")
    print(f"wrote {dst} ({len(rows)} findings)")
if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
