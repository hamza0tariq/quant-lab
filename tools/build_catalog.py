#!/usr/bin/env python3
"""
Quant Lab Knowledgebase Auto-Catalog Indexer
Scans all documents in Quant Lab/knowledgebase/ and compiles catalog.json for autonomous skills and Graphify.
"""

import os
import sys
import json
import re
from datetime import datetime
from pathlib import Path

KB_ROOT = Path(__file__).resolve().parent.parent / "knowledgebase"
OUTPUT_FILE = KB_ROOT / "catalog.json"

def parse_frontmatter(content: str):
    """Extracts YAML frontmatter if present."""
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n", content, re.DOTALL)
    if not match:
        return {}, content
    yaml_text = match.group(1)
    body = content[match.end():]
    data = {}
    for line in yaml_text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if ":" in line:
            k, v = line.split(":", 1)
            k = k.strip()
            v = v.strip().strip('"').strip("'")
            if v.startswith("[") and v.endswith("]"):
                v = [item.strip().strip('"').strip("'") for item in v[1:-1].split(",") if item.strip()]
            data[k] = v
    return data, body

def extract_first_header(content: str) -> str:
    """Extracts the first markdown header as fallback title."""
    for line in content.splitlines():
        line = line.strip()
        if line.startswith("# "):
            return line[2:].strip()
    return ""

def build_catalog():
    print(f"Scanning knowledgebase at {KB_ROOT}...")
    documents = []
    domain_counts = {}

    for root, dirs, files in os.walk(KB_ROOT):
        # Skip hidden or output directories
        if "graphify-out" in root or ".git" in root:
            continue
        
        rel_root = os.path.relpath(root, KB_ROOT)
        if rel_root == ".":
            domain = "root"
        else:
            domain = rel_root.split(os.sep)[0]

        for file in files:
            if file == "catalog.json" or file.startswith("."):
                continue

            file_path = Path(root) / file
            rel_path = str(file_path.relative_to(KB_ROOT)).replace("\\", "/")

            doc_info = {
                "filename": file,
                "relative_path": rel_path,
                "domain": domain,
                "subfolder": rel_root.replace("\\", "/"),
                "extension": file_path.suffix.lower(),
                "size_bytes": file_path.stat().st_size,
                "last_modified": datetime.fromtimestamp(file_path.stat().st_mtime).isoformat()
            }

            # If markdown, inspect content
            if doc_info["extension"] == ".md":
                try:
                    content = file_path.read_text(encoding="utf-8", errors="replace")
                    meta, body = parse_frontmatter(content)
                    title = meta.get("title") or extract_first_header(body) or file
                    doc_info["title"] = title
                    doc_info["metadata"] = meta
                except Exception as e:
                    doc_info["title"] = file
                    doc_info["metadata"] = {"error": str(e)}
            elif doc_info["extension"] == ".json":
                doc_info["title"] = file
                doc_info["metadata"] = {"type": "structured_data"}
            else:
                doc_info["title"] = file
                doc_info["metadata"] = {}

            documents.append(doc_info)
            domain_counts[domain] = domain_counts.get(domain, 0) + 1

    catalog = {
        "catalog_version": "1.0.0",
        "generated_at": datetime.now().isoformat(),
        "total_documents": len(documents),
        "domain_counts": domain_counts,
        "documents": documents
    }

    OUTPUT_FILE.write_text(json.dumps(catalog, indent=2), encoding="utf-8")
    print(f"Catalog successfully compiled with {len(documents)} documents across {len(domain_counts)} domains.")
    print(f"Output saved to: {OUTPUT_FILE}")

if __name__ == "__main__":
    build_catalog()
