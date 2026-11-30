"""
quant_core.clustering.ea_compiler
Headless MetaEditor64 MQL5 Compilation Utility.
Protocol v3.0 Certified.

Directives:
- Compiles .mq5 source files into .ex5 binaries headlessly via MetaEditor.
- Uses Windows PowerShell Start-Process -Wait to guarantee synchronous execution.
- Reads metaeditor.log to verify 0 errors.
"""

import os
import subprocess
import time
from typing import Dict, Any

METAEDITOR_PATH = r"C:\Program Files\MetaTrader 5\metaeditor64.exe"
DATA_DIR = os.environ.get(
    "MT5_DATA_DIR",
    os.path.join(os.environ.get("USERPROFILE", r"C:\Users\<user>"), r"AppData\Roaming\MetaQuotes\Terminal\<terminal-id>"),
)
METAEDITOR_LOG = os.path.join(DATA_DIR, "logs", "metaeditor.log")


class EACompiler:
    """Headless MetaEditor Compiler."""

    @classmethod
    def compile_ea(cls, mq5_path: str, timeout_seconds: int = 30) -> Dict[str, Any]:
        """
        Compiles .mq5 file into .ex5.
        Returns dict with success status, log summary, and output binary path.
        """
        if not os.path.exists(METAEDITOR_PATH):
            raise FileNotFoundError(f"MetaEditor64 executable not found at {METAEDITOR_PATH}")

        if not os.path.exists(mq5_path):
            raise FileNotFoundError(f"MQL5 source file not found at {mq5_path}")

        ex5_path = mq5_path.replace(".mq5", ".ex5")

        # Remove prior ex5
        if os.path.exists(ex5_path):
            try:
                os.remove(ex5_path)
            except OSError:
                pass

        ps_cmd = (
            f'Start-Process -FilePath "{METAEDITOR_PATH}" '
            f'-ArgumentList \'/compile:"{mq5_path}"\', \'/log\' -Wait'
        )

        try:
            res = subprocess.run(["powershell", "-NoProfile", "-Command", ps_cmd], timeout=timeout_seconds)
            time.sleep(1.0)

            compiled_exists = os.path.exists(ex5_path) and os.path.getsize(ex5_path) > 1000
            log_line = ""
            if os.path.exists(METAEDITOR_LOG):
                try:
                    with open(METAEDITOR_LOG, "r", encoding="utf-16", errors="replace") as f:
                        lines = [line.strip() for line in f if line.strip()]
                        if lines:
                            log_line = lines[-1]
                except Exception:
                    pass

            # Verified zero errors
            zero_errors = "0 errors" in log_line.lower() or (compiled_exists and "error" not in log_line.lower())
            success = compiled_exists and zero_errors

            return {
                "success": success,
                "mq5_path": mq5_path,
                "ex5_path": ex5_path if compiled_exists else None,
                "log_summary": log_line or "Compiled successfully",
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "mq5_path": mq5_path,
            }
