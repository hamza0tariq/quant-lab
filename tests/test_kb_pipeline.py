"""Acceptance tests for the KB expansion pipeline (Workstream E).

Covers: capture -> canonical stub -> dedupe (same content_hash) -> enrich
(synthesis + strategy link, verbatim section immutable) -> record verdict
-> kb_index.json contains the entry with verdicts; plus the near-duplicate
flag and normalize body-integrity. Runs against a tmp KB via the real CLIs.
"""

import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "tools")))

import kb_common as kb

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CAPTURE = os.path.join(REPO, "tools", "kb_capture.py")
NORMALIZE = os.path.join(REPO, "tools", "kb_normalize.py")


def run_cli(script, *args):
    return subprocess.run(
        [sys.executable, script, *args], capture_output=True, text=True)


def make_kb(tmp_path):
    kb_root = tmp_path / "knowledgebase"
    (kb_root / "01_research_intake_and_sources").mkdir(parents=True)
    return kb_root


def md_files(kb_root):
    return sorted(kb_root.rglob("*.md"))


def test_capture_dedupe_enrich_verdict_index(tmp_path):
    kb_root = make_kb(tmp_path)
    idea = "London open sweep fade: fade the 08:00 GMT liquidity grab into VWAP."

    # 1. Capture -> stub with canonical frontmatter, status captured.
    proc = run_cli(CAPTURE, "--kb-root", str(kb_root), "--text", idea,
                   "--title", "London Open Sweep Fade",
                   "--source-type", "owner_idea")
    assert proc.returncode == 0, proc.stderr
    files = md_files(kb_root)
    assert len(files) == 1
    stub = files[0]
    assert "owner_ideas" in stub.parts
    fm, body = kb.load_entry(stub)
    for field in kb.CANONICAL_FIELDS:
        assert field in fm, f"missing canonical field {field}"
    assert fm["status"] == "captured"
    assert fm["source_type"] == "owner_idea"
    assert fm["id"].startswith("kb-london_open_sweep_fade-")
    assert fm["content_hash"] == kb.content_hash(body)
    assert idea in kb.get_section(body, kb.SOURCE_HEADING)
    assert kb.get_section(body, kb.SYNTHESIS_HEADING) is not None
    assert kb.get_section(body, kb.LINKS_HEADING) is not None
    entry_id = fm["id"]

    # 2. Same text again -> dedupe blocks: no second file, link returned,
    #    capture event appended to captures:.
    proc = run_cli(CAPTURE, "--kb-root", str(kb_root), "--text", idea,
                   "--title", "London Open Sweep Fade",
                   "--source-type", "owner_idea")
    assert proc.returncode == 0, proc.stderr
    assert "DUPLICATE" in proc.stdout
    assert entry_id in proc.stdout
    assert len(md_files(kb_root)) == 1
    fm, body = kb.load_entry(stub)
    assert len(fm["captures"]) == 2

    # 3. Enrich with synthesis + strategy link -> status linked,
    #    verbatim section untouched.
    verbatim_before = kb.get_section(body, kb.SOURCE_HEADING)
    synth = tmp_path / "synthesis.md"
    synth.write_text("Mechanism: stop-hunt liquidity grab, fade to VWAP.",
                     encoding="utf-8")
    proc = run_cli(CAPTURE, "--kb-root", str(kb_root), "--enrich", entry_id,
                   "--synthesis-file", str(synth),
                   "--strategy-id", "CAND_STRAT_001")
    assert proc.returncode == 0, proc.stderr
    fm, body = kb.load_entry(stub)
    assert fm["status"] == "linked"
    assert "CAND_STRAT_001" in fm["strategy_ids"]
    assert "stop-hunt" in kb.get_section(body, kb.SYNTHESIS_HEADING)
    assert kb.get_section(body, kb.SOURCE_HEADING) == verbatim_before

    # 4. Enrich must refuse to touch the verbatim section.
    bad = tmp_path / "bad.md"
    bad.write_text("## Source (verbatim)\n\nrewritten history", encoding="utf-8")
    proc = run_cli(CAPTURE, "--kb-root", str(kb_root), "--enrich", entry_id,
                   "--synthesis-file", str(bad))
    assert proc.returncode != 0
    fm, body = kb.load_entry(stub)
    assert kb.get_section(body, kb.SOURCE_HEADING) == verbatim_before

    # 5. Record verdict -> validations list + Links + status validated.
    proc = run_cli(CAPTURE, "--kb-root", str(kb_root),
                   "--record-verdict", entry_id,
                   "--candidate", "CAND_STRAT_001",
                   "--sprint", "QUALIFIED-SPRINT",
                   "--harvest", "REJECTED-HARVEST")
    assert proc.returncode == 0, proc.stderr
    fm, body = kb.load_entry(stub)
    assert fm["status"] == "validated"
    assert fm["validations"] == [{
        "candidate_id": "CAND_STRAT_001",
        "sprint": "QUALIFIED-SPRINT",
        "harvest": "REJECTED-HARVEST",
        "date": fm["validations"][0]["date"],
    }]
    assert "QUALIFIED-SPRINT" in kb.get_section(body, kb.LINKS_HEADING)
    assert kb.get_section(body, kb.SOURCE_HEADING) == verbatim_before

    # 6. Reindex -> kb_index.json contains the entry with verdicts.
    proc = run_cli(NORMALIZE, "--kb-root", str(kb_root), "--reindex")
    assert proc.returncode == 0, proc.stderr
    # graphify installed (graphifyy, Phase 1) -> real rebuild; absent -> BLOCKED, never faked
    import importlib.util
    if importlib.util.find_spec("graphify") is None:
        assert "BLOCKED" in proc.stdout
    else:
        assert "BLOCKED" not in proc.stdout
    index = json.loads((kb_root / "kb_index.json").read_text(encoding="utf-8"))
    assert index["count"] == 1
    entry = index["entries"][0]
    assert entry["id"] == entry_id
    assert entry["status"] == "validated"
    assert entry["strategy_ids"] == ["CAND_STRAT_001"]
    assert entry["validations"][0]["sprint"] == "QUALIFIED-SPRINT"
    assert entry["validations"][0]["harvest"] == "REJECTED-HARVEST"


def test_near_duplicate_flag(tmp_path):
    kb_root = make_kb(tmp_path)
    proc = run_cli(CAPTURE, "--kb-root", str(kb_root),
                   "--url", "https://example.org/paper/1",
                   "--title", "Paper One", "--source-type", "academic_paper",
                   "--source-id", "SSRN-12345")
    assert proc.returncode == 0, proc.stderr
    first = md_files(kb_root)[0]
    first_id = kb.load_entry(first)[0]["id"]

    # Same source_id, different content -> new file + possible_duplicate_of.
    proc = run_cli(CAPTURE, "--kb-root", str(kb_root),
                   "--url", "https://example.org/paper/1-revised",
                   "--title", "Paper One Revised",
                   "--source-type", "academic_paper",
                   "--source-id", "SSRN-12345")
    assert proc.returncode == 0, proc.stderr
    assert "near-duplicate" in proc.stderr
    files = md_files(kb_root)
    assert len(files) == 2
    second = [f for f in files if f != first][0]
    fm, _ = kb.load_entry(second)
    assert fm["possible_duplicate_of"] == first_id
    assert "academic_papers" in second.parts


def test_normalize_backfill_body_integrity(tmp_path):
    kb_root = make_kb(tmp_path)
    legacy = kb_root / "02_market_microstructure"
    legacy.mkdir(parents=True)
    doc = legacy / "legacy_doc.md"
    body_text = "# Legacy Doc\n\nBody stays byte-exact.\n"
    doc.write_text(
        "---\n"
        "id: QUANT-99\n"
        "title: Legacy Doc\n"
        "domain: 02_market_microstructure\n"
        "tags: [a, b]\n"
        "source_citation: \"somewhere\"\n"
        "last_updated: \"2026-10-21\"\n"
        "---\n" + body_text,
        encoding="utf-8")
    bare = legacy / "bare_doc.md"
    bare_body = "# Bare Doc\n\nNo frontmatter at all.\n"
    bare.write_text(bare_body, encoding="utf-8")

    # Dry-run: reports, writes nothing.
    proc = run_cli(NORMALIZE, "--kb-root", str(kb_root))
    assert proc.returncode == 0, proc.stderr
    assert "needing backfill: 2" in proc.stdout
    assert "body modifications: 0" in proc.stdout
    assert doc.read_text(encoding="utf-8").startswith("---\nid: QUANT-99")

    # Apply: canonical frontmatter, bodies byte-exact, legacy preserved.
    proc = run_cli(NORMALIZE, "--kb-root", str(kb_root), "--apply")
    assert proc.returncode == 0, proc.stderr
    fm, body = kb.load_entry(doc)
    assert body == body_text
    assert fm["id"] == "QUANT-99"  # legacy id preserved
    assert fm["status"] == "normalized"
    assert fm["legacy"]["source_citation"] == "somewhere"
    assert fm["legacy"]["last_updated"] == "2026-10-21"
    fm, body = kb.load_entry(bare)
    assert body == bare_body
    assert fm["title"] == "Bare Doc"
    assert fm["content_hash"] == kb.content_hash(bare_body)

    # Idempotent: second apply changes nothing.
    proc = run_cli(NORMALIZE, "--kb-root", str(kb_root), "--apply")
    assert proc.returncode == 0, proc.stderr
    assert "needing backfill: 0" in proc.stdout


def test_transcript_routing(tmp_path):
    kb_root = make_kb(tmp_path)
    transcript = tmp_path / "t.txt"
    transcript.write_text("Verbatim transcript words.", encoding="utf-8")
    proc = run_cli(CAPTURE, "--kb-root", str(kb_root),
                   "--transcript-file", str(transcript),
                   "--channel", "MatFinOg", "--title", "Video X",
                   "--source-id", "abc123XYZ")
    assert proc.returncode == 0, proc.stderr
    files = md_files(kb_root)
    assert len(files) == 1
    assert files[0].parts[-2] == "matfinog"
    assert "video_transcripts" in files[0].parts
    fm, body = kb.load_entry(files[0])
    assert fm["source_type"] == "video_transcript"
    assert fm["source_id"] == "abc123XYZ"
