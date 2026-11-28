# Phase 5 — Automation tools + systemd units

Phase 5 adds scheduled maintenance automation to the VM control plane. Every
tool is stdlib-only, fail-closed, and read-only with respect to candidates,
the ledger, and run results. **Owner gate §42 applies to all of it: no timer
ever runs a candidate validation or changes a candidate/verdict status.**
Validations still happen only via an owner-approved job through the API/MCP.

## Tools

| Tool | Purpose | Writes |
|---|---|---|
| `tools/audit_recompute.py` | Weekly read-only audit: recomputes identities inside every stored `result.*.json` (mean_R, 1.5x-cost stress, CI ordering, directional sums), cross-checks `scorecard.metrics_oos` against `result.metrics`, verifies descriptor_hash/seed/data_checksum/code_commit provenance and verdict↔gates consistency. Exit 1 on drift. | JSON+MD report in `$QUANT_LAB_STATE_DIR/audit/` (or `~/quant-lab-status/audit/`) |
| `tools/kb_reindex.py` | KB graph reindex via the existing `tools/graphify_knowledgebase.py --update` (`python -m graphify update <kb>`, local parse only). `--if-dirty` (default) skips when the KB fingerprint (md count + max mtime + total bytes) is unchanged; `--full` forces. | state file + `kb_reindex.log` JSON lines; `knowledgebase/graphify-out/` |
| `tools/intake_process.py` | Hourly intake: scans top level of `queue/intake/` for `.txt/.md/.json`, runs KB capture (Stage A, dedupe by content_hash; DUPLICATE = success) + single-file normalize (Stage B logic from `kb_normalize`, body-integrity guarded). Success → `queue/intake/completed/`; failure → `queue/intake/quarantined/` + `.error.txt` sidecar. `--dry-run` changes nothing. No enrichment, no validation, no network. | `knowledgebase/01_research_intake_and_sources/...`, queue moves |
| `tools/status_summary.py` | Daily status report: service/timer states, `GET /health`, control + ledger row counts (sqlite3 `mode=ro`), KB/candidate counts, disk/RAM, last export. Env values are never printed. | `~/quant-lab-status/YYYY-MM-DD.md` + `latest.md` |
| `tools/watchdog.py` | Every 15 min: checks `quantlab-api`/`quantlab-mcp` active + `/health` 200; `sudo systemctl restart` when unhealthy, re-checks, logs actions. Exit nonzero if still down. | `~/quant-lab-status/watchdog.log` (actions only) |

## Timers

| Timer | Schedule (UTC) | Service |
|---|---|---|
| `quantlab-export.timer` (Phase 2) | daily | `tools/export_ledger.py` |
| `quantlab-audit.timer` | Sun 03:00 | `tools/audit_recompute.py` |
| `quantlab-kb-reindex.timer` | daily 01:30 | `tools/kb_reindex.py --if-dirty` |
| `quantlab-intake.timer` | hourly | `tools/intake_process.py` |
| `quantlab-status.timer` | daily 00:30 | `tools/status_summary.py` |
| `quantlab-watchdog.timer` | every 15 min (`OnUnitActiveSec`) | `tools/watchdog.py` |

All timers are `Persistent=true` (missed runs fire on boot), except the
watchdog which uses `OnBootSec=5min` + `OnUnitActiveSec=15min`.

## Install on the VM

```bash
cd /home/ubuntu/quant-lab-repo && git pull
sudo cp deploy/systemd/quantlab-{audit,kb-reindex,intake,status,watchdog}.{service,timer} /etc/systemd/system/
sudo cp deploy/logrotate/quant-lab /etc/logrotate.d/quant-lab
sudo systemctl daemon-reload
sudo systemctl enable --now quantlab-audit.timer quantlab-kb-reindex.timer \
  quantlab-intake.timer quantlab-status.timer quantlab-watchdog.timer
systemctl list-timers 'quantlab-*'
```

## Manual triggers

```bash
sudo systemctl start quantlab-audit.service        # or run the tool directly:
cd /home/ubuntu/quant-lab-repo
/home/ubuntu/quant-lab-venv/bin/python tools/audit_recompute.py [--limit N]
/home/ubuntu/quant-lab-venv/bin/python tools/kb_reindex.py --if-dirty   # or --full
/home/ubuntu/quant-lab-venv/bin/python tools/intake_process.py --dry-run
/home/ubuntu/quant-lab-venv/bin/python tools/status_summary.py
/home/ubuntu/quant-lab-venv/bin/python tools/watchdog.py
journalctl -u quantlab-audit.service -n 50 --no-pager
```

## Drive sync status (exports stay local for now)

`rclone` is **not installed or configured on the VM**, so ledger exports
(`quantlab-export.timer`) stay local in `~/quant-lab-exports/<timestamp>/`.
Until rclone (or another sync) is set up on the VM, use the Muse-side upload
path to get an export into Google Drive:

1. From the Muse VM, copy the export dir off the quant VM over Tailscale:
   `scp -r` via the Tailscale proxy (same route as
   `~/workspace/quant-lab-import/ssh-vm.sh`), e.g.
   `scp -r ubuntu@100.116.67.44:~/quant-lab-exports/<timestamp> ~/workspace/quant-lab-exports/`
2. Upload that directory to the Drive folder "Quant Lab" with the Google
   Drive connector (`upload_file` per file, or the connector's folder upload
   if available).
3. Verify the uploaded `manifest.json` row counts match the local copy.

Owner item: decide whether to install+configure rclone on the VM (needs a
one-time Drive OAuth) or keep the Muse-side upload path.

## Owner items

- ~~Approve installing the five new timers + logrotate config on the VM~~
  — installed and enabled 2026-11-28; all six `quantlab-*` timers live
  (see PHASE5_REPORT.md for trigger evidence).
- Decide the Drive-sync route for exports (rclone on VM vs Muse-side upload).
- The audit tool will report `gates_not_evaluated` notes for runs whose
  scorecard gates are all null (current runner behaviour: gates are template
  fields, not populated by `run_dual_track.py`). That is a note, not drift;
  if gates should be populated per run, that is a runner change, out of
  Phase 5 scope.
- Intake items: drop `.txt`/`.md`/`.json` files into `queue/intake/` on the
  VM (or via a git push to the repo, then `git pull` on the VM). Check
  `queue/intake/quarantined/*.error.txt` for rejected items.
