"""Chat-router skeleton (plan §38, Phase 2).

Backends: gemini / groq / openrouter, keys from env
(``GEMINI_API_KEY`` / ``GROQ_API_KEY`` / ``OPENROUTER_API_KEY``, VM-only).

Phase 2 behaviour (deliberately no live calls):
- key missing  -> ``{"status": "backend_not_configured", ...}`` + usage log
- key present  -> ``{"status": "router_skeleton", ...}`` + usage log
  (tokens null; live calls land in Phase 3)

Every backend receives the identical Tier-0 context; the response carries
each file's sha256 + byte size so parity is auditable. Chat may only
*propose* a JobSpec JSON — it never executes anything.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

from control_plane import core

BACKEND_ENV_KEYS = {
    "gemini": "GEMINI_API_KEY",
    "groq": "GROQ_API_KEY",
    "openrouter": "OPENROUTER_API_KEY",
}

TIER0_FILES = (
    "AGENTS.md",
    "docs/TOOL_MAP.md",
    "skills/_shared/quant_constants.yaml",
)


def tier0_context(root: Path | None = None) -> list[dict]:
    """Tier-0 context manifest: path + sha256 + byte size per file."""
    root = root or core.repo_root()
    out = []
    for rel in TIER0_FILES:
        path = root / rel
        if path.is_file():
            data = path.read_bytes()
            out.append({
                "path": rel,
                "sha256": hashlib.sha256(data).hexdigest(),
                "bytes": len(data),
            })
        else:
            out.append({"path": rel, "sha256": None, "bytes": None,
                        "note": "missing"})
    return out


def resolve_backend(requested: str | None) -> str:
    backend = (requested or os.environ.get("CHAT_BACKEND_DEFAULT") or "gemini")
    backend = str(backend).strip().lower()
    if backend not in BACKEND_ENV_KEYS:
        raise ValueError(
            f"unknown chat backend {backend!r}; expected one of {sorted(BACKEND_ENV_KEYS)}"
        )
    return backend


def route_chat(payload: dict) -> dict:
    """Route one chat request through the Phase-2 skeleton. Never executes."""
    backend = resolve_backend(payload.get("backend"))
    context = tier0_context()
    context_note = ";".join(
        f"{c['path']}:{c['sha256']}:{c['bytes']}" for c in context
    )
    key_present = bool(os.environ.get(BACKEND_ENV_KEYS[backend]))
    if not key_present:
        core.log_chat_usage(
            backend=backend,
            status="backend_not_configured",
            model=payload.get("model"),
            note=f"tier0={context_note}",
        )
        return {
            "status": "backend_not_configured",
            "backend": backend,
            "tier0_context": context,
            "proposed_jobspec": None,
        }
    core.log_chat_usage(
        backend=backend,
        status="router_skeleton",
        model=payload.get("model"),
        prompt_tokens=None,
        completion_tokens=None,
        note=f"tier0={context_note}",
    )
    return {
        "status": "router_skeleton",
        "note": "live calls land Phase 3",
        "backend": backend,
        "tier0_context": context,
        "proposed_jobspec": None,
    }
