#!/usr/bin/env python3
"""Hash snapshots to prove an audit/test run did not modify production data.
Usage:
  python snapshot_hashes.py snapshot --paths PATH [PATH ...] --out snap.json [--exclude NAME ...]
  python snapshot_hashes.py compare --before a.json --after b.json
Exit code 0 = identical, 1 = differences (use in CI-style guards).
Read-only: never modifies the paths it hashes. Secrets files are hashed, never printed."""
import argparse, hashlib, json, os, sys
DEFAULT_EXCLUDE = {"node_modules", "__pycache__", ".git", "venv", ".venv", ".pytest_cache", "dist", ".vite"}

def sha256_file(p, chunk=1 << 20):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()

def snapshot(paths, exclude):
    out = {}
    for root in paths:
        root = os.path.abspath(root)
        if os.path.isfile(root):
            out[root] = {"sha256": sha256_file(root), "size": os.path.getsize(root)}
            continue
        for dp, dn, fn in os.walk(root):
            dn[:] = [d for d in dn if d not in exclude]
            for f in fn:
                p = os.path.join(dp, f)
                try:
                    out[p] = {"sha256": sha256_file(p), "size": os.path.getsize(p)}
                except OSError as e:
                    out[p] = {"error": str(e)}
    return out

def compare(a, b):
    added = sorted(set(b) - set(a)); removed = sorted(set(a) - set(b))
    modified = sorted(k for k in set(a) & set(b) if a[k] != b[k])
    return added, removed, modified

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("snapshot"); s.add_argument("--paths", nargs="+", required=True)
    s.add_argument("--out", required=True); s.add_argument("--exclude", nargs="*", default=[])
    c = sub.add_parser("compare"); c.add_argument("--before", required=True); c.add_argument("--after", required=True)
    a = ap.parse_args()
    if a.cmd == "snapshot":
        snap = snapshot(a.paths, DEFAULT_EXCLUDE | set(a.exclude))
        with open(a.out, "w", encoding="utf-8") as f:
            json.dump(snap, f, indent=1)
        print(f"snapshot: {len(snap)} files -> {a.out}")
        return 0
    A = json.load(open(a.before, encoding="utf-8")); B = json.load(open(a.after, encoding="utf-8"))
    ad, rm, mod = compare(A, B)
    for tag, lst in (("ADDED", ad), ("REMOVED", rm), ("MODIFIED", mod)):
        for k in lst:
            print(f"{tag}: {k}")
    print(f"summary: added={len(ad)} removed={len(rm)} modified={len(mod)}")
    return 0 if not (ad or rm or mod) else 1

if __name__ == "__main__":
    sys.exit(main())
