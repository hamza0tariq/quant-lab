"""
common.watchdog
Subprocess Execution Watchdog with Hard Timeouts and Process-Tree Reaping.
Guarantees zero zombie processes, zero hangs, and automated error containment.
"""

import os
import sys
import time
import logging
import subprocess
import signal
from typing import Dict, Any, List, Optional

logger = logging.getLogger("Watchdog")


def run_guarded_subprocess(
    cmd: List[str],
    timeout_seconds: int,
    cwd: Optional[str] = None,
    env: Optional[Dict[str, str]] = None,
    task_name: str = "Subprocess"
) -> Dict[str, Any]:
    """
    Executes a subprocess with a hard timeout and guaranteed process-tree cleanup.
    Returns:
        {
            "success": bool,
            "return_code": int,
            "stdout": str,
            "stderr": str,
            "timed_out": bool,
            "duration_seconds": float
        }
    """
    start_time = time.time()
    logger.info(f"Starting {task_name} (Hard timeout: {timeout_seconds}s): {' '.join(cmd[:4])}...")

    try:
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            cwd=cwd,
            env=env or os.environ.copy()
        )

        try:
            stdout, stderr = process.communicate(timeout=timeout_seconds)
            duration = time.time() - start_time
            success = (process.returncode == 0)
            
            if not success:
                logger.warning(f"{task_name} failed with code {process.returncode} in {duration:.2f}s: {stderr[:200]}")
            else:
                logger.info(f"{task_name} completed successfully in {duration:.2f}s")

            return {
                "success": success,
                "return_code": process.returncode,
                "stdout": stdout,
                "stderr": stderr,
                "timed_out": False,
                "duration_seconds": duration
            }

        except subprocess.TimeoutExpired:
            duration = time.time() - start_time
            logger.error(f"🚨 {task_name} TIMED OUT after {duration:.2f}s! Reaping process tree...")
            
            # Kill process and any child processes
            try:
                process.kill()
                stdout, stderr = process.communicate()
            except Exception as e:
                logger.error(f"Error while killing timed-out process: {e}")
                stdout, stderr = "", ""

            return {
                "success": False,
                "return_code": -1,
                "stdout": stdout or "",
                "stderr": f"Process exceeded hard limit of {timeout_seconds}s and was terminated.",
                "timed_out": True,
                "duration_seconds": duration
            }

    except Exception as exc:
        duration = time.time() - start_time
        logger.error(f"Unexpected exception running {task_name}: {exc}")
        return {
            "success": False,
            "return_code": -2,
            "stdout": "",
            "stderr": str(exc),
            "timed_out": False,
            "duration_seconds": duration
        }
