"""Tests for tools/kb_query.py — stdlib-only KB query CLI (audit part5 §6.6).

Builds a tiny fixture knowledgebase in tmp_path: two markdown docs (one
with YAML frontmatter title, one with only an H1), one transcript .txt,
and a graphify-style graph.json with nodes + links. No network, no
third-party imports beyond pytest itself.
"""
import importlib.util
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "kb_query", REPO / "tools" / "kb_query.py")
kb_query = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(kb_query)


@pytest.fixture()
def kb(tmp_path):
    kb_dir = tmp_path / "knowledgebase"
    (kb_dir / "09_methods").mkdir(parents=True)
    (kb_dir / "01_intake" / "video_transcripts" / "chan").mkdir(parents=True)
    (kb_dir / "graphify-out").mkdir(parents=True)

    (kb_dir / "09_methods" / "walk_forward.md").write_text(
        "---\n"
        "title: Walk-Forward Optimization Math\n"
        "tags: [wfo]\n"
        "---\n"
        "# Walk-Forward Optimization Math\n\n"
        "## Anchored vs rolling windows\n\n"
        "Walk-forward optimization splits history into folds. "
        "The london open sweep is unrelated here.\n"
    )
    (kb_dir / "01_intake" / "london_notes.md").write_text(
        "# Session Notes\n\n"
        "The london open sweep fades the first expansion. "
        "A sweep of the asian range high often reverses.\n"
    )
    (kb_dir / "01_intake" / "video_transcripts" / "chan" / "vid1.txt").write_text(
        "welcome back today we talk about the london open sweep\n"
        "and how the sweep traps breakout traders every morning\n"
    )
    graph = {
        "directed": False,
        "multigraph": False,
        "graph": {"schema_version": 1, "graphify_version": "0.9.95"},
        "nodes": [
            {"id": "n1", "label": "London Open Sweep Fade",
             "source_file": "01_intake/london_notes.md",
             "source_location": "L3", "node_kind": "heading",
             "community_name": "Session Drifts"},
            {"id": "n2", "label": "Walk-Forward Optimization Math",
             "source_file": "09_methods/walk_forward.md",
             "source_location": "L5", "node_kind": "page",
             "community_name": "Methods"},
        ],
        "links": [
            {"source": "n1", "target": "n2", "relation": "contains"},
        ],
        "hyperedges": [],
    }
    (kb_dir / "graphify-out" / "graph.json").write_text(json.dumps(graph))
    return kb_dir


def run(kb_dir, query, **kw):
    return kb_query.search(kb_dir, kb_dir / "graphify-out" / "graph.json",
                           query, **kw)


def test_contract_shape(kb):
    out = run(kb, "london open sweep")
    assert out["query"] == "london open sweep"
    assert isinstance(out["results"], list) and out["results"]
    for r in out["results"]:
        assert set(r) == {"title", "path", "locator", "snippet", "score",
                          "type"}
        assert r["type"] in ("md", "transcript", "graph")
        assert len(r["snippet"]) <= 300
        assert isinstance(r["score"], float) and r["score"] > 0


def test_all_three_source_types_found(kb):
    out = run(kb, "london open sweep", limit=50)
    types = {r["type"] for r in out["results"]}
    assert types == {"md", "transcript", "graph"}


def test_title_boost_ranks_title_match_first(kb):
    # "walk-forward" hits the frontmatter title of walk_forward.md (x3)
    # and only the graph node label; the md doc must outrank body-only hits.
    out = run(kb, "walk-forward optimization", type_filter="md")
    assert out["results"][0]["path"] == "09_methods/walk_forward.md"
    assert out["results"][0]["title"] == "Walk-Forward Optimization Math"


def test_frontmatter_title_used(kb):
    out = run(kb, "anchored", type_filter="md")
    assert out["results"][0]["title"] == "Walk-Forward Optimization Math"
    assert "heading:" in out["results"][0]["locator"]


def test_type_filter(kb):
    out = run(kb, "sweep", type_filter="transcript")
    assert out["results"]
    assert all(r["type"] == "transcript" for r in out["results"])
    assert out["results"][0]["locator"].startswith("line ")


def test_limit(kb):
    out = run(kb, "sweep", limit=1)
    assert len(out["results"]) == 1


def test_deterministic(kb):
    a = run(kb, "london sweep", limit=50)
    b = run(kb, "london sweep", limit=50)
    assert a == b
    scores = [r["score"] for r in a["results"]]
    assert scores == sorted(scores, reverse=True)


def test_graph_node_locator(kb):
    out = run(kb, "london open sweep fade", type_filter="graph")
    node_hits = [r for r in out["results"] if r["locator"] == "L3"]
    assert node_hits and node_hits[0]["title"] == "London Open Sweep Fade"


def test_missing_graph_file_is_not_fatal(kb):
    out = kb_query.search(kb, kb / "nope" / "graph.json", "sweep",
                          type_filter="graph")
    assert out["results"] == []


def test_no_match_returns_empty(kb):
    out = run(kb, "zzzznomatchterm")
    assert out["results"] == []


def test_cli_json_output(kb, capsys):
    rc = kb_query.main(["--query", "sweep", "--kb-dir", str(kb),
                        "--limit", "5"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["query"] == "sweep"
    assert payload["results"]


def test_stdlib_only_imports():
    src = (REPO / "tools" / "kb_query.py").read_text()
    for banned in ("import yaml", "import pandas", "import numpy",
                   "import requests", "import graphify"):
        assert banned not in src
