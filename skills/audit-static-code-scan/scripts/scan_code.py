#!/usr/bin/env python3
"""Heuristic static scanner for trading-system bugs. Read-only. Python files via AST, all text files via regex.
Usage: python scan_code.py --root PROJECT_ROOT --out findings_static.csv [--exclude NAME ...] [--include-ext .py .mq5 .mqh .ts .tsx .bat .ps1 .env]
Output columns: rule_id,severity,file,line,message,snippet   (secrets are masked, never printed in full)
Every hit is a LEAD to verify, not a confirmed bug. Report confirmed issues with evidence."""
import argparse, ast, csv, os, re, sys

EXC = {"node_modules", "__pycache__", ".git", "venv", ".venv", ".pytest_cache", "dist", ".vite", "site-packages"}
TEXT_EXT = {".py", ".mq5", ".mqh", ".ts", ".tsx", ".js", ".bat", ".ps1", ".yml", ".yaml", ".json", ".md", ".txt", ".env", ".ini", ".cfg"}
SECRET_PATTERNS = [
    (re.compile(r"\b\d{8,10}:[A-Za-z0-9_-]{35}\b"), "telegram-bot-token-like"),
    (re.compile(r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----"), "private-key-header"),
    (re.compile(r"(?i)\b(api[_-]?key|secret|token|password|passwd)\b\s*[:=]\s*['\"]?([A-Za-z0-9_\-/+=]{12,})"), "credential-assignment"),
]

def mask(s):
    s = s.strip()
    return (s[:3] + "***(" + str(len(s)) + " chars)") if len(s) > 6 else "***"

class Collector:
    def __init__(self): self.rows = []
    def add(self, rule, sev, file, line, msg, snip=""):
        self.rows.append([rule, sev, file, line, msg, snip.strip()[:160]])

def line_of(src_lines, n):
    return src_lines[n - 1] if 1 <= n <= len(src_lines) else ""

def is_len_call(node):
    return isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "len"

def ends_with_exit(body):
    return bool(body) and isinstance(body[-1], (ast.Return, ast.Raise, ast.Continue, ast.Break))

def scan_python(path, src, col):
    lines = src.splitlines()
    try:
        tree = ast.parse(src)
    except SyntaxError as e:
        col.add("R000", "HIGH", path, e.lineno or 0, f"syntax error: {e.msg}")
        return
    async_funcs = [n for n in ast.walk(tree) if isinstance(n, ast.AsyncFunctionDef)]
    for node in ast.walk(tree):
        ln = getattr(node, "lineno", 0)
        # R001 silent exception swallowing
        if isinstance(node, ast.ExceptHandler):
            body = node.body
            silent = all(isinstance(b, (ast.Pass, ast.Continue)) or (isinstance(b, ast.Return) and (b.value is None or isinstance(b.value, ast.Constant))) for b in body)
            if silent:
                kind = "bare except" if node.type is None else "except " + (ast.unparse(node.type) if hasattr(ast, "unparse") else "...")
                col.add("R001", "HIGH" if node.type is None else "MEDIUM", path, ln, f"silent exception swallow ({kind}): failures vanish, state may be inconsistent", line_of(lines, ln))
        # R002 possible fail-open guard: if len(x) >= N: (no else)
        if isinstance(node, ast.If) and isinstance(node.test, ast.Compare) and is_len_call(node.test.left) \
           and any(isinstance(o, (ast.GtE, ast.Gt)) for o in node.test.ops) and not node.orelse and not ends_with_exit(node.body):
            col.add("R002", "HIGH", path, ln, "guard 'if len(...) >= N:' with no else/return: the guarded logic is silently SKIPPED when data is short (fail-open filter?)", line_of(lines, ln))
        # R004 hour/minute combined with and
        if isinstance(node, ast.BoolOp) and isinstance(node.op, ast.And):
            attrs = set()
            for v in node.values:
                if isinstance(v, ast.Compare) and isinstance(v.left, ast.Attribute):
                    attrs.add(v.left.attr)
            if "hour" in attrs and "minute" in attrs:
                col.add("R004", "HIGH", path, ln, "hour and minute compared separately with 'and': e.g. hour>=20 and minute>=45 only matches minutes 45-59 of each hour; compare (hour, minute) tuples or total minutes", line_of(lines, ln))
        # R005 hardcoded hour comparisons (time-basis inventory)
        if isinstance(node, ast.Compare) and isinstance(node.left, ast.Attribute) and node.left.attr in ("hour", "weekday", "day") \
           and any(isinstance(c, ast.Constant) and isinstance(c.value, int) for c in node.comparators):
            col.add("R005", "INFO", path, ln, f"hardcoded .{node.left.attr} comparison: add to time-basis table (UTC? broker time? exchange-local? DST-aware?)", line_of(lines, ln))
        if isinstance(node, ast.Call):
            fn = ast.unparse(node.func) if hasattr(ast, "unparse") else ""
            # R003 wall clock
            if fn in ("datetime.now", "datetime.utcnow", "datetime.datetime.now", "datetime.datetime.utcnow", "time.localtime", "date.today"):
                col.add("R003", "LOW", path, ln, f"wall-clock call {fn}(): wrong for historical bars/replay; naive or local-time risk", line_of(lines, ln))
            # R019 naive fromtimestamp
            if fn.endswith("fromtimestamp") and not any(k.arg == "tz" for k in node.keywords) and len(node.args) < 2:
                col.add("R019", "MEDIUM", path, ln, "fromtimestamp without tz: result is machine-local naive time", line_of(lines, ln))
            # R013 dangerous calls
            if fn in ("eval", "exec", "os.system", "pickle.loads", "pickle.load"):
                col.add("R013", "HIGH", path, ln, f"dangerous call {fn}", line_of(lines, ln))
            if fn.startswith("subprocess.") and any(k.arg == "shell" and isinstance(k.value, ast.Constant) and k.value.value is True for k in node.keywords):
                col.add("R013", "HIGH", path, ln, "subprocess with shell=True", line_of(lines, ln))
            # R023 http without timeout
            if fn.split(".")[0] in ("requests", "httpx") and fn.split(".")[-1] in ("get", "post", "put", "delete", "request") and not any(k.arg == "timeout" for k in node.keywords):
                col.add("R023", "MEDIUM", path, ln, f"{fn} without timeout: can hang the loop", line_of(lines, ln))
            if any(k.arg == "verify" and isinstance(k.value, ast.Constant) and k.value.value is False for k in node.keywords):
                col.add("R013", "MEDIUM", path, ln, "TLS verification disabled (verify=False)", line_of(lines, ln))
            # R015 SQL string building
            if fn.split(".")[-1] in ("execute", "executemany", "executescript") and node.args:
                a0 = node.args[0]
                if isinstance(a0, (ast.JoinedStr, ast.BinOp)) or (isinstance(a0, ast.Call) and isinstance(a0.func, ast.Attribute) and a0.func.attr == "format"):
                    col.add("R015", "HIGH", path, ln, "SQL built with f-string/concatenation/format: injection and quoting bugs; use parameters", line_of(lines, ln))
            # R020 randomness in execution-like code
            if fn.startswith("random."):
                col.add("R020", "INFO", path, ln, f"{fn}: if this randomizes size/timing across accounts, review firm copy-trading policy (never to disguise prohibited activity)", line_of(lines, ln))
        # R012 mutable defaults
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for d in list(node.args.defaults) + [x for x in node.args.kw_defaults if x]:
                if isinstance(d, (ast.List, ast.Dict, ast.Set)):
                    col.add("R012", "LOW", path, ln, f"mutable default argument in {node.name}", line_of(lines, ln))
        # R021 take_profit = 0
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant) and node.value.value in (0, 0.0):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id.lower() in ("take_profit", "tp"):
                    col.add("R021", "LOW", path, ln, "TP assigned 0: verify every consumer treats 0 as 'no TP' (a naive 'price >= tp' check fires instantly)", line_of(lines, ln))
    # R014 blocking sleep in async functions
    for af in async_funcs:
        for n in ast.walk(af):
            if isinstance(n, ast.Call) and ast.unparse(n.func) == "time.sleep":
                col.add("R014", "MEDIUM", path, n.lineno, f"time.sleep inside async def {af.name}: blocks the event loop (heartbeats, dispatch stall)", line_of(lines, n.lineno))

REGEX_RULES = [
    ("R006", "HIGH", re.compile(r"0\.0\.0\.0"), "binds/listens on all interfaces: confirm intended and firewalled/authenticated"),
    ("R006", "HIGH", re.compile(r"allow_origins\s*=\s*\[\s*['\"]\*['\"]\s*\]|Access-Control-Allow-Origin['\"]?\s*[:,]\s*['\"]\*"), "CORS wildcard"),
    ("R008", "MEDIUM", re.compile(r"[A-Za-z]:[\\/]+Users[\\/]+[^\\/\s'\"]+", re.I), "hardcoded user-profile path: breaks on another machine/user"),
    ("R010", "LOW", re.compile(r"\b(TODO|FIXME|HACK|XXX)\b"), "unresolved marker"),
    ("R007", "HIGH", re.compile(r"if\s+not\s+\w*(token|secret|api_key|auth)\w*\s*:\s*(#.*)?$", re.I), "possible auth fail-open when secret unset: verify the branch denies, not allows"),
    ("R024", "MEDIUM", re.compile(r"debug\s*=\s*True", re.I), "debug mode enabled"),
]

def scan_text(path, src, col):
    lines = src.splitlines()
    for i, ln in enumerate(lines, 1):
        for rid, sev, rx, msg in REGEX_RULES:
            if rx.search(ln):
                col.add(rid, sev, path, i, msg, ln)
        for rx, label in SECRET_PATTERNS:
            m = rx.search(ln)
            if m:
                val = m.group(m.lastindex) if m.lastindex else m.group(0)
                col.add("R009", "HIGH", path, i, f"possible secret ({label}): {mask(val)}", "<masked>")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--exclude", nargs="*", default=[])
    ap.add_argument("--include-ext", nargs="*", default=None)
    a = ap.parse_args()
    exts = set(a.include_ext) if a.include_ext else TEXT_EXT
    col = Collector(); nfiles = 0
    for dp, dn, fn in os.walk(a.root):
        dn[:] = [d for d in dn if d not in EXC and d not in a.exclude]
        for f in fn:
            ext = os.path.splitext(f)[1].lower()
            if f == ".env" or ext in exts:
                p = os.path.join(dp, f)
                try:
                    src = open(p, encoding="utf-8", errors="replace").read()
                except OSError:
                    continue
                nfiles += 1
                if ext == ".py":
                    scan_python(p, src, col)
                scan_text(p, src, col)
    with open(a.out, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(["rule_id", "severity", "file", "line", "message", "snippet"]); w.writerows(col.rows)
    by = {}
    for r in col.rows: by[r[0]] = by.get(r[0], 0) + 1
    print(f"scanned {nfiles} files, {len(col.rows)} leads -> {a.out}"); print("by rule:", dict(sorted(by.items())))
if __name__ == "__main__":
    main()
