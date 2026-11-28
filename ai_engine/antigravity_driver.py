"""
ai_engine.antigravity_driver
Subprocess driver for Antigravity CLI / Secondary AI Fallback.
Provides identical extraction interface as Gemini CLI to ensure seamless failover.
"""

import json
import logging
import re
from typing import Optional, Dict, Any
from common.watchdog import run_guarded_subprocess
from common.schemas import StrategyDescriptor
from .gemini_cli_driver import EXTRACTION_SYSTEM_PROMPT

logger = logging.getLogger("AntigravityDriver")


class AntigravityDriver:
    def __init__(self, cli_path: str = "agy", timeout: int = 90):
        self.cli_path = cli_path
        self.timeout = timeout

    def extract_strategy(self, text: str, context: Optional[str] = None) -> Dict[str, Any]:
        """
        Calls Antigravity CLI as fallback engine.
        """
        full_prompt = f"{EXTRACTION_SYSTEM_PROMPT}\n\nCONTEXT / SOURCE: {context or 'Autonomous Intake'}\n\nRAW INPUT TEXT:\n{text[:12000]}"
        cmd = [self.cli_path, "run", full_prompt]
        res = run_guarded_subprocess(cmd, timeout_seconds=self.timeout, task_name="AntigravityCLI")

        if res["timed_out"]:
            return {"success": False, "descriptor": None, "raw_response": "", "error": "Execution timed out", "rate_limited": False}

        if not res["success"]:
            stderr = res["stderr"].lower()
            is_429 = "429" in stderr or "quota" in stderr or "rate limit" in stderr
            return {"success": False, "descriptor": None, "raw_response": res["stdout"], "error": res["stderr"], "rate_limited": is_429}

        stdout = res["stdout"].strip()
        json_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", stdout, re.DOTALL)
        raw_json = json_match.group(1) if json_match else stdout

        try:
            parsed = json.loads(raw_json)
            descriptor = StrategyDescriptor(**parsed)
            return {"success": True, "descriptor": descriptor.model_dump(), "raw_response": stdout, "error": None, "rate_limited": False}
        except Exception as e:
            logger.error(f"Failed to parse or validate JSON from Antigravity CLI: {e}")
            return {"success": False, "descriptor": None, "raw_response": stdout, "error": f"JSON parse error: {e}", "rate_limited": False}
