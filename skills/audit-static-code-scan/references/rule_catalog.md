# Scanner rule catalog and triage notes

| Rule | Severity | Meaning | Typical true positive | Typical false positive |
| :--- | :--- | :--- | :--- | :--- |
| R001 | HIGH/MEDIUM | except with only pass/continue/constant return | failure in dispatch or risk path vanishes | optional cleanup code |
| R002 | HIGH | `if len(x) >= N:` guard without else/return | macro filter skipped when data missing | logging-only blocks |
| R003 | LOW | wall-clock call | session decided by now() for a historical bar | heartbeat timestamps |
| R004 | HIGH | hour and minute compared separately with and | `hour>=20 and minute>=45` | different variables |
| R005 | INFO | hardcoded hour/day/weekday comparison | time filters to inventory | non-trading code |
| R006 | HIGH | 0.0.0.0 bind or CORS wildcard | router/API exposed | dev-only script |
| R007 | HIGH | `if not token:` branch (verify it denies) | auth allows when unset | validation that raises |
| R008 | MEDIUM | absolute user-profile path | breaks on another machine | comments |
| R009 | HIGH | possible secret | token in repo | test placeholder |
| R010 | LOW | TODO/FIXME/HACK | unfinished risk logic | docs |
| R012 | LOW | mutable default argument | shared state leak | immutable use |
| R013 | HIGH/MEDIUM | eval/exec/os.system/shell=True/verify=False | command injection | tooling script |
| R014 | MEDIUM | time.sleep inside async def | event loop stalls, heartbeats lost | thread executor |
| R015 | HIGH | SQL built by f-string/concat | injection, quoting bugs | constant strings |
| R019 | MEDIUM | fromtimestamp without tz | local-time dependence | display code |
| R020 | INFO | random in execution-like code | jitter/dither: policy review | simulation |
| R021 | LOW | TP assigned 0 | consumers treat 0 as hit | explicit no-TP handling |
| R023 | MEDIUM | HTTP call without timeout | hangs the loop | already wrapped |
| R024 | MEDIUM | debug=True | debug server exposed | local dev |

## Manual patterns worth grepping
`.get(` on risk config keys with defaults; `except Exception` followed by logging and continue inside order paths; `round(` on lots (floor vs nearest); `float ==`; `asyncio.create_task` without stored reference or exception callback; `datetime.now()` mixed with aware datetimes; `sorted(` on mixed timestamps; global dictionaries mutated from several tasks; SQLite connections shared across threads.
