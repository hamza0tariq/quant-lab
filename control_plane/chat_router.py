"""Chat panel agent router (plan §38, Phase 3 — live backends).

Backends: gemini / groq / openrouter. Keys come from env
(``GEMINI_API_KEY`` / ``GROQ_API_KEY`` / ``OPENROUTER_API_KEY``, VM-only,
never logged or echoed). Model per backend: ``CHAT_MODEL_<BACKEND>`` env
override, else the defaults below.

Mechanical contract (§21/§38, no exemptions):
- Every backend receives the identical Tier-0 system context (AGENTS.md,
  docs/TOOL_MAP.md, skills/_shared/quant_constants.yaml — Mateo block on
  top) plus the doctrine preamble below.
- Chat NEVER computes numbers and NEVER executes anything. It may only
  *propose* a structured JobSpec JSON; proposals are schema-checked here
  and still require the owner-approval gate (§42) at submit time.
- key missing -> ``backend_not_configured`` + usage log (graceful).
- Every call logs one chat_usage row (backend, model, tokens when the
  provider reports them, status). Key values never appear anywhere.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path

from control_plane import core

BACKEND_ENV_KEYS = {
    "gemini": "GEMINI_API_KEY",
    "groq": "GROQ_API_KEY",
    "openrouter": "OPENROUTER_API_KEY",
}

BACKEND_DEFAULT_MODELS = {
    "gemini": "gemini-2.5-flash",
    "groq": "llama-3.3-70b-versatile",
    "openrouter": "openrouter/auto",
}

TIER0_FILES = (
    "AGENTS.md",
    "docs/TOOL_MAP.md",
    "skills/_shared/quant_constants.yaml",
)

_MAX_FILE_CHARS = 12000

DOCTRINE_PREAMBLE = """You are the Quant Lab chat assistant. The lab validates trading
strategies only — it never trades. Mateo's approach is the top doctrine.

Hard rules (no exemptions):
- You never compute, estimate, or invent numbers, metrics, or verdicts.
  All numbers come from deterministic engine tool outputs only. If you
  do not have a tool output, say UNKNOWN.
- You never execute anything. To request a validation run, propose ONE
  structured JobSpec as a ```json fenced block with keys subset of:
  candidate_id, tracks (["sprint","harvest"]), target_rr, direction_mode
  (long|short|both), order_type (limit|market), limit_tif_bars (positive
  int; Mateo canonical 2-3, other values run but flag D-14b deviation),
  sibling_instruments, seed. A human owner must approve before it runs.
- Candidates require a mandatory Edge Brief (mechanism, driver class,
  verbatim provenance, expected signature, fixed-vs-tunable). Never
  invent candidate rules or parameters.
- Sprint and Harvest are independent purpose tracks with separate
  verdicts; R geometry is declared per edge, never assumed.
- Fail closed: when unsure, ask or refuse rather than guess.
"""

_JOBSPEC_KEYS = {
    "candidate_id", "tracks", "target_rr", "direction_mode", "order_type",
    "limit_tif_bars", "sibling_instruments", "seed",
}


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


def tier0_context_text(root: Path | None = None) -> str:
    """Tier-0 file contents as one system-context block (capped per file)."""
    root = root or core.repo_root()
    parts = []
    for rel in TIER0_FILES:
        path = root / rel
        if path.is_file():
            text = path.read_text(encoding="utf-8", errors="replace")
            if len(text) > _MAX_FILE_CHARS:
                text = text[:_MAX_FILE_CHARS] + "\n[...truncated for context budget...]"
            parts.append(f"===== {rel} =====\n{text}")
        else:
            parts.append(f"===== {rel} =====\n[missing]")
    return "\n\n".join(parts)


def resolve_backend(requested: str | None) -> str:
    backend = (requested or os.environ.get("CHAT_BACKEND_DEFAULT") or "gemini")
    backend = str(backend).strip().lower()
    if backend not in BACKEND_ENV_KEYS:
        raise ValueError(
            f"unknown chat backend {backend!r}; expected one of {sorted(BACKEND_ENV_KEYS)}"
        )
    return backend


def resolve_model(backend: str, requested: str | None) -> str:
    if requested:
        return str(requested)
    return os.environ.get(f"CHAT_MODEL_{backend.upper()}") or BACKEND_DEFAULT_MODELS[backend]


def backends_status() -> dict:
    """Configured booleans + models per backend. Never includes key values."""
    out = {}
    for backend, env_key in BACKEND_ENV_KEYS.items():
        out[backend] = {
            "configured": bool(os.environ.get(env_key)),
            "model": resolve_model(backend, None),
        }
    default = (os.environ.get("CHAT_BACKEND_DEFAULT") or "gemini").strip().lower()
    if default not in BACKEND_ENV_KEYS:
        default = "gemini"
    return {"backends": out, "default": default}


# --------------------------------------------------------------------------
# Provider transport (stdlib only; monkeypatchable in tests)
# --------------------------------------------------------------------------

def _post_json(url: str, payload: dict, headers: dict,
               timeout: int = 60) -> dict:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", **headers},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _call_gemini(api_key: str, model: str, system: str, message: str) -> tuple[str, dict]:
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model}:generateContent"
    )
    payload = {
        "system_instruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": message}]}],
    }
    data = _post_json(url, payload, {"x-goog-api-key": api_key})
    parts = (
        data.get("candidates", [{}])[0]
        .get("content", {})
        .get("parts", [])
    )
    text = "".join(p.get("text", "") for p in parts if isinstance(p, dict))
    usage_meta = data.get("usageMetadata") or {}
    usage = {
        "prompt_tokens": usage_meta.get("promptTokenCount"),
        "completion_tokens": usage_meta.get("candidatesTokenCount"),
    }
    return text, usage


def _call_openai_compatible(url: str, api_key: str, model: str,
                            system: str, message: str) -> tuple[str, dict]:
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": message},
        ],
    }
    data = _post_json(url, payload, {"Authorization": f"Bearer {api_key}"})
    choices = data.get("choices") or [{}]
    text = (choices[0].get("message") or {}).get("content") or ""
    raw_usage = data.get("usage") or {}
    usage = {
        "prompt_tokens": raw_usage.get("prompt_tokens"),
        "completion_tokens": raw_usage.get("completion_tokens"),
    }
    return text, usage


def _call_backend(backend: str, api_key: str, model: str,
                  system: str, message: str) -> tuple[str, dict]:
    if backend == "gemini":
        return _call_gemini(api_key, model, system, message)
    if backend == "groq":
        return _call_openai_compatible(
            "https://api.groq.com/openai/v1/chat/completions",
            api_key, model, system, message,
        )
    return _call_openai_compatible(
        "https://openrouter.ai/api/v1/chat/completions",
        api_key, model, system, message,
    )


# --------------------------------------------------------------------------
# JobSpec proposal extraction + validation (propose-only, never executes)
# --------------------------------------------------------------------------

def extract_proposed_jobspec(reply: str) -> dict | None:
    """Find a fenced ```json block that looks like a JobSpec; validate it.

    Returns the validated spec dict, or None when absent/invalid. The
    owner-approval gate (§42) still applies at submit time — a proposal
    here can never run anything by itself.
    """
    if not reply:
        return None
    for block in re.findall(r"```json\s*(.*?)```", reply, flags=re.DOTALL):
        try:
            spec = json.loads(block)
        except ValueError:
            continue
        if not isinstance(spec, dict) or "candidate_id" not in spec:
            continue
        if set(spec) - _JOBSPEC_KEYS:
            return None  # unknown fields: fail closed, do not guess
        candidate_id = spec.get("candidate_id")
        if not isinstance(candidate_id, str) or not candidate_id:
            return None
        try:
            core.get_candidate(candidate_id)
        except KeyError:
            return None
        tracks = spec.get("tracks")
        if tracks is not None and (
            not isinstance(tracks, list) or not tracks
            or any(t not in core.TRACKS for t in tracks)
        ):
            return None
        if spec.get("direction_mode") not in (None, "long", "short", "both"):
            return None
        if spec.get("order_type") not in (None, "limit", "market"):
            return None
        tif = spec.get("limit_tif_bars")
        # Testable parameter (owner ruling 2026-11-29): any positive int;
        # outside Mateo 2-3 it is flagged D-14b downstream, not rejected.
        if tif is not None and not (isinstance(tif, int) and tif >= 1):
            return None
        siblings = spec.get("sibling_instruments", [])
        if not isinstance(siblings, list) or not all(
            isinstance(s, str) for s in siblings
        ):
            return None
        return spec
    return None


# --------------------------------------------------------------------------
# Router entry point
# --------------------------------------------------------------------------

def route_chat(payload: dict) -> dict:
    """Route one chat request. Proposes JobSpecs only; never executes."""
    backend = resolve_backend(payload.get("backend"))
    model = resolve_model(backend, payload.get("model"))
    message = (payload.get("message") or "").strip()
    context = tier0_context()
    context_note = ";".join(
        f"{c['path']}:{c['sha256']}:{c['bytes']}" for c in context
    )
    api_key = os.environ.get(BACKEND_ENV_KEYS[backend])
    if not api_key:
        core.log_chat_usage(
            backend=backend, status="backend_not_configured", model=model,
            note=f"tier0={context_note}",
        )
        return {
            "status": "backend_not_configured",
            "backend": backend,
            "model": model,
            "reply": None,
            "proposed_jobspec": None,
            "tier0_context": context,
        }
    if not message:
        core.log_chat_usage(
            backend=backend, status="empty_message", model=model,
            note=f"tier0={context_note}",
        )
        return {
            "status": "empty_message",
            "backend": backend,
            "model": model,
            "reply": None,
            "proposed_jobspec": None,
            "tier0_context": context,
        }
    system = DOCTRINE_PREAMBLE + "\n\n" + tier0_context_text()
    try:
        reply, usage = _call_backend(backend, api_key, model, system, message)
    except urllib.error.HTTPError as exc:
        detail = f"provider HTTP {exc.code}"
        core.log_chat_usage(
            backend=backend, status="error", model=model,
            note=f"{detail}; tier0={context_note}",
        )
        return {
            "status": "error", "backend": backend, "model": model,
            "detail": detail, "reply": None, "proposed_jobspec": None,
            "tier0_context": context,
        }
    except Exception as exc:  # network/parse errors: report class only
        detail = f"{type(exc).__name__}: provider call failed"
        core.log_chat_usage(
            backend=backend, status="error", model=model,
            note=f"{detail}; tier0={context_note}",
        )
        return {
            "status": "error", "backend": backend, "model": model,
            "detail": detail, "reply": None, "proposed_jobspec": None,
            "tier0_context": context,
        }
    proposed = extract_proposed_jobspec(reply)
    core.log_chat_usage(
        backend=backend, status="ok", model=model,
        prompt_tokens=usage.get("prompt_tokens"),
        completion_tokens=usage.get("completion_tokens"),
        note=f"tier0={context_note}",
    )
    return {
        "status": "ok",
        "backend": backend,
        "model": model,
        "reply": reply,
        "proposed_jobspec": proposed,
        "usage": usage,
        "tier0_context": context,
    }
