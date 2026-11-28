# MCP client configs — connect your agent to the VM (Phase 4)

The VM runs an MCP server (`control_plane/mcp_server.py`) over **HTTP
JSON-RPC** at `POST http://100.116.67.44:8766/mcp` (protocol `2024-11-05`;
methods `initialize`, `tools/list`, `tools/call`). It exposes 7 tools:
`search_knowledgebase`, `get_kb_entry`, `add_research`, `list_candidates`,
`submit_validation`, `get_run`, `ledger_summary` — see `docs/TOOL_MAP.md`
§3.2 for inputs. The server is reachable **only over Tailscale** (bound to
the tailnet IP, never public).

## The API key (read this first)

- Every request needs header **`X-API-Key`** equal to the VM's
  `QUANT_LAB_API_KEY`.
- The canonical value lives in the VM env file **`~/.quant-lab/env`**
  (chmod 600) — it is **never** in Git, chat, or these config files.
- Keys are **owner-issued per agent** (revocable independently). Ask the
  owner for your key, then set it in your local environment:

  ```powershell
  # Windows PowerShell
  $env:QUANT_LAB_API_KEY = "<value issued by the owner>"
  ```

  ```bash
  # Linux/macOS
  export QUANT_LAB_API_KEY="<value issued by the owner>"
  ```

- The configs below reference the **env var name only**
  (`${QUANT_LAB_API_KEY}`) — safe to commit. If the key is unset, the
  server fails closed (401/503), never open.

## Files

### `claude-code.json` — Claude Code

Copy to `.mcp.json` in the repo root (project scope) or merge into your
user MCP config. Claude Code expands `${QUANT_LAB_API_KEY}` from your
environment at launch.

```json
{
  "mcpServers": {
    "quant-lab": {
      "type": "http",
      "url": "http://100.116.67.44:8766/mcp",
      "headers": { "X-API-Key": "${QUANT_LAB_API_KEY}" }
    }
  }
}
```

Verify: start Claude Code in the repo and run `/mcp` — `quant-lab`
should list 7 tools. Then try `search_knowledgebase` with a small query.

### `antigravity.json` — Antigravity

Merge into Antigravity's MCP config (`mcp_config.json`; in the IDE:
Settings → MCP). Antigravity uses `serverUrl` for remote HTTP servers.

```json
{
  "mcpServers": {
    "quant-lab": {
      "serverUrl": "http://100.116.67.44:8766/mcp",
      "headers": { "X-API-Key": "${QUANT_LAB_API_KEY}" }
    }
  }
}
```

If your Antigravity build does not expand `${…}` in headers, set the
header value directly in the **local** config file only (never commit it)
or use the IDE's environment-variable field for the server. Verify the
server shows 7 tools, then run a `search_knowledgebase` call.

### `gemini-cli.json` — Gemini CLI

Merge into `~/.gemini/settings.json`. Gemini CLI uses `httpUrl` for
streamable-HTTP servers and expands env vars in header values.

```json
{
  "mcpServers": {
    "quant-lab": {
      "httpUrl": "http://100.116.67.44:8766/mcp",
      "headers": { "X-API-Key": "${QUANT_LAB_API_KEY}" }
    }
  }
}
```

Verify: `gemini mcp list` (or `/mcp` in the CLI) should show `quant-lab`
connected with 7 tools.

## Troubleshooting

| Symptom | Likely cause |
|---|---|
| Connection refused / timeout | Not on the tailnet (start Tailscale), or the VM service is down (`quantlab-mcp.service`). Check `curl http://100.116.67.44:8765/health` first. |
| `401 missing or invalid X-API-Key` | `QUANT_LAB_API_KEY` unset in the agent's environment, or a stale/revoked key. Re-export and restart the agent. |
| `503 API key auth not configured` | VM env missing `QUANT_LAB_API_KEY` — owner action on the VM (`~/.quant-lab/env`), then restart `quantlab-mcp`. |
| Tools list empty | Wrong URL — must be exactly `http://100.116.67.44:8766/mcp` (note the `/mcp` path and port 8766, not 8765). |

## Rules that apply over MCP

- **Owner gate (§42):** `submit_validation` requires
  `owner_approved=true`, which must reflect an explicit owner instruction
  for that candidate. Never set it on your own initiative.
- Numbers come only from tool outputs; MCP wrappers compute nothing.
- Full setup: `docs/SETUP_DESKTOP.md`. Tool reference: `docs/TOOL_MAP.md`.
