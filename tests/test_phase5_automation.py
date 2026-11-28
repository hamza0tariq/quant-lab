"""Phase 5 automation tests (hermetic, tmp dirs only).

Covers: audit_recompute drift detection on synthetic result+scorecard
fixtures, intake_process dry-run / quarantine / duplicate handling with a tmp
queue + tmp KB (real kb_capture against the tmp KB; capture failure via
monkeypatch), status_summary rendering with faked systemctl/health, plus
kb_reindex dirty-check and watchdog restart behaviour. No network, no VM, no
candidate validations (owner gate §42).
"""

import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "tools")))

import audit_recompute
import intake_process
import kb_reindex
import status_summary
import watchdog


# --------------------------------------------------------------------------
# audit_recompute fixtures (schema mirrors the real VM sample run)
# --------------------------------------------------------------------------

def make_result(**overrides):
    metrics = {
        "total_trades": 100,
        "win_rate": 0.55,
        "net_sum_r": 25.0,
        "profit_factor": 1.8,
        "mean_R": 0.25,
        "ci_lower": 0.05,
        "ci_upper": 0.45,
        "bootstrap_method": "trade_block_no_timestamps",
        "bootstrap_resamples": 10000,
        "bootstrap_seed": 42,
        "cost_coverage_ratio": 2.5,
        "stress_1_5x_mean_R": 0.20,  # mean_R - 0.5 * cost_per_trade_r
        "cost_per_trade_r": 0.1,
        "total_bars": 5000,
        "directional_breakdown": {
            "long": {"status": "MEASURED", "trades": 60, "win_rate": 0.6,
                     "mean_R": 0.25, "profit_factor": 2.0, "net_sum_R": 15.0},
            "short": {"status": "MEASURED", "trades": 40, "win_rate": 0.475,
                      "mean_R": 0.25, "profit_factor": 1.5, "net_sum_R": 10.0},
        },
        "mfe_horizon": {"total_trades_profiled": 100, "winning_trades_count": 55},
    }
    result = {
        "strategy_id": "FAKE_STRAT_001",
        "family_id": "FAM_FAKE",
        "descriptor_hash": "a" * 64,
        "final_label": "QUALIFIED",
        "reason_codes": [],
        "metrics": metrics,
        "timestamp": "2026-11-29T00:00:00+00:00",
        "dossier_markdown": "# fake",
    }
    result.update(overrides)
    return result


def make_scorecard(track="sprint", **overrides):
    sc = {
        "strategy_id": "FAKE_STRAT_001",
        "track": track,
        "descriptor_hash": "a" * 64,
        "data_checksum": "b" * 64,
        "data_catalog_id": "FAKE_H1",
        "seed": 42,
        "code_commit": "deadbeef",
        "run_id": "abc123",
        "run_at_utc": "2026-11-29T00:00:00+00:00",
        "rejection_class": None,
        "gates": {"expectancy_ci_gt_0": True, "friction_applied": True,
                  "mechanism_signature": True, "min_trades": True,
                  "multiple_testing": True, "plateau": True,
                  "wfe_and_pf_and_folds": True},
        "metrics_oos": {"profit_factor": 1.8, "win_rate": 0.55,
                        "expectancy_r": 0.25, "expectancy_ci95_lower_r": 0.05,
                        "trades": 100, "dsr_probability": None,
                        "folds_positive_fraction": None, "holm_bh_p": None,
                        "max_drawdown_r": None, "plateau_median_ratio": None,
                        "sharpe_annualised": None, "wfe": None},
        f"verdict_{track}": f"QUALIFIED-{track.upper()}",
        f"status_{track}": "qualified",
    }
    sc.update(overrides)
    return sc


def write_pair(results_dir: Path, job="job1", strat="FAKE_STRAT_001",
               result=None, scorecard=None, track="sprint"):
    d = results_dir / job / strat
    d.mkdir(parents=True, exist_ok=True)
    (d / f"result.{track}.json").write_text(
        json.dumps(result or make_result()), encoding="utf-8")
    (d / f"scorecard.{track}.json").write_text(
        json.dumps(scorecard or make_scorecard(track)), encoding="utf-8")
    return d


def test_audit_clean_pair_no_drift(tmp_path):
    results = tmp_path / "results"
    write_pair(results)
    report = audit_recompute.run_audit(results)
    assert report["clean"] is True
    assert report["drift_count"] == 0
    assert report["track_pairs_audited"] == 1


def test_audit_detects_scorecard_metric_tamper(tmp_path):
    results = tmp_path / "results"
    sc = make_scorecard()
    sc["metrics_oos"]["profit_factor"] = 9.99
    write_pair(results, scorecard=sc)
    report = audit_recompute.run_audit(results)
    assert report["clean"] is False
    checks = {f["check"] for f in report["findings"]}
    assert "oos_profit_factor_mismatch" in checks


def test_audit_detects_descriptor_and_identity_drift(tmp_path):
    results = tmp_path / "results"
    res = make_result(descriptor_hash="c" * 64)
    res["metrics"]["mean_R"] = 0.99  # breaks net_sum_r/total_trades identity
    write_pair(results, result=res)
    report = audit_recompute.run_audit(results)
    checks = {f["check"] for f in report["findings"]
              if f["severity"] == "drift"}
    assert "descriptor_hash_mismatch" in checks
    assert "mean_r_identity" in checks


def test_audit_detects_qualified_with_failed_gate(tmp_path):
    results = tmp_path / "results"
    sc = make_scorecard()
    sc["gates"]["min_trades"] = False
    write_pair(results, scorecard=sc)
    report = audit_recompute.run_audit(results)
    checks = {f["check"] for f in report["findings"]}
    assert "qualified_with_failed_gates" in checks
    assert report["clean"] is False


def test_audit_rejected_run_with_null_gates_is_note_not_drift(tmp_path):
    """Mirror of the real VM sample: REJECTED, gates all null, metrics_oos
    mostly null — must not be reported as drift."""
    results = tmp_path / "results"
    res = make_result(final_label="REJECTED",
                      reason_codes=["NEGATIVE_EXPECTANCY"])
    res["metrics"].update({"win_rate": 0.0, "profit_factor": 0.0,
                           "net_sum_r": -600.0, "mean_R": -6.0,
                           "ci_lower": -6.1, "ci_upper": -5.9,
                           "cost_per_trade_r": 6.0,
                           "stress_1_5x_mean_R": -9.0})
    res["metrics"]["directional_breakdown"] = {
        "long": {"status": "MEASURED", "trades": 70, "win_rate": 0.0,
                 "mean_R": -6.0, "profit_factor": 0.0, "net_sum_R": -420.0},
        "short": {"status": "MEASURED", "trades": 30, "win_rate": 0.0,
                  "mean_R": -6.0, "profit_factor": 0.0, "net_sum_R": -180.0},
    }
    sc = make_scorecard(verdict_sprint="REJECTED", status_sprint="rejected",
                        rejection_class="NEGATIVE_EXPECTANCY")
    sc["gates"] = {k: None for k in sc["gates"]}
    sc["metrics_oos"] = {k: None for k in sc["metrics_oos"]}
    sc["metrics_oos"]["profit_factor"] = 0.0
    sc["metrics_oos"]["win_rate"] = 0.0
    write_pair(results, result=res, scorecard=sc)
    report = audit_recompute.run_audit(results)
    assert report["clean"] is True
    notes = {f["check"] for f in report["findings"] if f["severity"] == "note"}
    assert "gates_not_evaluated" in notes


def test_audit_invalid_run_missing_provenance_is_note(tmp_path):
    """Real VM run 16867f51250744f7: PIPELINE_EXCEPTION -> INVALID with null
    descriptor_hash. Missing provenance on an INVALID run is a note."""
    results = tmp_path / "results"
    res = make_result(final_label="INVALID", descriptor_hash=None,
                      reason_codes=["PIPELINE_EXCEPTION:FileNotFoundError:x"])
    sc = make_scorecard(descriptor_hash=None, verdict_sprint="INVALID",
                        status_sprint="rejected",
                        rejection_class="PIPELINE_EXCEPTION:FileNotFoundError:x")
    write_pair(results, result=res, scorecard=sc)
    report = audit_recompute.run_audit(results)
    assert report["clean"] is True
    notes = {f["check"] for f in report["findings"] if f["severity"] == "note"}
    assert "descriptor_hash_missing" in notes


def test_audit_main_writes_reports_and_exit_codes(tmp_path):
    results = tmp_path / "results"
    out = tmp_path / "audit"
    write_pair(results)
    rc = audit_recompute.main(
        ["--results-dir", str(results), "--out-dir", str(out)])
    assert rc == 0
    assert (out / "audit_latest.json").is_file()
    assert (out / "audit_latest.md").is_file()
    # Tamper -> exit 1
    sc_path = results / "job1" / "FAKE_STRAT_001" / "scorecard.sprint.json"
    sc = json.loads(sc_path.read_text())
    sc["seed"] = 999
    sc_path.write_text(json.dumps(sc))
    rc = audit_recompute.main(
        ["--results-dir", str(results), "--out-dir", str(out)])
    assert rc == 1
    # Missing dir -> exit 2 (fail-closed)
    rc = audit_recompute.main(
        ["--results-dir", str(tmp_path / "nope"), "--out-dir", str(out)])
    assert rc == 2


# --------------------------------------------------------------------------
# intake_process
# --------------------------------------------------------------------------

def make_queue(tmp_path):
    queue = tmp_path / "queue" / "intake"
    for sub in ("completed", "processing", "quarantined"):
        (queue / sub).mkdir(parents=True)
    (queue / ".gitkeep").write_text("")
    kb_root = tmp_path / "knowledgebase"
    (kb_root / "01_research_intake_and_sources").mkdir(parents=True)
    return queue, kb_root


def test_intake_dry_run_changes_nothing(tmp_path):
    queue, kb_root = make_queue(tmp_path)
    item = queue / "idea.txt"
    item.write_text("A momentum idea worth capturing.\n")
    rc = intake_process.main(["--queue-dir", str(queue),
                              "--kb-root", str(kb_root), "--dry-run"])
    assert rc == 0
    assert item.is_file()  # not moved
    assert list(kb_root.rglob("*.md")) == []  # no KB writes


def test_intake_captures_normalizes_and_completes(tmp_path):
    queue, kb_root = make_queue(tmp_path)
    item = queue / "momentum_note.md"
    item.write_text("# Momentum note\n\nBreakout retest idea.\n")
    rc = intake_process.main(["--queue-dir", str(queue),
                              "--kb-root", str(kb_root)])
    assert rc == 0
    assert not item.exists()
    assert (queue / "completed" / "momentum_note.md").is_file()
    kb_files = list(kb_root.rglob("*.md"))
    assert len(kb_files) == 1
    text = kb_files[0].read_text(encoding="utf-8")
    assert "## Source (verbatim)" in text
    assert "Breakout retest idea." in text
    assert "status: normalized" in text  # Stage B promotion applied


def test_intake_duplicate_is_success(tmp_path):
    queue, kb_root = make_queue(tmp_path)
    # kb_capture's content_hash covers the full body including the title
    # (derived from the filename here), so the dedupe case is the same file
    # dropped into the queue twice.
    (queue / "note.txt").write_text("Same content twice.\n")
    intake_process.main(["--queue-dir", str(queue), "--kb-root", str(kb_root)])
    (queue / "note.txt").write_text("Same content twice.\n")
    rc = intake_process.main(["--queue-dir", str(queue),
                              "--kb-root", str(kb_root)])
    assert rc == 0
    assert (queue / "completed" / "note-2.txt").is_file()
    assert len(list(kb_root.rglob("*.md"))) == 1  # dedupe: no second file


def test_intake_quarantines_unsupported_extension(tmp_path):
    queue, kb_root = make_queue(tmp_path)
    (queue / "payload.bin").write_bytes(b"\x00\x01\x02")
    rc = intake_process.main(["--queue-dir", str(queue),
                              "--kb-root", str(kb_root)])
    assert rc == 0
    assert (queue / "quarantined" / "payload.bin").is_file()
    sidecar = queue / "quarantined" / "payload.bin.error.txt"
    assert sidecar.is_file()
    assert "unsupported extension" in sidecar.read_text()


def test_intake_quarantines_on_capture_failure(tmp_path, monkeypatch):
    queue, kb_root = make_queue(tmp_path)
    (queue / "broken.txt").write_text("will fail capture\n")
    monkeypatch.setattr(
        intake_process, "capture_item",
        lambda item, root: {"ok": False, "duplicate": False,
                            "kb_path": None, "error": "synthetic failure"})
    rc = intake_process.main(["--queue-dir", str(queue),
                              "--kb-root", str(kb_root)])
    assert rc == 0
    assert (queue / "quarantined" / "broken.txt").is_file()
    assert "synthetic failure" in (
        queue / "quarantined" / "broken.txt.error.txt").read_text()


# --------------------------------------------------------------------------
# status_summary
# --------------------------------------------------------------------------

def _fake_db(path: Path, tables: dict):
    conn = sqlite3.connect(str(path))
    for table, n in tables.items():
        conn.execute(f"CREATE TABLE {table} (id INTEGER)")
        conn.executemany(f"INSERT INTO {table} VALUES (?)",
                         [(i,) for i in range(n)])
    conn.commit()
    conn.close()


def test_status_summary_renders_with_fakes(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    (repo / "knowledgebase").mkdir(parents=True)
    (repo / "knowledgebase" / "a.md").write_text("# a\n")
    (repo / "strategies" / "candidate").mkdir(parents=True)
    (repo / "strategies" / "candidate" / "S1.md").write_text("x")
    (repo / "strategies" / "candidate" / "README.md").write_text("x")
    ledger = tmp_path / "ledger.db"
    _fake_db(ledger, {"verdicts": 3, "trials": 5})
    control = tmp_path / "control.db"
    _fake_db(control, {"jobs": 2, "strategy_status": 1, "chat_usage": 0})
    exports = tmp_path / "exports"
    (exports / "20261129T000000Z").mkdir(parents=True)

    monkeypatch.setenv("QUANT_LAB_LEDGER_DB", str(ledger))
    monkeypatch.setenv("QUANT_LAB_CONTROL_DB", str(control))
    monkeypatch.setenv("QUANT_LAB_EXPORT_DIR", str(exports))
    monkeypatch.setenv("QUANT_LAB_BIND", "127.0.0.1")
    monkeypatch.setattr(status_summary, "systemctl_is_active",
                        lambda unit: "active")
    monkeypatch.setattr(status_summary, "health_check",
                        lambda bind, **kw: {"url": "http://127.0.0.1:8765/health",
                                            "status": 200})
    status_dir = tmp_path / "status"
    rc = status_summary.main(["--status-dir", str(status_dir),
                              "--repo", str(repo)])
    assert rc == 0
    latest = (status_dir / "latest.md").read_text(encoding="utf-8")
    assert "quantlab-api.service | active" in latest
    assert "-> 200" in latest
    assert "verdicts: 3" in latest
    assert "jobs: 2" in latest
    assert "Knowledgebase markdown files: 1" in latest
    assert "Candidate files: 1" in latest
    assert "Last export: 20261129T000000Z" in latest
    assert len(list(status_dir.glob("20*.md"))) == 1


def test_status_summary_graceful_without_systemctl(tmp_path, monkeypatch):
    def _boom(*a, **kw):
        raise OSError("no systemctl here")
    monkeypatch.setattr(status_summary.subprocess, "run", _boom)
    assert status_summary.systemctl_is_active("quantlab-api.service") \
        == "unavailable"
    # Full render still works with everything degraded.
    monkeypatch.setattr(status_summary, "health_check",
                        lambda bind, **kw: {"url": "http://x/health",
                                            "status": "unreachable (test)"})
    monkeypatch.delenv("QUANT_LAB_LEDGER_DB", raising=False)
    data = status_summary.collect(tmp_path)
    md = status_summary.render_markdown(data)
    assert "unavailable" in md
    assert "unreachable" in md


# --------------------------------------------------------------------------
# kb_reindex + watchdog
# --------------------------------------------------------------------------

def test_kb_reindex_skips_when_unchanged(tmp_path, monkeypatch):
    kb_root = tmp_path / "knowledgebase"
    kb_root.mkdir()
    (kb_root / "a.md").write_text("# a\n")
    state = tmp_path / "state" / "kb_reindex_state.json"
    calls = []

    def fake_graphify(root, timeout):
        calls.append(root)
        return subprocess.CompletedProcess([], 0, stdout="ok", stderr="")

    monkeypatch.setattr(kb_reindex, "run_graphify", fake_graphify)
    rc = kb_reindex.main(["--kb-root", str(kb_root),
                          "--state-file", str(state)])
    assert rc == 0 and len(calls) == 1  # first run: no state -> rebuild
    rc = kb_reindex.main(["--kb-root", str(kb_root),
                          "--state-file", str(state)])
    assert rc == 0 and len(calls) == 1  # unchanged -> skip
    (kb_root / "b.md").write_text("# b\n")
    rc = kb_reindex.main(["--kb-root", str(kb_root),
                          "--state-file", str(state)])
    assert rc == 0 and len(calls) == 2  # dirty -> rebuild
    rc = kb_reindex.main(["--kb-root", str(kb_root),
                          "--state-file", str(state), "--full"])
    assert rc == 0 and len(calls) == 3  # --full forces


def test_kb_reindex_failure_is_nonzero_and_not_recorded(tmp_path, monkeypatch):
    kb_root = tmp_path / "knowledgebase"
    kb_root.mkdir()
    (kb_root / "a.md").write_text("# a\n")
    state = tmp_path / "kb_reindex_state.json"
    monkeypatch.setattr(
        kb_reindex, "run_graphify",
        lambda root, timeout: subprocess.CompletedProcess(
            [], 1, stdout="", stderr="boom"))
    rc = kb_reindex.main(["--kb-root", str(kb_root),
                          "--state-file", str(state)])
    assert rc == 1
    assert not state.exists()  # failure never recorded as success


def test_watchdog_healthy_and_recovery(tmp_path, monkeypatch):
    states = {"quantlab-api.service": "active",
              "quantlab-mcp.service": "active"}
    monkeypatch.setattr(watchdog, "systemctl_is_active",
                        lambda u: states[u])
    monkeypatch.setattr(watchdog, "health_ok", lambda bind, **kw: True)
    assert watchdog.run(tmp_path, "127.0.0.1", settle_seconds=0) == 0
    assert not (tmp_path / "watchdog.log").exists()

    states["quantlab-mcp.service"] = "failed"

    def fake_restart(unit):
        states[unit] = "active"
        return subprocess.CompletedProcess([], 0, stdout="", stderr="")

    monkeypatch.setattr(watchdog, "restart_unit", fake_restart)
    assert watchdog.run(tmp_path, "127.0.0.1", settle_seconds=0) == 0
    log = (tmp_path / "watchdog.log").read_text()
    assert "recovered after restart" in log

    states["quantlab-mcp.service"] = "failed"
    monkeypatch.setattr(
        watchdog, "restart_unit",
        lambda unit: subprocess.CompletedProcess([], 0, stdout="",
                                                 stderr=""))
    assert watchdog.run(tmp_path, "127.0.0.1", settle_seconds=0) == 1
    assert "STILL DOWN" in (tmp_path / "watchdog.log").read_text()
