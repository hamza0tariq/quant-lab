"""
Evolution Module - Persistent Ingestion Ledger & Deduplication Engine
Part of Master Quant Lab Protocol v3.0 Autonomous Evolution Engine.

Maintains a permanent, persistent record of processed video IDs, Shorts, channels,
and timestamps to prevent duplicate API calls, duplicate transcript processing,
and redundant note creation.
"""

import json
import logging
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime

logger = logging.getLogger("IngestionLedger")


class IngestionLedger:
    def __init__(self, ledger_path: Optional[Path] = None):
        self.base_dir = Path(__file__).parent.parent / "knowledge_base"
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.ledger_file = ledger_path or (self.base_dir / "ingestion_ledger.json")
        self.ledger_data = self._load_ledger()
        self._backfill_from_existing_transcripts()

    def _load_ledger(self) -> Dict[str, Any]:
        """Load persistent ledger from disk or initialize fresh structure."""
        if self.ledger_file.exists():
            try:
                with open(self.ledger_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"Error loading ledger file: {e}. Initializing fresh ledger.")
        
        return {
            "version": "1.0",
            "last_updated": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC"),
            "total_videos_processed": 0,
            "channels": {},
            "processed_videos": {}
        }

    def _save_ledger(self):
        """Save ledger state to JSON file."""
        self.ledger_data["last_updated"] = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
        self.ledger_data["total_videos_processed"] = len(self.ledger_data.get("processed_videos", {}))
        
        with open(self.ledger_file, "w", encoding="utf-8") as f:
            json.dump(self.ledger_data, f, indent=2, ensure_ascii=False)

    def _backfill_from_existing_transcripts(self):
        """Scan existing transcripts on disk to backfill ledger if empty."""
        transcripts_dir = self.base_dir / "transcripts"
        if not transcripts_dir.exists():
            return

        modified = False
        for json_file in transcripts_dir.glob("*_transcript.json"):
            video_id = json_file.stem.replace("_transcript", "")
            if video_id not in self.ledger_data["processed_videos"]:
                try:
                    with open(json_file, "r", encoding="utf-8") as fp:
                        raw = json.load(fp)
                    self.ledger_data["processed_videos"][video_id] = {
                        "video_id": video_id,
                        "title": raw.get("title", f"Video {video_id}"),
                        "channel": raw.get("channel", "Unknown Channel"),
                        "url": f"https://www.youtube.com/watch?v={video_id}",
                        "processed_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC"),
                        "word_count": raw.get("total_words", 0),
                        "status": "SUCCESS"
                    }
                    modified = True
                except Exception:
                    pass

        if modified:
            self._save_ledger()

    def is_video_processed(self, video_id: str) -> bool:
        """Check if video ID is already recorded in ledger."""
        if not video_id:
            return False
        return video_id in self.ledger_data.get("processed_videos", {})

    def record_video(
        self,
        video_id: str,
        title: str,
        channel: str,
        url: str,
        status: str = "SUCCESS",
        word_count: int = 0,
        note_path: Optional[str] = None,
        hypothesis_path: Optional[str] = None
    ):
        """Record processed video entry in ledger."""
        self.ledger_data["processed_videos"][video_id] = {
            "video_id": video_id,
            "title": title,
            "channel": channel,
            "url": url,
            "processed_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC"),
            "status": status,
            "word_count": word_count,
            "note_path": str(note_path) if note_path else None,
            "hypothesis_path": str(hypothesis_path) if hypothesis_path else None
        }
        self._save_ledger()

    def record_channel(self, channel_name: str, channel_url: str, total_discovered: int, new_ingested: int):
        """Record or update channel stats in ledger."""
        if "channels" not in self.ledger_data:
            self.ledger_data["channels"] = {}
            
        self.ledger_data["channels"][channel_name] = {
            "channel_name": channel_name,
            "channel_url": channel_url,
            "last_scraped_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC"),
            "total_discovered": total_discovered,
            "new_ingested": new_ingested
        }
        self._save_ledger()

    def get_summary(self) -> Dict[str, Any]:
        """Return high-level summary of processed items."""
        return {
            "total_videos_processed": len(self.ledger_data.get("processed_videos", {})),
            "channels_tracked": len(self.ledger_data.get("channels", {})),
            "last_updated": self.ledger_data.get("last_updated")
        }
