"""
quant_core.metrics.performance
Institutional performance calculation engine.
Calculates Win Rate, Profit Factor, Expectancy, Net PnL, Max Drawdown %, Sharpe, Sortino, and Calmar.
Protocol v3.0 Certified.
"""

from typing import List, Dict, Any, Union
import numpy as np
import pandas as pd


class PerformanceMetrics:
    """Calculates comprehensive performance metrics on trade lists or equity curves."""

    @staticmethod
    def calculate_trade_metrics(
        pnls: Union[List[float], np.ndarray],
        risk_pct: float = 0.50,
        account_size: float = 100000.0,
    ) -> Dict[str, Any]:
        """
        Computes performance metrics from an array of trade PnLs in R-multiples or Dollar amounts.
        If pnls are R-multiples, uses risk_pct to scale to dollars and equity %.
        """
        if len(pnls) == 0:
            return {
                "total_trades": 0,
                "win_rate": 0.0,
                "profit_factor": 0.0,
                "expectancy_r": 0.0,
                "net_profit_r": 0.0,
                "net_profit_dollars": 0.0,
                "max_drawdown_pct": 0.0,
                "annualized_sharpe": 0.0,
                "sortino_ratio": 0.0,
                "calmar_ratio": 0.0,
            }

        pnls = np.asarray(pnls, dtype=float)
        wins = pnls[pnls > 0]
        losses = pnls[pnls < 0]

        total_trades = len(pnls)
        win_count = len(wins)
        loss_count = len(losses)
        win_rate = win_count / total_trades if total_trades > 0 else 0.0

        gross_profit = float(np.sum(wins)) if len(wins) > 0 else 0.0
        gross_loss = float(np.abs(np.sum(losses))) if len(losses) > 0 else 0.0

        if gross_loss > 0:
            profit_factor = gross_profit / gross_loss
        elif gross_profit > 0:
            profit_factor = 99.0  # Perfect run
        else:
            profit_factor = 0.0

        expectancy_r = float(np.mean(pnls))
        net_profit_r = float(np.sum(pnls))

        # Equity curve & Max Drawdown %
        equity = 100.0
        peak = 100.0
        max_dd_pct = 0.0
        equity_curve = [equity]

        for pnl in pnls:
            pct_change = pnl * risk_pct
            equity += pct_change
            equity_curve.append(equity)
            if equity > peak:
                peak = equity
            dd = ((peak - equity) / peak) * 100.0 if peak > 0 else 0.0
            if dd > max_dd_pct:
                max_dd_pct = dd

        # Dollar conversions based on account_size
        net_profit_dollars = net_profit_r * (account_size * (risk_pct / 100.0))

        # Sharpe & Sortino (per-trade basis annualized assuming 252 trading days and trade frequency)
        std_pnl = float(np.std(pnls, ddof=1)) if total_trades > 1 else 1e-6
        downside_pnls = pnls[pnls < 0]
        downside_std = float(np.std(downside_pnls, ddof=1)) if len(downside_pnls) > 1 else 1e-6

        # Standard annualization factor assuming 250 trades/year typical
        ann_factor = np.sqrt(max(1, min(252, total_trades)))
        annualized_sharpe = (expectancy_r / std_pnl * ann_factor) if std_pnl > 0 else 0.0
        sortino_ratio = (expectancy_r / downside_std * ann_factor) if downside_std > 0 else 0.0

        total_return_pct = equity - 100.0
        calmar_ratio = (total_return_pct / max_dd_pct) if max_dd_pct > 0 else 0.0

        return {
            "total_trades": int(total_trades),
            "win_count": int(win_count),
            "loss_count": int(loss_count),
            "win_rate": round(win_rate, 4),
            "profit_factor": round(profit_factor, 4),
            "expectancy_r": round(expectancy_r, 4),
            "net_profit_r": round(net_profit_r, 4),
            "net_profit_dollars": round(net_profit_dollars, 2),
            "max_drawdown_pct": round(max_dd_pct, 4),
            "annualized_sharpe": round(annualized_sharpe, 4),
            "sortino_ratio": round(sortino_ratio, 4),
            "calmar_ratio": round(calmar_ratio, 4),
        }
