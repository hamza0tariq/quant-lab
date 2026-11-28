"""Phase 2 control-plane tests.

FastAPI TestClient + tmp dirs + fake candidate + monkeypatched runner.
The real validation pipeline never runs here: ``run_dual_track_subprocess``
is replaced with a stub that writes fake scorecards, and KB search is
stubbed. Export/restore round-trip uses a real (temp) QuantLedgerDB.
"""

import base64
import importlib.util
import json
import os
import shutil
import sys
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

FAKE_CANDIDATE = """---
strategy_id: FAKE_STRAT_001
family_id: FAM_FAKE
title: Fake Strategy For Tests
symbol: NAS100
timeframe: H1
direction: LONG
archetype: MOMENTUM_BREAKOUT
engine: fake_engine
status: candidate
sprint:
  target_rr: 0.533
harvest:
  target_rr: 2.75
---

## 1. Economic hypothesis

Fake hypothesis for control-plane tests.
"""

API_KEY = "test-api-key"


@pytest.fixture()
def lab(tmp_path, monkeypatch):
    """Tmp repo + state dirs wired through env (core resolves per-call)."""
    root = tmp_path / "repo"
    (root / "strategies" / "candidate").mkdir(parents=True)
    (root / "strategies" / "candidate" / "FAKE_STRAT_001.md").write_text(FAKE_CANDIDATE)
    (root / "strategies" / "candidate" / "README.md").write_text("# not a candidate\n")
    (root / "knowledgebase").mkdir()
    (root / "knowledgebase" / "test_entry.md").write_text("# Test Entry\n\nlondon open sweep notes\n")
    (root / "docs").mkdir()
    (root / "docs" / "TOOL_MAP.md").write_text("# Tool map\n")
    (root / "skills" / "_shared").mkdir(parents=True)
    (root / "skills" / "_shared" / "quant_constants.yaml").write_text("version: test\n")
    (root / "AGENTS.md").write_text("# Agents\n")
    (root / "web_dashboard" / "frontend").mkdir(parents=True)
    (root / "web_dashboard" / "frontend" / "index.html").write_text("<html>dash</html>")
    (root / "tools").mkdir()
    for name in ("kb_query.py", "kb_capture.py", "kb_common.py"):
        shutil.copy(REPO / "tools" / name, root / "tools" / name)

    state = tmp_path / "state"
    ledger_path = tmp_path / "ledger.db"
    from quant_core.ledger.ledger_db import QuantLedgerDB
    ledger = QuantLedgerDB(str(ledger_path))
    ledger.append_trial({
        "family_id": "FAM_FAKE", "descriptor_hash": "hash_fake_1",
        "param_vector": {"p": 1}, "gate_config": {},
    })
    ledger.append_verdict("hash_fake_1", "FAM_FAKE", "REJECTED", ["LOW_N"])

    monkeypatch.setenv("QUANT_LAB_ROOT", str(root))
    monkeypatch.setenv("QUANT_LAB_STATE_DIR", str(state))
    monkeypatch.setenv("QUANT_LAB_LEDGER_DB", str(ledger_path))
    monkeypatch.setenv("QUANT_LAB_API_KEY", API_KEY)
    monkeypatch.setenv("QUANT_LAB_DASH_USER", "dashuser")
    monkeypatch.setenv("QUANT_LAB_DASH_PASSWORD", "dashpass")
    for var in ("GEMINI_API_KEY", "GROQ_API_KEY", "OPENROUTER_API_KEY",
                "CHAT_BACKEND_DEFAULT", "QUANT_LAB_CONTROL_DB",
                "QUANT_LAB_RESULTS_DIR", "QUANT_LAB_DATA_DIR"):
        monkeypatch.delenv(var, raising=False)
    return {"root": root, "state": state, "ledger": ledger_path, "tmp": tmp_path}


@pytest.fixture()
def client(lab):
    from fastapi.testclient import TestClient
    from control_plane.api import app
    return TestClient(app)


def auth():
    return {"X-API-Key": API_KEY}


def fake_runner(candidate_file, out_dir, jobspec):
    """Stub for core.run_dual_track_subprocess: writes fake scorecards."""
    cand_out = Path(out_dir) / "FAKE_STRAT_001"
    cand_out.mkdir(parents=True, exist_ok=True)
    sprint = {
        "strategy_id": "FAKE_STRAT_001", "track": "sprint",
        "status_sprint": "rejected", "verdict_sprint": "REJECTED",
        "run_id": "fake-run-1",
    }
    harvest = {
        "strategy_id": "FAKE_STRAT_001", "track": "harvest",
        "status_harvest": "qualified", "verdict_harvest": "QUALIFIED-HARVEST",
        "run_id": "fake-run-1",
    }
    (cand_out / "scorecard.sprint.json").write_text(json.dumps(sprint))
    (cand_out / "scorecard.harvest.json").write_text(json.dumps(harvest))
    (cand_out / "dossier.sprint.md").write_text("# sprint dossier\n")
    (cand_out / "dossier.harvest.md").write_text("# harvest dossier\n")
    (cand_out / "result.sprint.json").write_text(json.dumps({"final_label": "REJECTED"}))
    (cand_out / "result.harvest.json").write_text(json.dumps({"final_label": "QUALIFIED"}))
    (cand_out / "dual_track_summary.json").write_text(json.dumps({
        "strategy_id": "FAKE_STRAT_001",
        "status_sprint": "rejected", "verdict_sprint": "REJECTED",
        "status_harvest": "qualified", "verdict_harvest": "QUALIFIED-HARVEST",
    }))

    class Proc:
        returncode = 0
        stdout = "ok"
        stderr = ""
    return Proc()


def test_health_no_auth(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert "commit" in body


def test_auth_rejects_without_key(client):
    assert client.get("/api/candidates").status_code == 401
    assert client.get("/jobs").status_code == 401
    assert client.get("/api/candidates", headers={"X-API-Key": "wrong"}).status_code == 401


def test_dashboard_no_login_by_default(client):
    # Owner decision 2026-11-29: dashboard auth off by default
    # (Tailscale membership is the boundary). Page loads with no
    # credentials and sets the same-origin API cookie.
    resp = client.get("/")
    assert resp.status_code == 200
    assert "dash" in resp.text
    assert "ql_dash" in resp.headers.get("set-cookie", "")
    # The cookie authorizes dashboard /api calls; without it -> 401.
    assert client.get("/api/candidates").status_code == 200  # cookie jar
    client.cookies.clear()
    assert client.get("/api/candidates").status_code == 401


def test_dashboard_basic_auth_when_enabled(client, monkeypatch):
    monkeypatch.setenv("QUANT_LAB_DASHBOARD_AUTH", "basic")
    assert client.get("/").status_code == 401
    creds = base64.b64encode(b"dashuser:dashpass").decode()
    resp = client.get("/", headers={"Authorization": f"Basic {creds}"})
    assert resp.status_code == 200
    assert "dash" in resp.text


def test_candidates_list(client):
    resp = client.get("/api/candidates", headers=auth())
    assert resp.status_code == 200
    cands = resp.json()["candidates"]
    ids = [c["strategy_id"] for c in cands]
    assert ids == ["FAKE_STRAT_001"]  # README skipped
    assert cands[0]["symbol"] == "NAS100"
    assert cands[0]["status_sprint"] == "candidate"


def test_candidate_detail_and_404(client):
    resp = client.get("/api/candidates/FAKE_STRAT_001", headers=auth())
    assert resp.status_code == 200
    assert resp.json()["frontmatter"]["engine"] == "fake_engine"
    assert client.get("/api/candidates/NOPE", headers=auth()).status_code == 404


def test_jobspec_validation_rejects_bad_tif(client):
    # TIF is a testable parameter (owner ruling 2026-11-29): tif=6 is
    # accepted (flagged D-14b downstream); only non-positive TIF rejects.
    resp = client.post("/jobs/validate", headers=auth(), json={
        "candidate_id": "FAKE_STRAT_001", "order_type": "limit",
        "limit_tif_bars": 6, "owner_approved": True,
    })
    assert resp.status_code == 202
    resp = client.post("/jobs/validate", headers=auth(), json={
        "candidate_id": "FAKE_STRAT_001", "order_type": "limit",
        "limit_tif_bars": 0, "owner_approved": True,
    })
    assert resp.status_code == 422
    # Unknown fields rejected too.
    resp = client.post("/jobs/validate", headers=auth(), json={
        "candidate_id": "FAKE_STRAT_001", "surprise_field": 1,
    })
    assert resp.status_code == 422
    # Unknown candidate -> 404.
    resp = client.post("/jobs/validate", headers=auth(), json={
        "candidate_id": "NOPE", "owner_approved": True,
    })
    assert resp.status_code == 404
    # Owner gate (§42): no owner_approved -> 422, no job created.
    resp = client.post("/jobs/validate", headers=auth(), json={
        "candidate_id": "FAKE_STRAT_001",
    })
    assert resp.status_code == 422


def test_submit_flow_updates_per_track_status(client, monkeypatch):
    from control_plane import core
    monkeypatch.setattr(core, "run_dual_track_subprocess", fake_runner)

    resp = client.post("/jobs/validate", headers=auth(), json={
        "candidate_id": "FAKE_STRAT_001", "owner_approved": True,
    })
    assert resp.status_code == 202
    job_id = resp.json()["job_id"]

    deadline = time.time() + 10
    job = None
    while time.time() < deadline:
        job = client.get(f"/jobs/{job_id}", headers=auth()).json()
        if job["status"] in ("done", "failed"):
            break
        time.sleep(0.05)
    assert job["status"] == "done", job

    status = core.get_strategy_status("FAKE_STRAT_001")
    assert status["status_sprint"] == "rejected"
    assert status["verdict_sprint"] == "REJECTED"
    assert status["status_harvest"] == "qualified"
    assert status["verdict_harvest"] == "QUALIFIED-HARVEST"
    assert status["last_job_id"] == job_id

    artifacts = client.get(f"/api/runs/{job_id}/artifacts", headers=auth()).json()
    assert artifacts["artifacts"]["sprint"]["scorecard"]["exists"] is True
    assert artifacts["artifacts"]["harvest"]["scorecard"]["content"]["verdict_harvest"] == "QUALIFIED-HARVEST"
    assert artifacts["summary"]["strategy_id"] == "FAKE_STRAT_001"

    jobs = client.get("/jobs", headers=auth()).json()["jobs"]
    assert any(j["id"] == job_id for j in jobs)


def test_ledger_summary(client):
    resp = client.get("/api/ledger/summary", headers=auth())
    assert resp.status_code == 200
    body = resp.json()
    assert body["tables"]["trials"] == 1
    assert body["tables"]["verdicts"] == 1
    assert body["recent_verdicts"][0]["verdict"] == "REJECTED"


def test_kb_search_stubbed_and_entry(client, monkeypatch):
    from control_plane import core
    monkeypatch.setattr(core, "kb_search", lambda q, limit=10, type_filter="all": {
        "query": q,
        "results": [{"title": "Test Entry", "path": "test_entry.md",
                     "locator": "line 1", "snippet": "london", "score": 3.0,
                     "type": "md"}],
    })
    resp = client.get("/api/kb/search", headers=auth(),
                      params={"q": "london", "limit": 5})
    assert resp.status_code == 200
    assert resp.json()["results"][0]["path"] == "test_entry.md"

    resp = client.get("/api/kb/entry", headers=auth(),
                      params={"path": "test_entry.md"})
    assert resp.status_code == 200
    assert "Test Entry" in resp.json()["content"]

    # Traversal must be refused.
    resp = client.get("/api/kb/entry", headers=auth(),
                      params={"path": "../AGENTS.md"})
    assert resp.status_code == 400


def test_kb_search_real_cli(lab):
    from control_plane import core
    out = core.kb_search("london open sweep", limit=5)
    assert out["query"] == "london open sweep"
    assert any(r["path"] == "test_entry.md" for r in out["results"])


def test_kb_capture_via_api(client, lab):
    resp = client.post("/api/kb/capture", headers=auth(), json={
        "text": "A brand new research idea about session drift.",
        "title": "Session Drift Idea",
        "source_type": "owner_idea",
    })
    assert resp.status_code == 200, resp.text
    assert resp.json()["ok"] is True
    assert "CAPTURED" in resp.json()["stdout"]


def test_chat_backend_not_configured_logs_usage(client):
    from control_plane import core
    resp = client.post("/api/chat", headers=auth(), json={
        "backend": "gemini", "message": "propose a validation",
    })
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "backend_not_configured"
    assert body["backend"] == "gemini"
    assert len(body["tier0_context"]) == 3
    assert all(c["sha256"] for c in body["tier0_context"])
    usage = core.list_chat_usage()
    assert usage and usage[0]["backend"] == "gemini"
    assert usage[0]["status"] == "backend_not_configured"


def test_chat_live_call_mocked_transport(client, monkeypatch):
    """Phase 3: key present -> live call via mocked transport; the reply's
    JobSpec proposal is extracted + validated, never executed."""
    from control_plane import chat_router, core
    monkeypatch.setenv("GROQ_API_KEY", "test-key-not-real")

    def fake_post(url, payload, headers, timeout=60):
        assert "groq.com" in url
        assert headers["Authorization"] == "Bearer test-key-not-real"
        assert payload["messages"][0]["role"] == "system"
        assert "Mateo" in payload["messages"][0]["content"]
        return {
            "choices": [{"message": {"content": (
                "Proposed spec:\n```json\n"
                '{"candidate_id": "FAKE_STRAT_001", "tracks": ["sprint"], '
                '"order_type": "limit", "limit_tif_bars": 2}\n```'
            )}}],
            "usage": {"prompt_tokens": 11, "completion_tokens": 7},
        }

    monkeypatch.setattr(chat_router, "_post_json", fake_post)
    resp = client.post("/api/chat", headers=auth(), json={
        "backend": "groq", "message": "propose a sprint validation",
    })
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["proposed_jobspec"]["candidate_id"] == "FAKE_STRAT_001"
    assert body["usage"] == {"prompt_tokens": 11, "completion_tokens": 7}
    # Proposal only: no job was created.
    assert core.list_jobs() == []
    usage = core.list_chat_usage()
    assert usage[0]["status"] == "ok"
    assert usage[0]["prompt_tokens"] == 11
    # Key value never lands in usage notes.
    assert "test-key-not-real" not in (usage[0]["note"] or "")


def test_chat_empty_message_when_key_present(client, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key-not-real")
    resp = client.post("/api/chat", headers=auth(), json={"backend": "groq"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "empty_message"
    assert body["proposed_jobspec"] is None


def test_mcp_tools_list_and_call(lab, monkeypatch):
    from fastapi.testclient import TestClient
    from control_plane import core
    from control_plane.mcp_server import app as mcp_app
    monkeypatch.setattr(core, "kb_search", lambda q, limit=10, type_filter="all": {
        "query": q, "results": [{"title": "T", "path": "test_entry.md",
                                 "locator": "line 1", "snippet": "s",
                                 "score": 1.0, "type": "md"}],
    })
    mcp = TestClient(mcp_app)

    # Auth enforced.
    assert mcp.post("/mcp", json={"jsonrpc": "2.0", "id": 1,
                                  "method": "tools/list"}).status_code == 401

    resp = mcp.post("/mcp", headers=auth(), json={
        "jsonrpc": "2.0", "id": 1, "method": "tools/list",
    })
    assert resp.status_code == 200
    names = [t["name"] for t in resp.json()["result"]["tools"]]
    assert "search_knowledgebase" in names
    assert "submit_validation" in names

    resp = mcp.post("/mcp", headers=auth(), json={
        "jsonrpc": "2.0", "id": 2, "method": "tools/call",
        "params": {"name": "search_knowledgebase",
                   "arguments": {"query": "london", "limit": 3}},
    })
    assert resp.status_code == 200
    result = resp.json()["result"]
    assert result["isError"] is False
    assert result["structuredContent"]["results"][0]["path"] == "test_entry.md"

    resp = mcp.post("/mcp", headers=auth(), json={
        "jsonrpc": "2.0", "id": 3, "method": "initialize", "params": {},
    })
    assert resp.json()["result"]["serverInfo"]["name"] == "quant-lab-mcp"


def _load_tool(name):
    spec = importlib.util.spec_from_file_location(name, REPO / "tools" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_export_restore_round_trip(lab, tmp_path):
    from control_plane import core
    # Seed one control-DB row so the control export is non-trivial.
    core.log_chat_usage(backend="gemini", status="backend_not_configured")

    export_ledger = _load_tool("export_ledger")
    restore_ledger = _load_tool("restore_ledger")

    export_root = tmp_path / "exports"
    rc = export_ledger.main([
        "--ledger", str(lab["ledger"]),
        "--export-dir", str(export_root),
    ])
    assert rc == 0
    snapshots = sorted(export_root.iterdir())
    assert len(snapshots) == 1
    snap = snapshots[0]
    manifest = json.loads((snap / "manifest.json").read_text())
    assert manifest["databases"]["ledger"]["tables"]["trials"]["rows"] == 1
    assert manifest["databases"]["ledger"]["tables"]["verdicts"]["rows"] == 1
    assert manifest["databases"]["control"]["tables"]["chat_usage"]["rows"] == 1

    restored = tmp_path / "restored-ledger.db"
    restored_control = tmp_path / "restored-control.db"
    rc = restore_ledger.main([
        "--snapshot", str(snap),
        "--target", str(restored),
        "--control-target", str(restored_control),
    ])
    assert rc == 0
    assert restored.is_file() and restored_control.is_file()

    # Tampered manifest must fail verification (nonzero exit).
    manifest["databases"]["ledger"]["tables"]["trials"]["rows"] = 999
    (snap / "manifest.json").write_text(json.dumps(manifest))
    rc = restore_ledger.main([
        "--snapshot", str(snap),
        "--target", str(tmp_path / "restored2.db"),
    ])
    assert rc != 0
