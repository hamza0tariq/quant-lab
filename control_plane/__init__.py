"""Quant Lab control plane (Phase 2).

Lean, framework-free core (``control_plane.core``) wrapped by a FastAPI
HTTP API (``control_plane.api``), a chat-router skeleton
(``control_plane.chat_router``) and an MCP JSON-RPC server
(``control_plane.mcp_server``).

Hard rules (plan §21/§30/§40/§41):
- Numbers come only from tool outputs (scorecards / ledger reads). This
  package never computes validation metrics.
- Fail-closed: missing data, missing auth config, or unknown fields are
  errors, never defaults.
- Per-track status (``status_sprint`` / ``status_harvest``) is independent;
  one track's verdict never overwrites the other's.
"""

__all__ = ["core", "api", "chat_router", "mcp_server"]
