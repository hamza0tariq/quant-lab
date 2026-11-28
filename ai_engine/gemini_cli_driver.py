"""
ai_engine.gemini_cli_driver
Subprocess driver for Google Gemini CLI (authenticated via Google AI Pro).
Enforces Protocol v4.0 SSS Law (<= 3 rules) and outputs StrategyDescriptor JSON.
"""

import json
import logging
import re
from typing import Optional, Dict, Any
from pathlib import Path
from common.watchdog import run_guarded_subprocess
from common.schemas import StrategyDescriptor

logger = logging.getLogger("GeminiDriver")

PROMPT_FILE = Path(__file__).parent.parent / "config" / "prompts" / "strategy_extraction_prompt.md"
if PROMPT_FILE.exists():
    with open(PROMPT_FILE, "r", encoding="utf-8") as f:
        EXTRACTION_SYSTEM_PROMPT = f.read()
else:
    EXTRACTION_SYSTEM_PROMPT = """You are the Lead Quantitative Architect governed strictly by Protocol v5.0."""


class GeminiCLIDriver:
    def __init__(self, cli_path: str = "gemini", model_name: str = "gemini-2.5-flash", timeout: int = 90):
        self.cli_path = cli_path
        self.model_name = model_name
        self.timeout = timeout

    def extract_strategy(self, text: str, context: Optional[str] = None) -> Dict[str, Any]:
        """
        Calls Gemini CLI to extract a Protocol v4.0 Strategy Descriptor.
        Returns:
            {"success": bool, "descriptor": Optional[Dict], "raw_response": str, "error": Optional[str], "rate_limited": bool}
        """
        full_prompt = f"{EXTRACTION_SYSTEM_PROMPT}\n\nCONTEXT / SOURCE: {context or 'Autonomous Intake'}\n\nRAW INPUT TEXT:\n{text[:12000]}"
        
        cmd = [self.cli_path, "-m", self.model_name, full_prompt]
        res = run_guarded_subprocess(cmd, timeout_seconds=self.timeout, task_name="GeminiCLI")

        if res["timed_out"]:
            return {"success": False, "descriptor": None, "raw_response": "", "error": "Execution timed out", "rate_limited": False}

        if not res["success"]:
            stderr = res["stderr"].lower()
            is_429 = "429" in stderr or "quota" in stderr or "rate limit" in stderr or "exhausted" in stderr
            return {"success": False, "descriptor": None, "raw_response": res["stdout"], "error": res["stderr"], "rate_limited": is_429}

        # Parse JSON from stdout
        stdout = res["stdout"].strip()
        json_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", stdout, re.DOTALL)
        raw_json = json_match.group(1) if json_match else stdout

        try:
            parsed = json.loads(raw_json)
            # Validate via Pydantic
            descriptor = StrategyDescriptor(**parsed)
            return {"success": True, "descriptor": descriptor.model_dump(), "raw_response": stdout, "error": None, "rate_limited": False}
        except Exception as e:
            logger.error(f"Failed to parse or validate JSON from Gemini CLI: {e}")
            return {"success": False, "descriptor": None, "raw_response": stdout, "error": f"JSON parse error: {e}", "rate_limited": False}
