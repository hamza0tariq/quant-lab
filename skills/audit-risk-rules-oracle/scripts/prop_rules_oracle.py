#!/usr/bin/env python3
"""Reference ORACLE for prop-firm account rules. Use it for differential testing of the production risk engine:
feed identical event streams to the oracle and to production, then compare floors, headroom, breach and lock decisions.
All definitions are explicit and configurable so each firm profile can be encoded exactly. Pure Python 3.9+, needs zoneinfo (pip install tzdata on Windows).
Conventions: breach when equity <= floor (set breach_inclusive=False for '<'). Day IDs start at the reset time in reset_tz."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Optional, List, Dict, Tuple
from zoneinfo import ZoneInfo

@dataclass
class Rules:
    initial_balance: float
    daily_loss_pct: float
    max_dd_pct: float
    daily_basis: str = "start_balance"        # start_balance | start_equity | higher_of
    daily_amount_base: str = "basis"          # basis: pct of the basis; initial: pct of initial balance subtracted from the basis
    dd_type: str = "static"                   # static | trailing_equity | trailing_balance
    trail_amount_base: str = "initial"        # initial: fixed dollars (pct of initial); peak: pct of the peak
    lock_at_initial: bool = False             # trailing floor stops rising once it reaches the initial balance
    profit_target_pct: Optional[float] = None
    consistency_pct: Optional[float] = None
    consistency_def: str = "largest_day_over_total"   # or best_day_over_target
    min_trading_days: int = 0
    min_profitable_days: int = 0
    min_profit_day_pct: float = 0.0           # of initial balance, for a day to count as profitable
    reset_tz: str = "America/New_York"
    reset_time: str = "17:00"
    breach_inclusive: bool = True

def day_id(ts_utc: datetime, rules: Rules):
    if ts_utc.tzinfo is None:
        raise ValueError("timestamps must be timezone-aware UTC")
    loc = ts_utc.astimezone(ZoneInfo(rules.reset_tz))
    h, m = (int(x) for x in rules.reset_time.split(":"))
    return (loc - timedelta(hours=h, minutes=m)).date()

class Account:
    def __init__(self, rules: Rules):
        self.r = rules
        self.balance = self.equity = rules.initial_balance
        self.peak_equity = self.peak_balance = rules.initial_balance
        self.day = None
        self.day_start_balance = self.day_start_equity = rules.initial_balance
        self.day_pnl: Dict = {}          # closed day -> balance change
        self.days_traded: set = set()
        self.first_breach: Optional[Tuple[str, datetime]] = None

    def on_tick(self, ts_utc: datetime, balance: float, equity: float, traded: bool = False):
        d = day_id(ts_utc, self.r)
        if self.day is None:
            self.day = d; self.day_start_balance = balance; self.day_start_equity = equity
        elif d != self.day:
            self.day_pnl[self.day] = self.balance - self.day_start_balance
            self.day = d; self.day_start_balance = balance; self.day_start_equity = equity
        self.balance, self.equity = balance, equity
        self.peak_equity = max(self.peak_equity, equity); self.peak_balance = max(self.peak_balance, balance)
        if traded:
            self.days_traded.add(d)
        st = self.status()
        if st["breach"] and not self.first_breach:
            self.first_breach = (st["breach"], ts_utc)
        return st

    def daily_floor(self) -> float:
        r = self.r
        basis = {"start_balance": self.day_start_balance, "start_equity": self.day_start_equity,
                 "higher_of": max(self.day_start_balance, self.day_start_equity)}[r.daily_basis]
        amount = basis * r.daily_loss_pct / 100 if r.daily_amount_base == "basis" else r.initial_balance * r.daily_loss_pct / 100
        return basis - amount

    def trailing_floor(self) -> float:
        r = self.r
        if r.dd_type == "static":
            return r.initial_balance * (1 - r.max_dd_pct / 100)
        peak = self.peak_equity if r.dd_type == "trailing_equity" else self.peak_balance
        amount = r.initial_balance * r.max_dd_pct / 100 if r.trail_amount_base == "initial" else peak * r.max_dd_pct / 100
        floor = peak - amount
        if r.lock_at_initial:
            floor = min(floor, r.initial_balance)
        return floor

    def _hit(self, eq, floor):
        return eq <= floor if self.r.breach_inclusive else eq < floor

    def status(self) -> dict:
        df, tf = self.daily_floor(), self.trailing_floor()
        breach = "TRAILING" if self._hit(self.equity, tf) else ("DAILY" if self._hit(self.equity, df) else None)
        return {"daily_floor": df, "trailing_floor": tf, "daily_headroom": self.equity - df,
                "trailing_headroom": self.equity - tf, "binding_headroom": min(self.equity - df, self.equity - tf), "breach": breach}

    def closed_days(self) -> Dict:
        d = dict(self.day_pnl)
        if self.day is not None:
            d[self.day] = self.balance - self.day_start_balance
        return d

    def consistency(self) -> Optional[dict]:
        r = self.r
        if r.consistency_pct is None:
            return None
        pnls = self.closed_days()
        total = sum(pnls.values()); best = max(pnls.values()) if pnls else 0.0
        if r.consistency_def == "best_day_over_target":
            if not r.profit_target_pct:
                return {"ratio": None, "ok": None}
            ratio = best / (r.initial_balance * r.profit_target_pct / 100)
        else:
            ratio = (best / total) if total > 0 else None
        ok = None if ratio is None else ratio <= r.consistency_pct / 100 + 1e-12
        return {"ratio": ratio, "ok": ok, "best_day": best, "total": total}

    def payout_eligible(self) -> dict:
        r = self.r
        pnls = self.closed_days()
        prof_days = sum(1 for v in pnls.values() if v >= r.initial_balance * r.min_profit_day_pct / 100 and v > 0)
        cons = self.consistency()
        checks = {"no_breach": self.first_breach is None,
                  "min_trading_days": len(self.days_traded) >= r.min_trading_days,
                  "min_profitable_days": prof_days >= r.min_profitable_days,
                  "consistency": True if cons is None else bool(cons["ok"]),
                  "target": True if not r.profit_target_pct else (self.balance - r.initial_balance) >= r.initial_balance * r.profit_target_pct / 100}
        return {"eligible": all(checks.values()), "checks": checks, "profitable_days": prof_days}

def replay(rules: Rules, events: List[Tuple[datetime, float, float]]):
    acc = Account(rules); out = []
    for ts, bal, eq in events:
        out.append(acc.on_tick(ts, bal, eq))
    return acc, out
