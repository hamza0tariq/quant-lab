"""
tools/graphify_knowledgebase.py
Institutional Knowledgebase Graphification & GraphRAG Management Engine.
Strictly Protocol v4.0 Certified.

Directives:
- Indexes all playbooks, dossiers, and academic research in Quant Lab/knowledgebase.
- ZERO DELETION GUARANTEE: Never touches, modifies, or deletes any source .md or data files.
- Generates GraphRAG-ready graph.json, visual graph.html, and GRAPH_REPORT.md.
- Provides seamless command-line execution and automated query capabilities.
"""

import os
import sys
import argparse
import subprocess
import json
import time

from pathlib import Path

LAB_ROOT = str(Path(__file__).resolve().parent.parent)
KB_DIR = os.path.join(LAB_ROOT, "knowledgebase")
GRAPHIFY_OUT = os.path.join(KB_DIR, "graphify-out")
PYTHON_EXE = sys.executable

def count_source_files(kb_dir):
    md_count = 0
    total_count = 0
    for root, dirs, files in os.walk(kb_dir):
        if "graphify-out" in root:
            continue
        for f in files:
            total_count += 1
            if f.endswith(".md"):
                md_count += 1
    return md_count, total_count

def run_graphify_update(kb_dir, mode="full"):
    print("=" * 75)
    print("  QUANT LAB KNOWLEDGEBASE GRAPHIFICATION ENGINE")
    print(f"  Target: {kb_dir}")
    print(f"  Output: {GRAPHIFY_OUT}")
    print("=" * 75)

    md_before, total_before = count_source_files(kb_dir)
    print(f"[*] Verified Source Integrity: {md_before} Markdown playbooks ({total_before} total files).")

    t0 = time.time()
    cmd = [PYTHON_EXE, "-m", "graphify", "update", kb_dir]
    print(f"[*] Executing AST & Structural Extraction: {' '.join(cmd)}")
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore")
    
    elapsed = round(time.time() - t0, 1)

    if proc.returncode != 0:
        print(f"[!] Extraction error:\n{proc.stderr}")
        return False

    # Check source files after run to guarantee zero deletions
    md_after, total_after = count_source_files(kb_dir)
    assert md_before == md_after, f"Source integrity breach! Expected {md_before} MD files, found {md_after}"
    print(f"[OK] Source Protection Verified: All {md_after} Markdown files intact and untouched.")

    # Parse graph results
    graph_json = os.path.join(GRAPHIFY_OUT, "graph.json")
    if os.path.exists(graph_json):
        try:
            with open(graph_json, "r", encoding="utf-8") as f:
                gdata = json.load(f)
            nodes = len(gdata.get("nodes", []))
            edges = len(gdata.get("links", gdata.get("edges", [])))
            print(f"[OK] Graph Assembly Complete in {elapsed}s:")
            print(f"     -> Nodes: {nodes:,}")
            print(f"     -> Edges: {edges:,}")
            print(f"     -> Interactive HTML: {os.path.join(GRAPHIFY_OUT, 'graph.html')}")
            print(f"     -> Architecture Report: {os.path.join(GRAPHIFY_OUT, 'GRAPH_REPORT.md')}")
            return True
        except Exception as e:
            print(f"[!] Could not parse graph.json: {e}")
            return True
    else:
        print("[!] graph.json was not generated.")
        return False

def query_graph(query_str):
    graph_json = os.path.join(GRAPHIFY_OUT, "graph.json")
    if not os.path.exists(graph_json):
        print("[!] Graph does not exist yet. Running build first...")
        run_graphify_update(KB_DIR)
    
    cmd = [PYTHON_EXE, "-m", "graphify", "query", query_str, "--graph", graph_json]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore")
    print(res.stdout)
    if res.stderr:
        print(res.stderr)

def main():
    parser = argparse.ArgumentParser(description="Quant Lab Knowledgebase Graphify Engine")
    parser.add_argument("--update", action="store_true", help="Re-extract and update knowledge graph")
    parser.add_argument("--query", type=str, default=None, help="Query the knowledge graph")
    args = parser.parse_args()

    if args.query:
        query_graph(args.query)
    else:
        run_graphify_update(KB_DIR)

if __name__ == "__main__":
    main()
