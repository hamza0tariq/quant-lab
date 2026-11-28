"""
intake.intake_coordinator
Unified Multi-Modal Research Intake Coordinator.
Accepts YouTube URLs, SSRN/web links, PDF files, and raw trading text ideas.
Enforces deduplication via ingestion_ledger.json, saves dossiers to knowledgebase/,
and enqueues items into the AI extraction queue.
Operates 100% independently via CLI or daemon.
"""

import os
import sys
import json
import hashlib
import logging
import argparse
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime

LAB_ROOT = Path(__file__).parent.parent
if str(LAB_ROOT) not in sys.path:
    sys.path.insert(0, str(LAB_ROOT))

from intake.parsers.pdf_extractor import PDFExtractor
from intake.scrapers.youtube_scraper import YouTubeScraper
from common.schemas import RawMediaItem
from common.queue_manager import QueueManager

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("IntakeCoordinator")


class IntakeCoordinator:
    def __init__(self):
        self.queue_mgr = QueueManager()
        self.ledger_path = LAB_ROOT / "intake" / "ledger" / "ingestion_ledger.json"
        self.ledger_path.parent.mkdir(parents=True, exist_ok=True)
        self.ledger = self._load_ledger()
        self.yt_scraper = YouTubeScraper(output_dir=LAB_ROOT / "knowledgebase" / "transcripts")

    def _load_ledger(self) -> Dict[str, Any]:
        if not self.ledger_path.exists():
            with open(self.ledger_path, "w", encoding="utf-8") as f:
                json.dump({"items": {}, "updated_at": datetime.utcnow().isoformat()}, f, indent=2)
            return {"items": {}}
        try:
            with open(self.ledger_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {"items": {}}

    def _save_ledger(self):
        with open(self.ledger_path, "w", encoding="utf-8") as f:
            json.dump(self.ledger, f, indent=2, default=str)

    def is_already_ingested(self, item_id: str) -> bool:
        return item_id in self.ledger.get("items", {})

    def mark_ingested(self, item: RawMediaItem):
        if "items" not in self.ledger:
            self.ledger["items"] = {}
        self.ledger["items"][item.item_id] = {
            "title": item.title,
            "source_type": item.source_type,
            "url": item.url,
            "ingested_at": item.ingested_at.isoformat()
        }
        self._save_ledger()

    def ingest_raw_idea(self, idea_text: str, author: str = "User") -> Dict[str, Any]:
        """Ingests a conversational raw trading idea from Telegram or Web."""
        item_id = "IDEA-" + hashlib.sha256(idea_text.encode("utf-8")).hexdigest()[:10]
        raw_item = RawMediaItem(
            source_type="raw_idea",
            item_id=item_id,
            title=f"Idea: {idea_text[:40]}...",
            channel_or_author=author,
            raw_text=idea_text
        )
        self.mark_ingested(raw_item)
        self.queue_mgr.enqueue("extraction", item_id, raw_item.model_dump())
        logger.info(f"Ingested raw trading idea: {item_id}")
        return {"success": True, "item_id": item_id, "status": "enqueued_for_ai_extraction"}

    def ingest_pdf(self, pdf_path: str) -> Dict[str, Any]:
        """Ingests an academic paper or strategy PDF document."""
        extractor = PDFExtractor()
        res = extractor.extract_text_from_pdf(pdf_path)
        if not res["success"]:
            return res

        item_id = "PDF-" + hashlib.sha256(Path(pdf_path).name.encode("utf-8")).hexdigest()[:10]
        raw_item = RawMediaItem(
            source_type="pdf_upload",
            item_id=item_id,
            title=res["title"],
            raw_text=res["text"]
        )
        self.mark_ingested(raw_item)
        self.queue_mgr.enqueue("extraction", item_id, raw_item.model_dump())
        logger.info(f"Ingested research PDF: {item_id} ({res['title']})")
        return {"success": True, "item_id": item_id, "status": "enqueued_for_ai_extraction"}

    def ingest_youtube_url(self, url: str) -> Dict[str, Any]:
        """Ingests a YouTube video, Short, or Reel."""
        video_id = self.yt_scraper.extract_video_id(url)
        if not video_id:
            return {"success": False, "error": f"Invalid YouTube URL: {url}"}

        item_id = f"YT-{video_id}"
        if self.is_already_ingested(item_id):
            logger.info(f"Video {item_id} already exists in ingestion ledger. Skipping.")
            return {"success": True, "item_id": item_id, "status": "already_ingested"}

        transcript_data = self.yt_scraper.fetch_transcript(video_id)
        if not transcript_data or not transcript_data.get("full_text"):
            return {"success": False, "error": f"No transcript available for video {video_id}"}

        raw_item = RawMediaItem(
            source_type="youtube_short" if "/shorts/" in url else "youtube_video",
            item_id=item_id,
            title=transcript_data.get("title") or f"YouTube Video {video_id}",
            url=url,
            raw_text=transcript_data["full_text"]
        )
        self.mark_ingested(raw_item)
        self.queue_mgr.enqueue("extraction", item_id, raw_item.model_dump())
        logger.info(f"Ingested YouTube video: {item_id}")
        return {"success": True, "item_id": item_id, "status": "enqueued_for_ai_extraction"}


def main():
    parser = argparse.ArgumentParser(description="Multi-Modal Intake Coordinator")
    parser.add_argument("--url", help="YouTube or SSRN URL to ingest")
    parser.add_argument("--pdf", help="Path to research PDF file to ingest")
    parser.add_argument("--idea", help="Raw trading idea text to ingest")
    parser.add_argument("--status", action="store_true", help="Print ledger status and queue depths")
    args = parser.parse_args()

    coordinator = IntakeCoordinator()

    if args.status:
        ledger = coordinator._load_ledger()
        depths = coordinator.queue_mgr.get_queue_depth()
        print("\n=== INTAKE LEDGER & QUEUE STATUS ===")
        print(f"Total Ingested Items in Ledger: {len(ledger.get('items', {}))}")
        print("Active Queue Depths:")
        print(json.dumps(depths, indent=2))
        return

    if args.url:
        res = coordinator.ingest_youtube_url(args.url)
        print(json.dumps(res, indent=2))
        return

    if args.pdf:
        res = coordinator.ingest_pdf(args.pdf)
        print(json.dumps(res, indent=2))
        return

    if args.idea:
        res = coordinator.ingest_raw_idea(args.idea)
        print(json.dumps(res, indent=2))
        return


if __name__ == "__main__":
    main()
