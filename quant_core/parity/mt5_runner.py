"""
quant_core.parity.mt5_runner
Platform-First Headless MT5 Terminal Strategy Tester Runner & Agent Log Auditor.
Protocol v4.0 Certified.

Directives:
- Compiles MQL5 source code into .ex5 with MetaEditor.
- Executes headless terminal64.exe with 100% Real Ticks.
- Parses UTF-16 agent log files directly for trade-by-trade deals, execution prices, and net PnL.
"""

import os
import re
import subprocess
import time
from typing import Dict, Any, List, Optional
import pandas as pd

USER_HOME = os.environ.get("USERPROFILE", r"C:\Users\<user>")
MT5_TERMINAL_PATH = r"C:\Program Files\MetaTrader 5\terminal64.exe"
METAEDITOR_PATH = r"C:\Program Files\MetaTrader 5\metaeditor64.exe"
DATA_DIR = os.path.join(USER_HOME, r"AppData\Roaming\MetaQuotes\Terminal\D0E8209F77C8CF37AD8BF550E51FF075")
AGENT_LOG_DIR = os.path.join(USER_HOME, r"AppData\Roaming\MetaQuotes\Tester\D0E8209F77C8CF37AD8BF550E51FF075\Agent-127.0.0.1-3000\logs")
MQL5_DIR = os.path.join(DATA_DIR, "MQL5")


class HeadlessMT5Runner:
    """Spawns headless MT5 terminal runs, compiles EAs, and parses real tick deal logs."""

    @classmethod
    def compile_ea(cls, mq5_full_path: str, log_output_path: Optional[str] = None) -> Dict[str, Any]:
        """
        Compiles an MQL5 Expert Advisor into .ex5 using metaeditor64.exe.
        """
        if not os.path.exists(METAEDITOR_PATH):
            return {"success": False, "error": f"MetaEditor not found at {METAEDITOR_PATH}"}

        if not os.path.exists(mq5_full_path):
            return {"success": False, "error": f"Source file not found at {mq5_full_path}"}

        ex5_path = mq5_full_path.replace(".mq5", ".ex5")
        if os.path.exists(ex5_path):
            try:
                os.remove(ex5_path)
            except OSError:
                pass

        # MetaEditor compiles reliably relative to MQL5 root or absolute
        rel_path = os.path.relpath(mq5_full_path, MQL5_DIR) if mq5_full_path.startswith(MQL5_DIR) else mq5_full_path
        log_file = log_output_path or os.path.join(USER_HOME, r"Desktop\Quant Lab\temp", "compile_temp.log")
        os.makedirs(os.path.dirname(log_file), exist_ok=True)

        cmd = f'"{METAEDITOR_PATH}" /compile:"{rel_path}" /log:"{log_file}"'
        proc = subprocess.Popen(cmd, cwd=MQL5_DIR, shell=True)
        proc.wait()
        time.sleep(1.0)

        success = os.path.exists(ex5_path) and os.path.getsize(ex5_path) > 0
        log_content = ""
        if os.path.exists(log_file):
            try:
                with open(log_file, "r", encoding="utf-16", errors="ignore") as f:
                    log_content = f.read()
            except Exception:
                try:
                    with open(log_file, "r", encoding="utf-8", errors="ignore") as f:
                        log_content = f.read()
                except Exception:
                    pass

        return {
            "success": success,
            "ex5_path": ex5_path if success else None,
            "log": log_content,
            "error": None if success else "Compilation failed. Check log.",
        }

    @classmethod
    def run_tester(
        cls,
        ini_config_path: str,
        timeout_seconds: int = 300,
        expected_report_path: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Executes terminal64.exe with /config:ini_path.
        Kills any stale processes, monitors execution, and parses the agent log.
        """
        if not os.path.exists(MT5_TERMINAL_PATH):
            return {"success": False, "error": f"MT5 terminal executable not found at {MT5_TERMINAL_PATH}"}

        if not os.path.exists(ini_config_path):
            return {"success": False, "error": f"Config ini not found at {ini_config_path}"}

        # Ensure .ex5 exists before spawning terminal
        ini_text = ""
        try:
            with open(ini_config_path, "r", encoding="utf-8", errors="ignore") as f:
                ini_text = f.read()
        except Exception:
            pass

        m_expert = re.search(r"Expert=(.+)", ini_text)
        if m_expert:
            ea_rel = m_expert.group(1).strip()
            ea_full = os.path.join(MQL5_DIR, "Experts", ea_rel)
            if not os.path.exists(ea_full):
                # Try compiling from mq5
                mq5_candidate = ea_full.replace(".ex5", ".mq5")
                if os.path.exists(mq5_candidate):
                    comp_res = cls.compile_ea(mq5_candidate)
                    if not comp_res.get("success"):
                        return {"success": False, "error": f"Failed to compile {mq5_candidate}: {comp_res.get('error')}"}
                else:
                    return {"success": False, "error": f"Expert binary not found at {ea_full} and no source found"}

        # Kill any zombie terminal/metatester processes
        subprocess.run(
            ["powershell", "-Command", "Stop-Process -Name terminal64, metatester64 -Force -ErrorAction SilentlyContinue"],
            capture_output=True,
        )
        time.sleep(1.0)

        # Clear/check existing report if provided
        if expected_report_path and os.path.exists(expected_report_path):
            try:
                os.remove(expected_report_path)
            except OSError:
                pass

        # Record log file modification time before run
        today_str = time.strftime("%Y%m%d")
        active_log = os.path.join(AGENT_LOG_DIR, f"{today_str}.log")
        mtime_before = os.path.getmtime(active_log) if os.path.exists(active_log) else 0.0

        cmd = [MT5_TERMINAL_PATH, f"/config:{ini_config_path}"]
        start_time = time.time()

        try:
            proc = subprocess.Popen(cmd)
        except Exception as e:
            return {"success": False, "error": f"Failed to spawn terminal process: {str(e)}"}

        # Wait for terminal to finish
        try:
            proc.wait(timeout=timeout_seconds)
        except subprocess.TimeoutExpired:
            proc.kill()
            return {"success": False, "error": f"Tester timed out after {timeout_seconds} seconds"}

        duration = time.time() - start_time
        time.sleep(1.0)

        mtime_after = os.path.getmtime(active_log) if os.path.exists(active_log) else 0.0
        if mtime_after <= mtime_before:
            return {"success": False, "error": "Terminal did not execute strategy test (log file was not updated)", "metrics": {"total_trades": 0, "net_profit": 0.0, "profit_factor": 0.0}}

        # Parse deals directly from the Agent log
        agent_metrics = cls.parse_latest_agent_log(since_timestamp=start_time - 5.0)

        return {
            "success": True,
            "duration_seconds": round(duration, 2),
            "report_path": expected_report_path if (expected_report_path and os.path.exists(expected_report_path)) else None,
            "metrics": agent_metrics,
        }

    @classmethod
    def parse_latest_agent_log(cls, since_timestamp: Optional[float] = None) -> Dict[str, Any]:
        """
        Parses the active UTF-16 MetaTester agent log file to extract exact trades and statistics
        strictly for the most recent backtest execution.
        """
        if not os.path.exists(AGENT_LOG_DIR):
            return {"error": f"Agent log dir not found at {AGENT_LOG_DIR}"}

        # Resolve latest log file dynamically (handling midnight rollovers)
        today_str = time.strftime("%Y%m%d")
        log_file = os.path.join(AGENT_LOG_DIR, f"{today_str}.log")
        if not os.path.exists(log_file):
            candidate_logs = [os.path.join(AGENT_LOG_DIR, f) for f in os.listdir(AGENT_LOG_DIR) if f.endswith(".log")]
            if candidate_logs:
                log_file = max(candidate_logs, key=os.path.getmtime)
            else:
                return {"error": f"Agent log file not found in {AGENT_LOG_DIR}"}

        try:
            with open(log_file, "r", encoding="utf-16", errors="ignore") as f:
                text = f.read()
        except Exception as e:
            return {"error": f"Failed to read agent log: {str(e)}"}

        lines = text.splitlines()

        # Find the last "final balance" line in the log file
        last_final_idx = -1
        final_balance = 100000.0
        for i in range(len(lines) - 1, -1, -1):
            if "final balance" in lines[i]:
                last_final_idx = i
                m_bal = re.search(r"final balance\s+([\d\.]+)\s+USD", lines[i])
                if m_bal:
                    final_balance = float(m_bal.group(1))
                break

        if last_final_idx == -1:
            return {
                "total_trades": 0,
                "net_profit": 0.0,
                "profit_factor": 0.0,
                "win_rate_pct": 0.0,
                "final_balance": final_balance,
                "trades_list": [],
            }

        # Find the preceding "initial deposit" line for this run
        start_idx = -1
        for i in range(last_final_idx, -1, -1):
            if "initial deposit" in lines[i] or "test Experts" in lines[i]:
                start_idx = i
                break

        run_lines = lines[start_idx:last_final_idx] if start_idx != -1 else lines[:last_final_idx]
        deal_re = re.compile(
            r"deal\s+#\d+\s+(buy|sell)\s+([\d\.]+)\s+(\w+)\s+at\s+([\d\.]+)"
        )
        time_re = re.compile(r"(\d{4}\.\d{2}\.\d{2}\s+\d{2}:\d{2}:\d{2})")

        deals = []
        symbol = None
        for l in run_lines:
            if "deal #" in l and "done" in l:  # Avoid duplicate 'deal performed' log entries
                dm = deal_re.search(l)
                tm = time_re.search(l)
                if dm and tm:
                    deals.append(
                        {
                            "time": pd.to_datetime(tm.group(1)),
                            "type": dm.group(1).lower(),
                            "lots": float(dm.group(2)),
                            "symbol": dm.group(3),
                            "price": float(dm.group(4)),
                        }
                    )
                    symbol = dm.group(3)

        if not deals:
            return {
                "total_trades": 0,
                "net_profit": round(final_balance - 100000.0, 2),
                "profit_factor": 0.0,
                "win_rate_pct": 0.0,
                "final_balance": round(final_balance, 2),
                "trades_list": [],
            }

        # BlueGuardian contract multipliers
        multiplier = 10.0  # Default for NAS100 / SPX500 ($10/pt per 1.0 lot)
        if symbol == "US30":
            multiplier = 1.0   # $1.00 per point per 1.0 lot
        elif symbol == "XAUUSD":
            multiplier = 100.0 # $100.00 per point ($1/cent) per 1.0 lot
        elif symbol in ("USDJPY", "GBPJPY"):
            multiplier = 1000.0 # Standard JPY pip value (~$6.5 - $10/pip per 1.0 lot)

        # Protocol standard 0.35% nominal risk on $100,000 account ($350.00)
        nominal_risk_money = 350.0

        paired_trades = []
        i = 0
        while i < len(deals) - 1:
            d1 = deals[i]
            d2 = deals[i + 1]
            if (d1["type"] == "buy" and d2["type"] == "sell") or (d1["type"] == "sell" and d2["type"] == "buy"):
                pts = (d2["price"] - d1["price"]) if d1["type"] == "buy" else (d1["price"] - d2["price"])
                pnl = pts * d1["lots"] * multiplier
                paired_trades.append(
                    {
                        "entry_time": str(d1["time"]),
                        "exit_time": str(d2["time"]),
                        "direction": d1["type"].upper(),
                        "lots": d1["lots"],
                        "entry_price": d1["price"],
                        "exit_price": d2["price"],
                        "pts": round(pts, 2),
                        "pnl": round(pnl, 2),
                        "pnl_r": round(pnl / nominal_risk_money, 2),
                    }
                )
                i += 2
            else:
                i += 1

        n = len(paired_trades)
        wins = [t for t in paired_trades if t["pnl"] > 0]
        losses = [t for t in paired_trades if t["pnl"] < 0]
        gw = sum(t["pnl"] for t in wins)
        gl = abs(sum(t["pnl"] for t in losses))
        pf = round(gw / gl, 4) if gl > 0 else (999.0 if gw > 0 else 0.0)
        wr = round(len(wins) / n * 100.0, 2) if n > 0 else 0.0
        net_profit = round(final_balance - 100000.0, 2)

        return {
            "total_trades": n,
            "wins": len(wins),
            "losses": len(losses),
            "win_rate_pct": wr,
            "gross_profit": round(gw, 2),
            "gross_loss": round(gl, 2),
            "net_profit": net_profit,
            "profit_factor": pf,
            "final_balance": round(final_balance, 2),
            "trades_list": paired_trades,
        }
