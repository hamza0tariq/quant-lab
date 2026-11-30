"""
quant_core.parity.config_generator
Headless MT5 Configuration & Parameter Set Generator.
Protocol v3.0 Certified.

Directives:
- Generates headless tester.ini configuration files for terminal64.exe execution.
- Generates parameter .set files matching MQL5 input variables.
- Model=4 enforces 100% Real Broker Ticks.
"""

import os
from typing import Dict, Any

USER_HOME = os.environ.get("USERPROFILE", r"C:\Users\<user>")
DEFAULT_CONFIG_DIR = os.path.join(USER_HOME, r"Desktop\Quant Lab\data\mt5_configs")
DEFAULT_REPORTS_DIR = os.path.join(USER_HOME, r"Desktop\Quant Lab\reports\mt5")


class MT5ConfigGenerator:
    """Generates tester.ini and .set files for headless MT5 execution."""

    @staticmethod
    def generate_tester_ini(
        ea_relative_path: str,
        symbol: str,
        timeframe: str,
        from_date: str = "2022.01.01",
        to_date: str = "2025.12.31",
        deposit: int = 100000,
        currency: str = "USD",
        leverage: int = 100,
        model: int = 1,  # 1 = 1-minute OHLC ticks
        output_ini_path: str = None,
        report_name: str = None,
    ) -> str:
        os.makedirs(DEFAULT_CONFIG_DIR, exist_ok=True)
        os.makedirs(DEFAULT_REPORTS_DIR, exist_ok=True)

        if report_name is None:
            clean_name = os.path.splitext(os.path.basename(ea_relative_path))[0]
            report_name = f"{clean_name}_{symbol}_{timeframe}_report.htm"

        report_full_path = os.path.join(DEFAULT_REPORTS_DIR, report_name)

        if output_ini_path is None:
            clean_name = os.path.splitext(os.path.basename(ea_relative_path))[0]
            output_ini_path = os.path.join(DEFAULT_CONFIG_DIR, f"{clean_name}_{symbol}_{timeframe}.ini")

        ini_content = f"""; Auto-Generated Headless MT5 Configuration
[Tester]
Expert={ea_relative_path}
Symbol={symbol}
Period={timeframe}
Deposit={deposit}
Currency={currency}
Leverage={leverage}
Model={model}
ExecutionMode=0 ; Execution mode
Optimization=0
FromDate={from_date}
ToDate={to_date}
ForwardMode=0
Report={report_full_path}
ReplaceReport=1
ShutdownTerminal=1
Visual=0
"""
        with open(output_ini_path, "w", encoding="utf-8") as f:
            f.write(ini_content)

        return output_ini_path

    @staticmethod
    def generate_set_file(params: Dict[str, Any], output_set_path: str) -> str:
        """Writes dictionary of input parameters to an MT5 .set file."""
        os.makedirs(os.path.dirname(output_set_path), exist_ok=True)
        lines = ["; Auto-Generated MT5 Parameter Set"]
        for k, v in params.items():
            lines.append(f"{k}={v}")
        with open(output_set_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        return output_set_path
