"""Phase 3 tests: dashboard API surface + live chat router.

Covers: manual-review candidates in the registry, /api/overview,
dossier viewer endpoint, Basic-auth access to /api/* (dashboard JS),
chat backend status, Gemini-shaped mocked call, invalid JobSpec
proposals rejected, and the §42 owner gate at core level.
"""

import base64
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

API_KEY = "test-api-key"

CAND = """---
strategy_id: {sid}
family_id: FAM_TEST
title: {sid} title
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
edge_brief:
  mechanism: test mechanism
  driver_class: intraday_momentum
---

## 1. Economic hypothesis

Test hypothesis.
"""


@pytest.fixture()
def lab(tmp_path, monkeypatch):
    root = tmp_path / "repo"
    cand = root / "strategies" / "candidate"
    (cand / "_manual_review").mkdir(parents=True)
    (cand / "READY_001.md").write_text(CAND.format(sid="READY_001"))
    (cand / "_manual_review" / "MANUAL_001.md").write_text(
        CAND.format(sid="MANUAL_001"))
    (cand / "README.md").write_text("# not a candidate\n")
    (root / "knowledgebase").mkdir()
    (root / "knowledgebase" / "a.md").write_text("# A\n")
    (root / "knowledgebase" / "b.md").write_text("# B\n")
    (root / "docs").mkdir()
    (root / "docs" / "TOOL_MAP.md").write_text("# Tool map\n")
    (root / "skills" / "_shared").mkdir(parents=True)
    (root / "skills" / "_shared" / "quant_constants.yaml").write_text("version: test\n")
    (root / "AGENTS.md").write_text("# Agents\n")
    (root / "web_dashboard" / "frontend").mkdir(parents=True)
    (root / "web_dashboard" / "frontend" / "index.html").write_text("<html>dash</html>")

    monkeypatch.setenv("QUANT_LAB_ROOT", str(root))
    monkeypatch.setenv("QUANT_LAB_STATE_DIR", str(tmp_path / "state"))
    monkeypatch.setenv("QUANT_LAB_API_KEY", API_KEY)
    monkeypatch.setenv("QUANT_LAB_DASH_USER", "dashuser")
    monkeypatch.setenv("QUANT_LAB_DASH_PASSWORD", "dashpass")
    for var in ("GEMINI_API_KEY", "GROQ_API_KEY", "OPENROUTER_API_KEY",
                "CHAT_BACKEND_DEFAULT", "QUANT_LAB_CONTROL_DB",
                "QUANT_LAB_RESULTS_DIR", "QUANT_LAB_DATA_DIR",
                "QUANT_LAB_LEDGER_DB"):
        monkeypatch.delenv(var, raising=False)
    return {"root": root, "tmp": tmp_path}


@pytest.fixture()
def client(lab):
    from fastapi.testclient import TestClient
    from control_plane.api import app
    return TestClient(app)


def auth():
    return {"X-API-Key": API_KEY}


def basic():
    token = base64.b64encode(b"dashuser:dashpass").decode()
    return {"Authorization": f"Basic {token}"}


def test_registry_includes_manual_review(client):
    cands = client.get("/api/candidates", headers=auth()).json()["candidates"]
    by_id = {c["strategy_id"]: c for c in cands}
    assert set(by_id) == {"READY_001", "MANUAL_001"}
    assert by_id["READY_001"]["review_state"] == "ready"
    assert by_id["MANUAL_001"]["review_state"] == "manual_review"
    detail = client.get("/api/candidates/MANUAL_001", headers=auth()).json()
    assert detail["review_state"] == "manual_review"
    assert detail["frontmatter"]["edge_brief"]["mechanism"] == "test mechanism"


def test_overview_counts(client):
    body = client.get("/api/overview", headers=auth()).json()
    assert body["candidates"]["total"] == 2
    assert body["candidates"]["ready"] == 1
    assert body["candidates"]["manual_review"] == 1
    assert body["candidates"]["by_status_sprint"] == {"candidate": 2}
    assert body["kb"]["md_files"] == 2
    assert body["jobs"]["total"] == 0
    assert body["chat"]["backends"]["gemini"]["configured"] is False
    assert body["chat"]["default"] == "gemini"


def test_dashboard_no_login_and_cookie_api_access(client):
    # Owner decision: no dashboard login by default (tailnet boundary).
    resp = client.get("/")
    assert resp.status_code == 200
    # Cookie set by the dashboard authorizes same-origin /api calls.
    assert client.get("/api/candidates").status_code == 200
    # Without key or cookie -> 401; wrong key -> 401.
    client.cookies.clear()
    assert client.get("/api/candidates").status_code == 401
    assert client.get(
        "/api/candidates", headers={"X-API-Key": "wrong"}).status_code == 401
    # Machine auth unchanged.
    assert client.get("/api/candidates", headers=auth()).status_code == 200


def test_dashboard_basic_mode_reenabled(client, monkeypatch):
    monkeypatch.setenv("QUANT_LAB_DASHBOARD_AUTH", "basic")
    assert client.get("/").status_code == 401
    assert client.get("/", headers=basic()).status_code == 200
    # Basic also reaches /api in basic mode.
    assert client.get("/api/candidates", headers=basic()).status_code == 200


def test_owner_gate_at_core_level(lab):
    from control_plane import core
    with pytest.raises(ValueError, match="owner_approved"):
        core.create_job({"candidate_id": "READY_001"})
    job_id = core.create_job(
        {"candidate_id": "READY_001", "owner_approved": True})
    assert core.get_job(job_id)["status"] == "queued"


def test_dossier_endpoint(client, lab, monkeypatch):
    from control_plane import core
    monkeypatch.setattr(
        core, "run_dual_track_subprocess",
        lambda cand_file, out_dir, spec: _fake_run(out_dir),
    )
    resp = client.post("/jobs/validate", headers=auth(), json={
        "candidate_id": "READY_001", "owner_approved": True})
    assert resp.status_code == 202
    job_id = resp.json()["job_id"]
    import time
    deadline = time.time() + 10
    job = None
    while time.time() < deadline:
        job = client.get(f"/jobs/{job_id}", headers=auth()).json()
        if job["status"] in ("done", "failed"):
            break
        time.sleep(0.05)
    assert job["status"] == "done", job
    d = client.get(f"/api/runs/{job_id}/dossier", headers=auth(),
                   params={"track": "sprint"}).json()
    assert d["exists"] is True
    assert "sprint dossier" in d["content"]
    bad = client.get(f"/api/runs/{job_id}/dossier", headers=auth(),
                     params={"track": "nope"})
    assert bad.status_code == 422
    assert client.get("/api/runs/unknownjob/dossier",
                      headers=auth()).status_code == 404


def _fake_run(out_dir):
    import subprocess
    cand_out = Path(out_dir) / "READY_001"
    cand_out.mkdir(parents=True, exist_ok=True)
    for track in ("sprint", "harvest"):
        (cand_out / f"scorecard.{track}.json").write_text(json.dumps({
            "strategy_id": "READY_001", "track": track,
            f"status_{track}": "rejected", f"verdict_{track}": "REJECTED",
        }))
        (cand_out / f"dossier.{track}.md").write_text(f"# {track} dossier\n")
    (cand_out / "dual_track_summary.json").write_text(
        json.dumps({"strategy_id": "READY_001"}))
    return subprocess.CompletedProcess(args=[], returncode=0, stdout="", stderr="")


def test_chat_backends_status_and_usage(client):
    body = client.get("/api/chat/backends", headers=auth()).json()
    assert body["backends"]["groq"]["configured"] is False
    assert body["backends"]["groq"]["model"]
    client.post("/api/chat", headers=auth(),
                json={"backend": "openrouter", "message": "hi"})
    usage = client.get("/api/chat/usage", headers=auth()).json()["usage"]
    assert usage[0]["backend"] == "openrouter"
    assert usage[0]["status"] == "backend_not_configured"


def test_chat_gemini_mock_and_invalid_proposal(client, monkeypatch):
    from control_plane import chat_router
    monkeypatch.setenv("GEMINI_API_KEY", "test-key-not-real")

    def fake_post(url, payload, headers, timeout=60):
        assert "generativelanguage.googleapis.com" in url
        assert headers["x-goog-api-key"] == "test-key-not-real"
        return {
            "candidates": [{"content": {"parts": [{"text": (
                "```json\n{\"candidate_id\": \"NOPE_MISSING\"}\n```"
            )}]}}],
            "usageMetadata": {"promptTokenCount": 5, "candidatesTokenCount": 3},
        }

    monkeypatch.setattr(chat_router, "_post_json", fake_post)
    body = client.post("/api/chat", headers=auth(), json={
        "backend": "gemini", "message": "validate something"}).json()
    assert body["status"] == "ok"
    # Unknown candidate in proposal -> rejected, never surfaced as valid.
    assert body["proposed_jobspec"] is None
    assert body["usage"] == {"prompt_tokens": 5, "completion_tokens": 3}


def test_chat_provider_error_is_graceful(client, monkeypatch):
    import urllib.error
    from control_plane import chat_router
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key-not-real")

    def boom(url, payload, headers, timeout=60):
        raise urllib.error.HTTPError(url, 429, "rate limited", None, None)

    monkeypatch.setattr(chat_router, "_post_json", boom)
    body = client.post("/api/chat", headers=auth(), json={
        "backend": "openrouter", "message": "hello"}).json()
    assert body["status"] == "error"
    assert body["detail"] == "provider HTTP 429"
    assert "test-key-not-real" not in json.dumps(body)
