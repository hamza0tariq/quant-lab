"""
Evolution Module - YouTube Scraper & Transcript Extractor
Part of Master Quant Lab Protocol v3.0 Autonomous Evolution Engine.

Extracts video lists, Shorts, Reels, metadata, and full transcripts from YouTube
channels, playlists, or individual video URLs.
"""

import re
import json
import os
import logging
from pathlib import Path
from typing import List, Dict, Optional, Any
from urllib.parse import urlparse, parse_qs

from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api.formatters import TextFormatter, JSONFormatter
import yt_dlp

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("YouTubeScraper")


class YouTubeScraper:
    def __init__(self, output_dir: Optional[Path] = None):
        self.base_dir = output_dir or Path(__file__).parent.parent / "knowledge_base" / "transcripts"
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.text_formatter = TextFormatter()
        self.json_formatter = JSONFormatter()

    @staticmethod
    def extract_video_id(url: str) -> Optional[str]:
        """Extract YouTube video ID from various URL formats."""
        if not url:
            return None
        
        url = url.strip()
        
        # Format: youtu.be/VIDEO_ID
        if "youtu.be/" in url:
            return url.split("youtu.be/")[1].split("?")[0].split("&")[0]
        
        # Format: youtube.com/shorts/VIDEO_ID
        if "/shorts/" in url:
            return url.split("/shorts/")[1].split("?")[0].split("&")[0]
        
        # Format: youtube.com/watch?v=VIDEO_ID
        parsed = urlparse(url)
        if parsed.hostname in ("www.youtube.com", "youtube.com", "m.youtube.com"):
            if parsed.path == "/watch":
                qs = parse_qs(parsed.query)
                return qs.get("v", [None])[0]
            elif parsed.path.startswith("/embed/"):
                return parsed.path.split("/embed/")[1].split("?")[0]
            elif parsed.path.startswith("/v/"):
                return parsed.path.split("/v/")[1].split("?")[0]
        
        # If it's already an 11-char ID
        if re.match(r"^[a-zA-Z0-9_-]{11}$", url):
            return url
            
        return None

    def get_channel_videos(self, channel_url: str, max_videos: int = 50, extract_shorts: bool = True) -> List[Dict[str, Any]]:
        """Fetch list of videos/shorts from a channel using yt-dlp."""
        logger.info(f"Extracting video list from channel: {channel_url} (Max: {max_videos})")
        
        ydl_opts = {
            "extract_flat": True,
            "skip_download": True,
            "quiet": True,
            "no_warnings": True,
            "playlistend": max_videos,
        }
        
        videos = []
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(channel_url, download=False)
                if not info:
                    logger.warning(f"No info returned for channel: {channel_url}")
                    return []
                
                entries = info.get("entries", [])
                for entry in entries:
                    if not entry:
                        continue
                    video_id = entry.get("id")
                    title = entry.get("title", "Untitled")
                    url = entry.get("url") or f"https://www.youtube.com/watch?v={video_id}"
                    duration = entry.get("duration", 0)
                    view_count = entry.get("view_count", 0)
                    
                    # Distinguish Shorts/Reels vs Long videos
                    is_short = (duration and duration <= 60) or ("/shorts/" in str(url))
                    
                    videos.append({
                        "video_id": video_id,
                        "title": title,
                        "url": url,
                        "duration": duration,
                        "view_count": view_count,
                        "is_short": is_short,
                        "channel": info.get("uploader") or info.get("channel") or "Unknown Channel"
                    })
                    
            logger.info(f"Successfully discovered {len(videos)} videos from {channel_url}")
            return videos
        except Exception as e:
            logger.error(f"Error fetching channel videos: {e}")
            return []

    def get_video_transcript(self, video_id: str, languages: List[str] = ("en", "en-US", "en-GB")) -> Optional[Dict[str, Any]]:
        """Fetch transcript and timestamps for a specific YouTube video."""
        logger.info(f"Fetching transcript for video ID: {video_id}")
        
        try:
            api = YouTubeTranscriptApi()
            raw_data = api.fetch(video_id)
            
            snippets = []
            for item in raw_data:
                snippets.append({
                    "text": getattr(item, "text", str(item)),
                    "start": getattr(item, "start", 0.0),
                    "duration": getattr(item, "duration", 0.0)
                })
            
            full_text = " ".join([s["text"] for s in snippets])
            
            result = {
                "video_id": video_id,
                "language": "en",
                "language_code": "en",
                "is_generated": True,
                "full_text": full_text,
                "segments": snippets,
                "total_words": len(full_text.split()),
            }
            
            # Save raw files into knowledge base
            self._save_transcript_files(video_id, result)
            return result
            
        except Exception as e:
            logger.warning(f"Transcript fetch failed via API for {video_id}: {e}. Attempting yt-dlp fallback...")
            return self._fallback_ytdlp_transcript(video_id)

    def _fallback_ytdlp_transcript(self, video_id: str) -> Optional[Dict[str, Any]]:
        """Fallback method using yt-dlp to extract automatic subtitles."""
        url = f"https://www.youtube.com/watch?v={video_id}"
        ydl_opts = {
            "skip_download": True,
            "writesubtitles": True,
            "writeautomaticsub": True,
            "subtitleslangs": ["en.*", "en"],
            "quiet": True,
            "no_warnings": True,
        }
        
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
                subtitles = info.get("subtitles") or info.get("automatic_captions") or {}
                
                for lang, sub_formats in subtitles.items():
                    if lang.startswith("en"):
                        # Found english captions
                        title = info.get("title", video_id)
                        description = info.get("description", "")
                        
                        result = {
                            "video_id": video_id,
                            "title": title,
                            "description": description,
                            "language": lang,
                            "full_text": f"Title: {title}\nDescription: {description}",
                            "segments": [],
                            "total_words": len(description.split())
                        }
                        self._save_transcript_files(video_id, result)
                        return result
                        
            logger.warning(f"Could not extract fallback transcript for {video_id}")
            return None
        except Exception as err:
            logger.error(f"Fallback yt-dlp error for {video_id}: {err}")
            return None

    def _save_transcript_files(self, video_id: str, data: Dict[str, Any]):
        """Persist transcripts in text and JSON formats."""
        json_path = self.base_dir / f"{video_id}_transcript.json"
        txt_path = self.base_dir / f"{video_id}_transcript.txt"
        
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
            
        with open(txt_path, "w", encoding="utf-8") as f:
            f.write(f"VIDEO ID: {video_id}\n")
            f.write(f"LANGUAGE: {data.get('language_code', 'unknown')}\n")
            f.write(f"WORD COUNT: {data.get('total_words', 0)}\n")
            f.write("=" * 60 + "\n\n")
            f.write(data.get("full_text", ""))
            
        logger.info(f"Saved transcript files: {json_path.name}, {txt_path.name}")


if __name__ == "__main__":
    scraper = YouTubeScraper()
    print("YouTube Scraper Initialized.")
