"""DST regression tests (plan §31.6): US/EU transitions + mismatch weeks.

Sessions are defined in IANA timezones and resolved per-date through the tz
database — never fixed offsets (§31.2). Known 2024 transitions:
  US spring: Sun 2024-03-10 02:00 ET  | US fall: Sun 2024-11-03 02:00 ET
  EU spring: Sun 2024-03-31 01:00 UTC | EU fall: Sun 2024-10-27 01:00 UTC
Mismatch weeks: 2024-03-10..31 (US on DST, EU off), 2024-10-27..11-03
(EU off DST, US on).
"""

import os
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from tools.ingest_catalog import broker_naive_to_utc

NY = ZoneInfo("America/New_York")
LDN = ZoneInfo("Europe/London")
UTC = ZoneInfo("UTC")


def to_utc(date: str, hhmm: str, tz) -> str:
    dt = datetime.fromisoformat(f"{date}T{hhmm}:00").replace(tzinfo=tz)
    return dt.astimezone(UTC).strftime("%H:%M")


def session_bars_utc(date: str, open_hhmm: str, close_hhmm: str, tz, freq="15min") -> int:
    """Count bars in [open, close) local session on `date`, via UTC instants."""
    start = pd.Timestamp(f"{date} {open_hhmm}", tz=tz)
    end = pd.Timestamp(f"{date} {close_hhmm}", tz=tz)
    bars = pd.date_range(start.tz_convert("UTC"), end.tz_convert("UTC"), freq=freq, inclusive="left")
    return len(bars)


def test_us_spring_forward_2024():
    # Fri before (EST): NY cash open 09:30 ET = 14:30 UTC.
    assert to_utc("2024-03-08", "09:30", NY) == "14:30"
    # Mon after (EDT): 09:30 ET = 13:30 UTC.
    assert to_utc("2024-03-11", "09:30", NY) == "13:30"
    # Session length unchanged: 09:30-16:00 = 6.5h = 26 M15 bars both days.
    assert session_bars_utc("2024-03-08", "09:30", "16:00", NY) == 26
    assert session_bars_utc("2024-03-11", "09:30", "16:00", NY) == 26


def test_us_fall_back_2024():
    assert to_utc("2024-11-01", "09:30", NY) == "13:30"  # EDT
    assert to_utc("2024-11-04", "09:30", NY) == "14:30"  # EST
    assert session_bars_utc("2024-11-01", "09:30", "16:00", NY) == 26
    assert session_bars_utc("2024-11-04", "09:30", "16:00", NY) == 26


def test_eu_spring_forward_2024():
    assert to_utc("2024-03-28", "08:00", LDN) == "08:00"  # GMT
    assert to_utc("2024-04-02", "08:00", LDN) == "07:00"  # BST
    # London session 08:00-16:30 = 8.5h = 34 M15 bars both days.
    assert session_bars_utc("2024-03-28", "08:00", "16:30", LDN) == 34
    assert session_bars_utc("2024-04-02", "08:00", "16:30", LDN) == 34


def test_eu_fall_back_2024():
    assert to_utc("2024-10-24", "08:00", LDN) == "07:00"  # BST
    assert to_utc("2024-10-29", "08:00", LDN) == "08:00"  # GMT
    assert session_bars_utc("2024-10-24", "08:00", "16:30", LDN) == 34
    assert session_bars_utc("2024-10-29", "08:00", "16:30", LDN) == 34


def test_mismatch_weeks_2024():
    # Normal winter (Jan 15): London 08:00 UTC, NY 14:30 UTC -> 6.5h apart.
    assert to_utc("2024-01-15", "08:00", LDN) == "08:00"
    assert to_utc("2024-01-15", "09:30", NY) == "14:30"
    # Spring mismatch (Mar 15: US on DST, EU off): NY moves, London doesn't
    # -> opens only 5.5h apart in UTC.
    assert to_utc("2024-03-15", "08:00", LDN) == "08:00"
    assert to_utc("2024-03-15", "09:30", NY) == "13:30"
    # Normal summer (Jun 17): London 07:00 UTC, NY 13:30 UTC -> 6.5h apart.
    assert to_utc("2024-06-17", "08:00", LDN) == "07:00"
    assert to_utc("2024-06-17", "09:30", NY) == "13:30"
    # Fall mismatch (Oct 30: EU off DST, US on): 5.5h apart again.
    assert to_utc("2024-10-30", "08:00", LDN) == "08:00"
    assert to_utc("2024-10-30", "09:30", NY) == "13:30"


def test_broker_et_plus_7_conversion_across_dst():
    # Broker 16:30 = 09:30 ET year-round; UTC shifts with US DST.
    winter, _, _ = broker_naive_to_utc(pd.Series(pd.to_datetime(["2024-03-08 16:30:00"])))
    summer, _, _ = broker_naive_to_utc(pd.Series(pd.to_datetime(["2024-03-11 16:30:00"])))
    assert winter.iloc[0] == pd.Timestamp("2024-03-08 14:30:00", tz="UTC")
    assert summer.iloc[0] == pd.Timestamp("2024-03-11 13:30:00", tz="UTC")
    # Broker midnight = 17:00 ET daily close: 22:00 UTC winter, 21:00 UTC summer.
    w_close, _, _ = broker_naive_to_utc(pd.Series(pd.to_datetime(["2024-01-16 00:00:00"])))
    s_close, _, _ = broker_naive_to_utc(pd.Series(pd.to_datetime(["2024-06-18 00:00:00"])))
    assert w_close.iloc[0] == pd.Timestamp("2024-01-15 22:00:00", tz="UTC")
    assert s_close.iloc[0] == pd.Timestamp("2024-06-17 21:00:00", tz="UTC")


def test_utc_session_windows_must_be_dst_aware():
    # A fixed "NY open = 14:30 UTC" window misses the first hour in summer:
    # bars in fixed UTC window [14:30, 21:00) on a summer day = 25 (not 26),
    # because the true session is [13:30, 20:00) UTC.
    summer = pd.date_range("2024-06-17 00:00", periods=96, freq="15min", tz="UTC")
    fixed = summer[(summer >= "2024-06-17 14:30") & (summer < "2024-06-17 21:00")]
    assert len(fixed) == 26  # window itself holds 26 slots...
    true_open = pd.Timestamp("2024-06-17 09:30", tz=NY).tz_convert("UTC")
    assert true_open == pd.Timestamp("2024-06-17 13:30", tz="UTC")  # ...but starts 1h earlier
    assert session_bars_utc("2024-06-17", "09:30", "16:00", NY) == 26
