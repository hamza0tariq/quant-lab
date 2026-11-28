#!/usr/bin/env python3
"""
kb_query.py — stdlib-only knowledgebase query CLI (audit part5 §6.6, Phase 1).

Searches three sources and returns ONE JSON contract so every agent
(Muse / Claude Code / Antigravity / chat-panel backends) gets identical,
machine-readable results without scraping prose:

  1. knowledgebase/**/*.md          (frontmatter + headings + body)
  2. knowledgebase/graphify-out/graph.json  (nodes + edges, read directly —
     no `graphify` package needed; it is a build-time dependency only)
  3. transcript .txt files under knowledgebase/ (video_transcripts etc.)

Output contract (always JSON unless --text is given):

  {"query": "...", "results": [
     {"title": "...", "path": "09_.../file.md", "locator": "line 42" |
      "heading: Walk-Forward", "snippet": "<=300 chars", "score": 12.0,
      "type": "md" | "transcript" | "graph"} ]}

Ranking is deterministic: score = sum over query terms of
(3 * title hits + 2 * heading hits + 1 * body hits), case-insensitive
substring counts. Ties break by (path, locator) ascending. No timestamps,
no randomness, no network, no third-party imports (argparse/json/re/
pathlib/sys only).

Usage:
  python3 tools/kb_query.py --query "london open sweep" [--limit 10]
                            [--type md|transcript|graph|all] [--json]
                            [--kb-dir DIR] [--graph FILE]
  python3 tools/kb_query.py "london open sweep"      # positional works too

KB root resolution: --kb-dir > $QUANT_LAB_ROOT/knowledgebase >
<repo>/knowledgebase (repo = parent of tools/).
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

SNIPPET_MAX = 300
TITLE_WEIGHT = 3
HEADING_WEIGHT = 2
BODY_WEIGHT = 1

_TOKEN_RE = re.compile(r"[a-z0-9]+")
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*$", re.M)


def tokenize(text):
    """Lowercase alphanumeric terms; order preserved, duplicates removed."""
    seen = []
    for tok in _TOKEN_RE.findall((text or "").lower()):
        if tok not in seen:
            seen.append(tok)
    return seen


def count_hits(haystack_lower, terms):
    return sum(haystack_lower.count(t) for t in terms)


def make_snippet(text, terms, max_len=SNIPPET_MAX):
    """Window around the first term occurrence; whitespace-collapsed."""
    if not text:
        return ""
    lower = text.lower()
    pos = -1
    for t in terms:
        p = lower.find(t)
        if p != -1 and (pos == -1 or p < pos):
            pos = p
    if pos == -1:
        snippet = text[:max_len]
    else:
        start = max(0, pos - max_len // 3)
        snippet = text[start:start + max_len]
    snippet = re.sub(r"\s+", " ", snippet).strip()
    if len(snippet) > max_len:
        snippet = snippet[:max_len]
    return snippet


def parse_frontmatter_title(text):
    """Hand-rolled frontmatter title extraction (stdlib only, no YAML lib)."""
    if not text.startswith("---"):
        return None
    end = text.find("\n---", 3)
    if end == -1:
        return None
    for line in text[3:end].splitlines():
        m = re.match(r"^title\s*:\s*(.+?)\s*$", line)
        if m:
            return m.group(1).strip().strip('"').strip("'")
    return None


def first_heading(text):
    m = _HEADING_RE.search(text)
    return m.group(2).strip() if m else None


def heading_at(text, pos):
    """Nearest markdown heading at or before character offset pos."""
    current = None
    for m in _HEADING_RE.finditer(text):
        if m.start() > pos:
            break
        current = m.group(2).strip()
    return current


def score_document(title, headings_text, body_text, terms):
    title_hits = count_hits((title or "").lower(), terms)
    heading_hits = count_hits(headings_text.lower(), terms)
    body_hits = count_hits(body_text.lower(), terms)
    return (TITLE_WEIGHT * title_hits + HEADING_WEIGHT * heading_hits
            + BODY_WEIGHT * body_hits)


def search_markdown(kb_dir, terms):
    results = []
    for path in sorted(kb_dir.rglob("*.md")):
        if "graphify-out" in path.parts:
            continue
        try:
            text = path.read_text(errors="ignore")
        except OSError:
            continue
        title = (parse_frontmatter_title(text) or first_heading(text)
                 or path.stem)
        headings_text = " ".join(m.group(2) for m in _HEADING_RE.finditer(text))
        score = score_document(title, headings_text, text, terms)
        if score <= 0:
            continue
        lower = text.lower()
        first_pos = min((lower.find(t) for t in terms if lower.find(t) != -1),
                        default=-1)
        line_no = text.count("\n", 0, first_pos) + 1 if first_pos != -1 else 1
        heading = heading_at(text, first_pos) if first_pos != -1 else None
        locator = f"heading: {heading}" if heading else f"line {line_no}"
        results.append({
            "title": title,
            "path": path.relative_to(kb_dir).as_posix(),
            "locator": locator,
            "snippet": make_snippet(text, terms),
            "score": float(score),
            "type": "md",
        })
    return results


def search_transcripts(kb_dir, terms):
    results = []
    for path in sorted(kb_dir.rglob("*.txt")):
        if "graphify-out" in path.parts:
            continue
        try:
            text = path.read_text(errors="ignore")
        except OSError:
            continue
        score = score_document(path.stem, "", text, terms)
        if score <= 0:
            continue
        lower = text.lower()
        first_pos = min((lower.find(t) for t in terms if lower.find(t) != -1),
                        default=-1)
        line_no = text.count("\n", 0, first_pos) + 1 if first_pos != -1 else 1
        results.append({
            "title": path.stem,
            "path": path.relative_to(kb_dir).as_posix(),
            "locator": f"line {line_no}",
            "snippet": make_snippet(text, terms),
            "score": float(score),
            "type": "transcript",
        })
    return results


def search_graph(graph_path, terms):
    results = []
    if not graph_path or not Path(graph_path).exists():
        return results
    try:
        data = json.loads(Path(graph_path).read_text(errors="ignore"))
    except (OSError, ValueError):
        return results
    nodes = data.get("nodes") or []
    links = data.get("links") or data.get("edges") or []
    labels = {}
    for node in nodes:
        label = node.get("label") or node.get("title") or node.get("id") or ""
        labels[node.get("id")] = label
        haystack = " ".join(str(node.get(k) or "") for k in
                            ("label", "community_name", "source_file",
                             "node_kind", "id"))
        score = score_document(label, node.get("community_name") or "",
                               haystack, terms)
        if score <= 0:
            continue
        results.append({
            "title": label,
            "path": node.get("source_file") or "",
            "locator": node.get("source_location") or f"node {node.get('id')}",
            "snippet": make_snippet(
                f"{label} [{node.get('community_name') or ''}]", terms),
            "score": float(score),
            "type": "graph",
        })
    for link in links:
        src = labels.get(link.get("source"), link.get("source") or "")
        tgt = labels.get(link.get("target"), link.get("target") or "")
        relation = link.get("relation") or ""
        text = f"{src} {relation} {tgt}"
        score = score_document(text, "", text, terms)
        # Only surface an edge when the relation itself or both endpoints
        # match, so single-node hits are not duplicated per incident edge.
        rel_hits = count_hits(relation.lower(), terms)
        both = (count_hits(src.lower(), terms) > 0
                and count_hits(tgt.lower(), terms) > 0)
        if score <= 0 or not (rel_hits > 0 or both):
            continue
        results.append({
            "title": f"{src} -{relation}-> {tgt}",
            "path": "",
            "locator": f"edge {link.get('source')}->{link.get('target')}",
            "snippet": make_snippet(text, terms),
            "score": float(score),
            "type": "graph",
        })
    return results


def resolve_kb_dir(cli_value):
    if cli_value:
        return Path(cli_value)
    env_root = os.environ.get("QUANT_LAB_ROOT")
    if env_root:
        return Path(env_root) / "knowledgebase"
    return Path(__file__).resolve().parent.parent / "knowledgebase"


def search(kb_dir, graph_path, query, limit=10, type_filter="all"):
    terms = tokenize(query)
    results = []
    if terms:
        if type_filter in ("all", "md"):
            results += search_markdown(kb_dir, terms)
        if type_filter in ("all", "transcript"):
            results += search_transcripts(kb_dir, terms)
        if type_filter in ("all", "graph"):
            results += search_graph(graph_path, terms)
    results.sort(key=lambda r: (-r["score"], r["path"], r["locator"],
                                r["title"]))
    if limit is not None and limit >= 0:
        results = results[:limit]
    return {"query": query, "results": results}


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Search the quant lab knowledgebase (stdlib only).")
    ap.add_argument("query_pos", nargs="?", default=None,
                    help="search text (positional alternative to --query)")
    ap.add_argument("--query", dest="query_opt", default=None,
                    help="search text")
    ap.add_argument("--limit", type=int, default=10,
                    help="max results (default 10; -1 = all)")
    ap.add_argument("--type", dest="type_filter", default="all",
                    choices=["all", "md", "transcript", "graph"],
                    help="restrict to one source type (default all)")
    ap.add_argument("--json", dest="as_json", action="store_true",
                    default=True, help="JSON output (default)")
    ap.add_argument("--text", dest="as_json", action="store_false",
                    help="human-readable output instead of JSON")
    ap.add_argument("--kb-dir", default=None,
                    help="knowledgebase directory (default: repo knowledgebase/)")
    ap.add_argument("--graph", default=None,
                    help="graph.json path (default: <kb-dir>/graphify-out/graph.json)")
    args = ap.parse_args(argv)

    query = args.query_opt if args.query_opt is not None else (args.query_pos or "")
    kb_dir = resolve_kb_dir(args.kb_dir)
    graph_path = (Path(args.graph) if args.graph
                  else kb_dir / "graphify-out" / "graph.json")
    limit = None if args.limit < 0 else args.limit
    payload = search(kb_dir, graph_path, query, limit=limit,
                     type_filter=args.type_filter)

    if args.as_json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(f"query: {payload['query']}")
        for r in payload["results"]:
            print(f"[{r['type']}] {r['score']:.0f}  {r['title']}")
            print(f"    {r['path']}  ({r['locator']})")
            print(f"    {r['snippet']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
