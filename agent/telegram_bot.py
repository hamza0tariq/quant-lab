"""
agent.telegram_bot
Ultra-Lightweight, Zero-Dependency Telegram Conversational Bot.
Uses native HTTP long-polling to achieve minimum RAM footprint (< 25 MB).
Handles text ideas, PDF uploads, YouTube links, and dispatches real-time qualification alerts.
Operates 100% independently via CLI or systemd daemon.
"""

import os
import sys
import json
import time
import urllib.request
import urllib.parse
import logging
import argparse
from pathlib import Path
from typing import Dict, Any, List, Optional

LAB_ROOT = Path(__file__).parent.parent
if str(LAB_ROOT) not in sys.path:
    sys.path.insert(0, str(LAB_ROOT))

from agent.agent_core import QuantAgentCore
from intake.intake_coordinator import IntakeCoordinator
from common.queue_manager import QueueManager

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("TelegramBot")


class TelegramBot:
    def __init__(self, config_path: Optional[Path] = None):
        self.config_path = config_path or LAB_ROOT / "config" / "telegram.json"
        self.agent_core = QuantAgentCore()
        self.intake_coord = IntakeCoordinator()
        self.queue_mgr = QueueManager()
        self.token, self.allowed_chat_ids = self._load_config()
        self.base_url = f"https://api.telegram.org/bot{self.token}"
        self.last_update_id = 0

    def _load_config(self):
        if not self.config_path.exists():
            default_config = {
                "bot_token": "YOUR_TELEGRAM_BOT_TOKEN_HERE",
                "allowed_chat_ids": [],
                "poll_interval_seconds": 2
            }
            self.config_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.config_path, "w", encoding="utf-8") as f:
                json.dump(default_config, f, indent=2)
            return default_config["bot_token"], default_config["allowed_chat_ids"]

        with open(self.config_path, "r", encoding="utf-8") as f:
            cfg = json.load(f)
            return cfg.get("bot_token", ""), cfg.get("allowed_chat_ids", [])

    def _make_request(self, endpoint: str, data: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
        """Makes an HTTP request to Telegram Bot API (supports optional proxy)."""
        url = f"{self.base_url}/{endpoint}"
        try:
            # Build opener with proxy if configured in environment or config
            proxy_url = os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY")
            if proxy_url:
                proxy_handler = urllib.request.ProxyHandler({'http': proxy_url, 'https': proxy_url})
                opener = urllib.request.build_opener(proxy_handler)
            else:
                opener = urllib.request.build_opener()

            if data:
                encoded_data = json.dumps(data).encode("utf-8")
                req = urllib.request.Request(url, data=encoded_data, headers={"Content-Type": "application/json"})
            else:
                req = urllib.request.Request(url)

            with opener.open(req, timeout=30) as resp:
                result = json.loads(resp.read().decode("utf-8"))
                return result if result.get("ok") else None
        except Exception as e:
            logger.debug(f"Telegram API request failed ({endpoint}): {e}")
            return None

    def send_message(self, chat_id: int, text: str, parse_mode: str = "Markdown") -> bool:
        """Sends a text message to a specific Telegram chat."""
        payload = {"chat_id": chat_id, "text": text, "parse_mode": parse_mode}
        res = self._make_request("sendMessage", payload)
        return bool(res)

    def broadcast_notification(self, title: str, text: str):
        """Sends a priority alert to all authorized chats."""
        full_msg = f"*{title}*\n\n{text}"
        for cid in self.allowed_chat_ids:
            self.send_message(cid, full_msg)

    def download_file(self, file_id: str, dest_path: Path) -> bool:
        """Downloads a file attachment (such as a PDF) from Telegram."""
        res = self._make_request("getFile", {"file_id": file_id})
        if not res or not res.get("result", {}).get("file_path"):
            return False

        file_path_tg = res["result"]["file_path"]
        download_url = f"https://api.telegram.org/file/bot{self.token}/{file_path_tg}"
        try:
            urllib.request.urlretrieve(download_url, str(dest_path))
            return True
        except Exception as e:
            logger.error(f"Failed to download Telegram file: {e}")
            return False

    def poll_updates(self):
        """Fetches and processes new Telegram updates."""
        if not self.token or self.token == "YOUR_TELEGRAM_BOT_TOKEN_HERE":
            logger.warning("Telegram Bot Token is not configured in config/telegram.json! Bot idling...")
            time.sleep(10)
            return

        payload = {"offset": self.last_update_id + 1, "timeout": 15}
        res = self._make_request("getUpdates", payload)
        if not res or not res.get("result"):
            return

        for update in res["result"]:
            self.last_update_id = update["update_id"]
            message = update.get("message")
            if not message:
                continue

            chat_id = message.get("chat", {}).get("id")
            from_user = message.get("from", {}).get("first_name", "Researcher")

            # Check if document was uploaded (e.g. PDF research paper)
            if "document" in message:
                doc = message["document"]
                file_name = doc.get("file_name", "unknown.pdf")
                if file_name.lower().endswith(".pdf"):
                    self.send_message(chat_id, f"📥 Receiving research PDF: `{file_name}`...")
                    temp_dir = LAB_ROOT / "temp"
                    temp_dir.mkdir(parents=True, exist_ok=True)
                    local_pdf = temp_dir / file_name
                    if self.download_file(doc["file_id"], local_pdf):
                        ingest_res = self.intake_coord.ingest_pdf(str(local_pdf))
                        if ingest_res["success"]:
                            self.send_message(
                                chat_id,
                                f"✅ **PDF Successfully Ingested!**\n"
                                f"• ID: `{ingest_res['item_id']}`\n"
                                f"• Queued for AI strategy extraction & baseline testing."
                            )
                        else:
                            self.send_message(chat_id, f"⚠️ PDF processing failed: {ingest_res.get('error')}")
                    else:
                        self.send_message(chat_id, "⚠️ Failed to download PDF from Telegram servers.")
                continue

            # Text message
            text = message.get("text", "")
            if not text:
                continue

            logger.info(f"Received Telegram message from {from_user} ({chat_id}): {text[:50]}...")
            reply = self.agent_core.handle_user_message(text, user_name=from_user)
            self.send_message(chat_id, reply)

    def dispatch_pending_notifications(self):
        """Checks 'notifications' queue and sends outgoing alerts."""
        item = self.queue_mgr.dequeue("notifications")
        if item:
            payload = item.get("payload", {})
            title = payload.get("title", "Quant Lab Notification")
            msg = payload.get("message_text", "")
            self.broadcast_notification(title, msg)
            self.queue_mgr.mark_completed("notifications", item["item_id"])

    def start_polling(self):
        """Continuous execution loop."""
        logger.info("Telegram Bot loop started. Listening for updates...")
        while True:
            try:
                self.poll_updates()
                self.dispatch_pending_notifications()
                time.sleep(1)
            except KeyboardInterrupt:
                logger.info("Telegram Bot stopped by user.")
                break
            except Exception as e:
                logger.error(f"Unhandled error in Telegram Bot loop: {e}")
                time.sleep(5)


def main():
    parser = argparse.ArgumentParser(description="Quant Lab Telegram Bot")
    parser.add_argument("--test-msg", help="Send a test message to authorized chats")
    args = parser.parse_args()

    bot = TelegramBot()

    if args.test_msg:
        print(f"Broadcasting test message: {args.test_msg}")
        bot.broadcast_notification("TEST MESSAGE", args.test_msg)
        return

    bot.start_polling()


if __name__ == "__main__":
    main()
