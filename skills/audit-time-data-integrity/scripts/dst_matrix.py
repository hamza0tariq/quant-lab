#!/usr/bin/env python3
"""Daylight-saving scenario matrix. For a year, shows when exchange-local session opens map to different UTC and broker-server times,
and the weeks when US and EU clocks are out of step. Use it to build the time-basis table and to choose test dates.
Usage: python dst_matrix.py --year 2026 --server-tz Europe/Athens Etc/UTC America/New_York --out dst_matrix.csv
Requires zoneinfo (Windows: pip install tzdata). Sessions can be overridden with --sessions name=Zone@HH:MM (repeatable)."""
import argparse, csv
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

DEFAULT_SESSIONS = {"us_cash_open": ("America/New_York", "09:30"), "us_fx_week_close": ("America/New_York", "17:00"),
                    "london_open": ("Europe/London", "08:00"), "tokyo_open": ("Asia/Tokyo", "09:00"), "frankfurt_open": ("Europe/Berlin", "09:00")}

def utc_and_server(d, tzname, hhmm, servers):
    h, m = (int(x) for x in hhmm.split(":"))
    loc = datetime.combine(d, time(h, m), tzinfo=ZoneInfo(tzname))
    u = loc.astimezone(ZoneInfo("UTC"))
    return u.strftime("%H:%M"), {s: u.astimezone(ZoneInfo(s)).strftime("%H:%M") for s in servers}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--year", type=int, default=2026); ap.add_argument("--server-tz", nargs="*", default=["Europe/Athens", "Etc/UTC"])
    ap.add_argument("--sessions", nargs="*", default=[]); ap.add_argument("--out", default="dst_matrix.csv")
    a = ap.parse_args()
    sessions = dict(DEFAULT_SESSIONS)
    for s in a.sessions:
        n, rest = s.split("=", 1); z, t = rest.split("@"); sessions[n] = (z, t)
    rows = []; d = date(a.year, 1, 1)
    prev_key = None; start = d
    days = []
    while d.year == a.year:
        ny = datetime.combine(d, time(12, 0), tzinfo=ZoneInfo("America/New_York")).utcoffset().total_seconds() / 3600
        ld = datetime.combine(d, time(12, 0), tzinfo=ZoneInfo("Europe/London")).utcoffset().total_seconds() / 3600
        entry = {"date": d, "ny_utc_offset": ny, "london_utc_offset": ld, "london_minus_ny_hours": ld - ny}
        for name, (z, t) in sessions.items():
            u, srv = utc_and_server(d, z, t, a.server_tz)
            entry[name + "_utc"] = u
            for s, v in srv.items(): entry[f"{name}_{s}"] = v
        days.append(entry); d += timedelta(days=1)
    keys = [k for k in days[0] if k != "date"]
    ranges = []; cur = None
    for e in days:
        sig = tuple(e[k] for k in keys)
        if cur and cur["sig"] == sig: cur["end"] = e["date"]
        else:
            if cur: ranges.append(cur)
            cur = {"sig": sig, "start": e["date"], "end": e["date"], "e": e}
    ranges.append(cur)
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["from", "to"] + keys)
        for r in ranges: w.writerow([r["start"], r["end"]] + list(r["sig"]))
    print(f"{len(ranges)} distinct regimes in {a.year} -> {a.out}")
    std = max(set(e["london_minus_ny_hours"] for e in days), key=[e["london_minus_ny_hours"] for e in days].count)
    print(f"standard London-minus-New_York offset: {std:+.0f}h; weeks where it differs (EU and US out of step):")
    for r in ranges:
        if r["e"]["london_minus_ny_hours"] != std:
            print(f"  {r['start']} .. {r['end']}  offset {r['e']['london_minus_ny_hours']:+.0f}h  "
                  f"(NY open {r['e']['us_cash_open_utc']}Z, London open {r['e']['london_open_utc']}Z)")
    print("regime list (date range -> session UTC times):")
    for r in ranges:
        print(f"  {r['start']}..{r['end']}: us_cash_open {r['e']['us_cash_open_utc']}Z, fx_week_close {r['e']['us_fx_week_close_utc']}Z, london_open {r['e']['london_open_utc']}Z")

if __name__ == "__main__":
    main()
