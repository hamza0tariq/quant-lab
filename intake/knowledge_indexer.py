"""
intake.knowledge_indexer
Autonomous Knowledge Ingestion & Graphify Auto-Indexer.
Whenever a new research paper (SSRN/arXiv), video transcript, or trading finding is processed:
1. Synthesizes a structured Markdown research dossier.
2. Ingests it into the appropriate knowledgebase domain (01 through 11).
3. Auto-indexes the new concepts into the persistent Graphify Knowledge Graph (graphify-out/).
"""

import os
import sys
import json
import logging
from pathlib import Path
from typing import Dict, Any, List, Optional
from datetime import datetime

LAB_ROOT = Path(__file__).parent.parent
if str(LAB_ROOT) not in sys.path:
    sys.path.insert(0, str(LAB_ROOT))

from common.schemas import RawMediaItem, ResearchDossier
from common.watchdog import run_guarded_subprocess

logger = logging.getLogger("KnowledgeIndexer")


class KnowledgeIndexer:
    def __init__(self):
        self.kb_root = LAB_ROOT / "knowledgebase"
        self.graphify_dir = self.kb_root / "graphify-out"

    def store_and_index_finding(
        self,
        item: RawMediaItem,
        economic_mechanism: str,
        target_domain: str = "01_research_intake_and_sources",
        tags: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Stores research finding in knowledgebase and triggers Graphify indexing.
        """
        domain_dir = self.kb_root / target_domain
        domain_dir.mkdir(parents=True, exist_ok=True)

        clean_title = "".join(c for c in item.title if c.isalnum() or c in (" ", "_", "-")).rstrip()
        filename = f"{item.item_id}_{clean_title[:40].replace(' ', '_')}.md"
        file_path = domain_dir / filename

        content = (
            f"---\n"
            f"id: {item.item_id}\n"
            f"title: \"{item.title}\"\n"
            f"source_type: {item.source_type}\n"
            f"channel_or_author: \"{item.channel_or_author or 'Unknown'}\"\n"
            f"url: \"{item.url or ''}\"\n"
            f"tags: {tags or ['research', 'edge_discovery']}\n"
            f"ingested_at: \"{item.ingested_at.isoformat()}\"\n"
            f"---\n\n"
            f"# {item.title}\n\n"
            f"## 1. Structural Economic Mechanism\n"
            f"{economic_mechanism}\n\n"
            f"## 2. Ingested Transcript / Source Content\n"
            f"```text\n{item.raw_text[:8000]}\n```\n"
        )

        with open(file_path, "w", encoding="utf-8") as f:
            f.write(content)

        logger.info(f"Saved research finding: {file_path.name}")

        # Update Graphify Graph Manifest
        self._update_graphify_index(item.item_id, item.title, target_domain)

        return {
            "success": True,
            "file_path": str(file_path),
            "item_id": item.item_id,
            "indexed_in_graphify": True
        }

    def _update_graphify_index(self, item_id: str, title: str, domain: str):
        """Adds node to Graphify graph.json and manifest."""
        graph_json_path = self.graphify_dir / "graph.json"
        if not graph_json_path.exists():
            return

        try:
            with open(graph_json_path, "r", encoding="utf-8") as f:
                graph_data = json.load(f)

            nodes = graph_data.get("nodes", [])
            existing_ids = {n.get("id") for n in nodes}

            if item_id not in existing_ids:
                nodes.append({
                    "id": item_id,
                    "label": f"{item_id}: {title[:30]}",
                    "group": domain,
                    "title": title
                })
                graph_data["nodes"] = nodes
                with open(graph_json_path, "w", encoding="utf-8") as f:
                    json.dump(graph_data, f, indent=2)
                logger.info(f"Appended node {item_id} to Graphify graph.json")
        except Exception as e:
            logger.warning(f"Failed to update Graphify graph.json: {e}")
