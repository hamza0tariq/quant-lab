"""MCP over HTTP JSON-RPC server (Phase 2).

``POST /mcp`` with the same ``X-API-Key`` auth as the HTTP API.
Methods: ``initialize``, ``tools/list``, ``tools/call``.

Tools wrap ``control_plane.core`` functions 1:1 — no metrics are computed
here. Standalone: ``python -m control_plane.mcp_server`` serves uvicorn on
``MCP_PORT`` (default 8766), bind ``QUANT_LAB_BIND`` (default 127.0.0.1).
"""

from __future__ import annotations

import json
import os

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from control_plane import core

app = FastAPI(title="Quant Lab MCP", version="phase2")

PROTOCOL_VERSION = "2024-11-05"
SERVER_INFO = {"name": "quant-lab-mcp", "version": "phase2"}

TOOLS = [
    {
        "name": "search_knowledgebase",
        "description": "Search the knowledgebase via tools/kb_query.py (JSON results).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "limit": {"type": "integer", "default": 10},
                "type": {"type": "string", "default": "all"},
            },
            "required": ["query"],
        },
    },
    {
        "name": "get_kb_entry",
        "description": "Read one knowledgebase file by KB-relative path.",
        "inputSchema": {
            "type": "object",
            "properties": {"path": {"type": "string"}},
            "required": ["path"],
        },
    },
    {
        "name": "add_research",
        "description": "Stage-A KB capture via tools/kb_capture.py.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string"},
                "title": {"type": "string"},
                "source_type": {"type": "string"},
                "source_id": {"type": "string"},
                "url": {"type": "string"},
                "author": {"type": "string"},
                "channel": {"type": "string"},
                "tags": {"type": "array", "items": {"type": "string"}},
            },
        },
    },
    {
        "name": "list_candidates",
        "description": "List candidate strategies with per-track status.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "submit_validation",
        "description": (
            "Submit a dual-track validation job (structured JobSpec). "
            "Owner-gated (plan §42): owner_approved=true is required and "
            "must reflect an explicit owner instruction for this candidate."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "candidate_id": {"type": "string"},
                "tracks": {"type": "array", "items": {"type": "string"}},
                "target_rr": {"type": "number"},
                "direction_mode": {"type": "string"},
                "order_type": {"type": "string"},
                "limit_tif_bars": {"type": "integer"},
                "sibling_instruments": {"type": "array", "items": {"type": "string"}},
                "seed": {"type": "integer", "default": 20261027},
                "owner_approved": {"type": "boolean"},
            },
            "required": ["candidate_id", "owner_approved"],
        },
    },
    {
        "name": "get_run",
        "description": "Get a job record + run artifacts (scorecards, dossiers).",
        "inputSchema": {
            "type": "object",
            "properties": {"job_id": {"type": "string"}},
            "required": ["job_id"],
        },
    },
    {
        "name": "ledger_summary",
        "description": "Engine-ledger table counts + recent verdicts (read-only).",
        "inputSchema": {"type": "object", "properties": {}},
    },
]


def _tool_call(name: str, arguments: dict):
    if name == "search_knowledgebase":
        return core.kb_search(
            arguments["query"],
            limit=int(arguments.get("limit", 10)),
            type_filter=arguments.get("type", "all"),
        )
    if name == "get_kb_entry":
        return core.kb_get(arguments["path"])
    if name == "add_research":
        return core.kb_capture(arguments)
    if name == "list_candidates":
        return {"candidates": core.list_candidates()}
    if name == "submit_validation":
        return core.submit_validation(arguments)
    if name == "get_run":
        job_id = arguments["job_id"]
        return {"job": core.get_job(job_id),
                "artifacts": core.get_run_artifacts(job_id)}
    if name == "ledger_summary":
        return core.ledger_summary()
    raise ValueError(f"unknown tool: {name}")


def _rpc_error(req_id, code: int, message: str) -> JSONResponse:
    return JSONResponse({
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": code, "message": message},
    })


@app.middleware("http")
async def api_key_middleware(request: Request, call_next):
    expected = os.environ.get("QUANT_LAB_API_KEY")
    if not expected:
        return JSONResponse({"detail": "API key auth not configured"},
                            status_code=503)
    if request.headers.get("x-api-key") != expected:
        return JSONResponse({"detail": "missing or invalid X-API-Key"},
                            status_code=401)
    return await call_next(request)


@app.post("/mcp")
async def mcp_endpoint(request: Request):
    try:
        payload = await request.json()
    except Exception:
        return _rpc_error(None, -32700, "parse error: body must be JSON")
    req_id = payload.get("id")
    method = payload.get("method")
    params = payload.get("params") or {}

    if method == "initialize":
        return JSONResponse({
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": SERVER_INFO,
            },
        })
    if method == "tools/list":
        return JSONResponse({
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {"tools": TOOLS},
        })
    if method == "tools/call":
        name = params.get("name")
        arguments = params.get("arguments") or {}
        try:
            result = _tool_call(name, arguments)
        except KeyError as exc:
            return JSONResponse({
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": f"not found: {exc}"}],
                    "isError": True,
                },
            })
        except Exception as exc:
            return JSONResponse({
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text",
                                 "text": f"{type(exc).__name__}: {exc}"}],
                    "isError": True,
                },
            })
        return JSONResponse({
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "content": [{"type": "text",
                             "text": json.dumps(result, default=str)}],
                "structuredContent": result,
                "isError": False,
            },
        })
    return _rpc_error(req_id, -32601, f"method not found: {method}")


def main() -> None:
    import uvicorn

    host = os.environ.get("QUANT_LAB_BIND", "127.0.0.1")
    port = int(os.environ.get("MCP_PORT", "8766"))
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    main()
