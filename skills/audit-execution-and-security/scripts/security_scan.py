#!/usr/bin/env python3
"""Security and control-plane scan for a FastAPI/ZeroMQ trading hub. Read-only.
1) Routes: lists every FastAPI/Starlette route and websocket and whether an auth dependency is visible (heuristic).
2) Auth fail-open: finds auth helpers that allow access when the secret is unset.
3) Bind addresses, CORS wildcards, debug flags, tunnels, secrets in repo, .env tracked by git.
4) Optional: parse `netstat -ano` output saved to a file to list LISTENING sockets for given ports (proves runtime binding; static config is NOT proof).
Usage: python security_scan.py --root PROJECT_ROOT --out security_findings.csv [--netstat netstat.txt --ports 5556 5557 8000 5173]
Findings are leads to verify by reading the cited lines."""
import argparse, ast, csv, os, re

METHODS = {"get", "post", "put", "delete", "patch", "websocket", "api_route"}
AUTH_NAME = re.compile(r"(auth|token|verify|require|current_user|api_key|secure|permission|login)", re.I)
EXC = {"node_modules", "__pycache__", ".git", "venv", ".venv", "dist"}

def route_info(tree, path, src_lines, rows):
    router_auth = {}
    for n in ast.walk(tree):
        if isinstance(n, ast.Call):
            fn = ast.unparse(n.func)
            if fn.endswith("APIRouter") or fn.endswith("include_router") or fn.endswith("FastAPI"):
                has = any(k.arg == "dependencies" for k in n.keywords)
                router_auth[n.lineno] = (fn, has)
    global_auth = any(has for _, has in router_auth.values())
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for d in n.decorator_list:
                if isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and d.func.attr in METHODS:
                    route = d.args[0].value if d.args and isinstance(d.args[0], ast.Constant) else "?"
                    dep_in_deco = any(k.arg == "dependencies" for k in d.keywords)
                    dep_in_sig = False
                    for df in list(n.args.defaults) + [x for x in n.args.kw_defaults if x]:
                        if isinstance(df, ast.Call) and ast.unparse(df.func).endswith("Depends") and df.args and AUTH_NAME.search(ast.unparse(df.args[0])):
                            dep_in_sig = True
                    body_auth = bool(AUTH_NAME.search("\n".join(src_lines[n.lineno - 1:n.end_lineno])) and re.search(r"(401|403|HTTPException|close\(code)", "\n".join(src_lines[n.lineno - 1:n.end_lineno])))
                    authed = dep_in_deco or dep_in_sig or body_auth
                    risky = bool(re.search(r"(halt|close[-_]?all|flatten|kill|shutdown|restart|delete|cluster|account|toggle|override|manual|signal|command|settings|resume|freeze|unfreeze|execute|order)", route + n.name, re.I))
                    sev = "INFO" if authed or global_auth else ("CRITICAL" if risky and d.func.attr != "get" else "HIGH" if risky else "MEDIUM")
                    rows.append(["R100", sev, path, n.lineno, f"{d.func.attr.upper()} {route} ({n.name}): auth dependency {'visible' if authed else ('router-level only' if global_auth else 'NOT visible')}; sensitive-name={risky}", ""])

def scan_file(path, rows):
    try: src = open(path, encoding="utf-8", errors="replace").read()
    except OSError: return
    lines = src.splitlines()
    if path.endswith(".py"):
        try: tree = ast.parse(src)
        except SyntaxError: tree = None
        if tree: route_info(tree, path, lines, rows)
        for i, ln in enumerate(lines, 1):
            if re.search(r"if\s+not\s+\w*(token|secret|api_key|auth_token)\w*\s*:", ln, re.I):
                nxt = lines[i] if i < len(lines) else ""
                if re.search(r"return\s+(True|None)\b|pass\b|yield|dev mode|allow", nxt, re.I) and not re.search(r"raise|401|403|503|exit", nxt, re.I):
                    rows.append(["R101", "CRITICAL", path, i, "auth helper appears to ALLOW access when the secret is unset (fail-open). Must refuse to start or return 503 unless an explicit insecure-dev flag is set", ln.strip()])
        for i, ln in enumerate(lines, 1):
            if re.search(r"allow_origins\s*=\s*\[\s*['\"]\*", ln) or re.search(r"allow_credentials\s*=\s*True", ln) and re.search(r"\*", "\n".join(lines[max(0, i - 3):i + 3])):
                rows.append(["R102", "HIGH", path, i, "CORS wildcard (and/or credentials with wildcard)", ln.strip()])
            if re.search(r"(host|bind)\s*[=:]\s*['\"]0\.0\.0\.0['\"]|tcp://0\.0\.0\.0", ln) or re.search(r"SLAVE_ROUTER_HOST\s*=\s*0\.0\.0\.0", ln):
                rows.append(["R103", "HIGH", path, i, "all-interfaces bind: confirm firewall/auth; execution sockets should be localhost unless a remote slave is required", ln.strip()])
    for i, ln in enumerate(lines, 1):
        if re.search(r"\b(zmq\.CURVE|curve_server|set_curve)", ln): rows.append(["R104", "INFO", path, i, "CURVE encryption/auth configured (good)", ln.strip()])
        if re.search(r"cloudflared|trycloudflare|ngrok|tunnel", ln, re.I) and path.endswith((".yml", ".yaml", ".ps1", ".bat", ".md", ".json")):
            rows.append(["R105", "MEDIUM", path, i, "tunnel/public exposure reference: confirm an access policy and API auth protect every route", ln.strip()])
        if re.search(r"(API_AUTH_TOKEN|CONTROL_TOKEN)\s*=\s*$", ln): rows.append(["R106", "HIGH", path, i, "auth token variable is empty in a config file", ln.strip()])

def gitignore_check(root, rows):
    gi = os.path.join(root, ".gitignore")
    txt = open(gi, encoding="utf-8", errors="replace").read() if os.path.exists(gi) else ""
    if os.path.isdir(os.path.join(root, ".git")) and not re.search(r"^\s*\.env\s*$", txt, re.M):
        rows.append(["R107", "HIGH", gi, 0, ".git exists but .env is not ignored: secrets may be committed", ""])

def netstat(path, ports, rows):
    txt = open(path, encoding="utf-16" if open(path, "rb").read(2) in (b"\xff\xfe", b"\xfe\xff") else "utf-8", errors="replace").read()
    seen = {}
    for ln in txt.splitlines():
        m = re.match(r"\s*TCP\s+(\S+):(\d+)\s+\S+\s+LISTENING\s+(\d+)", ln)
        if m and int(m.group(2)) in ports: seen[int(m.group(2))] = (m.group(1), m.group(3))
    for p in ports:
        if p not in seen: rows.append(["R110", "INFO", path, 0, f"port {p}: no LISTENING socket in this capture (service down at capture time? then this proves NOTHING about its bind address)", ""])
        else:
            addr, pid = seen[p]; rows.append(["R111", "HIGH" if addr in ("0.0.0.0", "[::]", "::") else "INFO", path, 0, f"port {p} listening on {addr} (pid {pid})" + (": reachable from the network" if addr in ("0.0.0.0", "[::]", "::") else ": loopback/local only"), ""])

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--root", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--netstat"); ap.add_argument("--ports", nargs="*", type=int, default=[5556, 5557, 8000, 5173]); a = ap.parse_args(); rows = []
    for dp, dn, fn in os.walk(a.root):
        dn[:] = [d for d in dn if d not in EXC]
        for f in fn:
            if f.endswith((".py", ".yml", ".yaml", ".ps1", ".bat", ".json", ".env", ".md", ".ts", ".tsx")) or f == ".env":
                scan_file(os.path.join(dp, f), rows)
    gitignore_check(a.root, rows)
    if a.netstat: netstat(a.netstat, a.ports, rows)
    with open(a.out, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(["rule_id", "severity", "file", "line", "message", "snippet"]); w.writerows(rows)
    sev = {}
    for r in rows: sev[r[1]] = sev.get(r[1], 0) + 1
    print(f"{len(rows)} items -> {a.out}; by severity: {sev}")
if __name__ == "__main__":
    main()
