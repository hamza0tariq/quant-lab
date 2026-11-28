"""
quant_core.metrics.performance
Institutional performance calculation engine.
Calculates Win Rate, Profit Factor, Expectancy, Net PnL, Max Drawdown %,
Sharpe, Sortino, and Calmar.

Annualisation (F-14, audit Q10.1): Sharpe/Sortino are annualised by
sqrt(trades per year) — derived from trade timestamps when supplied, or an
explicit trades_per_year argument. They are NEVER annualised by
sqrt(total trades in sample) (that made Sharpe grow with sample length and
IS/OOS Sharpes incomparable). When neither timestamps nor trades_per_year
are available, the per-trade Sharpe is reported and annualized_sharpe falls
back to the per-trade value with annualization_basis labelled accordingly —
no frequency is invented.

Sortino uses downside deviation vs MAR=0 over ALL trades:
sqrt(mean(min(0, r)^2)), not the std of losing trades only.
Calmar = annualised return % / max drawdown % (annualised by sample years
when known, else by trades/trades_per_year, else labelled unannualised).
"""

from typing import Any, Dict, List, Optional, Sequence, Union

import numpy as np
import pandas as pd


class PerformanceMetrics:
    """Calculates comprehensive performance metrics on trade lists."""

    @staticmethod
    def _sample_years_and_tpy(
        n_trades: int,
        timestamps: Optional[Sequence[Any]],
        trades_per_year: Optional[float],
        sample_years: Optional[float],
    ) -> tuple[Optional[float], Optional[float], str]:
        if timestamps is not None and len(timestamps) >= 2:
            ts = pd.to_datetime(pd.Series(list(timestamps)))
            span_days = (ts.max() - ts.min()).total_seconds() / 86400.0
            years = max(span_days / 365.25, 1.0 / 365.25)
            return years, n_trades / years, "timestamps"
        if sample_years is not None and sample_years > 0:
            return float(sample_years), n_trades / float(sample_years), "sample_years"
        if trades_per_year is not None and trades_per_year > 0:
            return n_trades / float(trades_per_year), float(trades_per_year), "trades_per_year"
        return None, None, "per_trade_no_frequency"

    @staticmethod
    def calculate_trade_metrics(
        pnls: Union[List[float], np.ndarray],
        risk_pct: float = 0.50,
        account_size: float = 100000.0,
        timestamps: Optional[Sequence[Any]] = None,
        trades_per_year: Optional[float] = None,
        sample_years: Optional[float] = None,
    ) -> Dict[str, Any]:
        """
        Computes performance metrics from trade PnLs in R-multiples.
        timestamps: optional per-trade timestamps (entry or exit) used only
        to derive trades/year and sample years for annualisation.
        """
        empty = {
            "total_trades": 0,
            "win_rate": 0.0,
            "profit_factor": 0.0,
            "expectancy_r": 0.0,
            "net_profit_r": 0.0,
            "net_profit_dollars": 0.0,
            "max_drawdown_pct": 0.0,
            "annualized_sharpe": 0.0,
            "sharpe_per_trade": 0.0,
            "sortino_ratio": 0.0,
            "calmar_ratio": 0.0,
            "trades_per_year": None,
            "sample_years": None,
            "annualization_basis": "per_trade_no_frequency",
        }
        if pnls is None or len(pnls) == 0:
            return empty

        pnls = np.asarray(pnls, dtype=float)
        wins = pnls[pnls > 0]
        losses = pnls[pnls < 0]

        total_trades = len(pnls)
        win_count = len(wins)
        loss_count = len(losses)
        win_rate = win_count / total_trades if total_trades > 0 else 0.0

        gross_profit = float(np.sum(wins)) if len(wins) > 0 else 0.0
        gross_loss = float(np.abs(np.sum(losses))) if len(losses) > 0 else 0.0

        pf_capped = False
        if gross_loss > 0:
            profit_factor = gross_profit / gross_loss
        elif gross_profit > 0:
            # No losing trades: PF is unbounded. Report the legacy 99.0
            # sentinel ONLY with an explicit capped flag so no consumer
            # mistakes it for a measured ratio.
            profit_factor = 99.0
            pf_capped = True
        else:
            profit_factor = 0.0

        expectancy_r = float(np.mean(pnls))
        net_profit_r = float(np.sum(pnls))

        # Equity curve & Max Drawdown %
        equity = 100.0
        peak = 100.0
        max_dd_pct = 0.0
        for pnl in pnls:
            equity += pnl * risk_pct
            if equity > peak:
                peak = equity
            dd = ((peak - equity) / peak) * 100.0 if peak > 0 else 0.0
            if dd > max_dd_pct:
                max_dd_pct = dd

        net_profit_dollars = net_profit_r * (account_size * (risk_pct / 100.0))

        years, tpy, basis = PerformanceMetrics._sample_years_and_tpy(
            total_trades, timestamps, trades_per_year, sample_years
        )

        std_pnl = float(np.std(pnls, ddof=1)) if total_trades > 1 else 0.0
        sharpe_per_trade = (expectancy_r / std_pnl) if std_pnl > 0 else 0.0

        # Downside deviation vs MAR = 0 over ALL trades (not losses-only std)
        downside_dev = float(np.sqrt(np.mean(np.minimum(pnls, 0.0) ** 2))) if total_trades > 0 else 0.0
        sortino_per_trade = (expectancy_r / downside_dev) if downside_dev > 0 else 0.0

        if tpy is not None and tpy > 0:
            ann_factor = float(np.sqrt(tpy))
            annualized_sharpe = sharpe_per_trade * ann_factor
            sortino_ratio = sortino_per_trade * ann_factor
        else:
            annualized_sharpe = sharpe_per_trade
            sortino_ratio = sortino_per_trade

        total_return_pct = equity - 100.0
        if years is not None and years > 0:
            annualized_return_pct = total_return_pct / years
        else:
            annualized_return_pct = total_return_pct
        calmar_ratio = (annualized_return_pct / max_dd_pct) if max_dd_pct > 0 else 0.0

        return {
            "total_trades": int(total_trades),
            "win_count": int(win_count),
            "loss_count": int(loss_count),
            "win_rate": round(win_rate, 4),
            "profit_factor": round(float(profit_factor), 4),
            "profit_factor_capped": pf_capped,
            "expectancy_r": round(expectancy_r, 4),
            "net_profit_r": round(net_profit_r, 4),
            "net_profit_dollars": round(net_profit_dollars, 2),
            "max_drawdown_pct": round(max_dd_pct, 4),
            "annualized_sharpe": round(float(annualized_sharpe), 4),
            "sharpe_per_trade": round(float(sharpe_per_trade), 4),
            "sortino_ratio": round(float(sortino_ratio), 4),
            "calmar_ratio": round(float(calmar_ratio), 4),
            "trades_per_year": round(float(tpy), 4) if tpy is not None else None,
            "sample_years": round(float(years), 4) if years is not None else None,
            "annualization_basis": basis,
        }
