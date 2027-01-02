# AI Agent Installation Guide (`llms-install.md`) — `ofac-sanctions-kyb-radar-mcp`

> **Machine-readable setup specification for Cline, Claude Code, Cursor, Windsurf, VS Code, and autonomous MCP clients.**

## Server Identity
- **Name:** `OFAC Sanctions & Global Trade Compliance KYB Radar MCP`
- **Official MCP Registry ID:** `io.github.allengoldon/ofac-sanctions-kyb-radar-mcp`
- **Repository:** `https://github.com/allengoldon/ofac-sanctions-kyb-radar-mcp`
- **Hosted Streamable HTTP MCP Endpoint (Apify Standby):** `https://mcp.apify.com/?actors=devpulse_labs/ofac-sanctions-kyb-radar-mcp`
- **Icon (400x400 PNG):** `./assets/icon-400.png`
- **License:** MIT
- **Runtime Requirements:** Python `>=3.9` (zero third-party runtime dependencies for local CLI / stdio / HTTP MCP)
- **Required API Keys / Secrets:** **None** for local `uvx` mode. For Hosted Apify Cloud MCP mode, pass `Authorization: Bearer <APIFY_TOKEN>`.
- **Exposed MCP Tools:** `screen_entities, generate_compliance_audit_brief, list_sanctions_sources`

---

## Option A — Recommended Zero-Clone Local Stdio (`uvx`, No API Key Required)

### 1. Cline (`cline_mcp_settings.json`) / Claude Desktop (`claude_desktop_config.json`) / Cursor (`.cursor/mcp.json`) / Windsurf (`~/.codeium/windsurf/mcp_config.json`)
Add the following entry under `"mcpServers"`:

```json
{
  "mcpServers": {
    "ofac-sanctions-kyb-radar": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/allengoldon/ofac-sanctions-kyb-radar-mcp", "ofac-sanctions-kyb-radar-mcp", "--mcp"],
      "disabled": false,
      "autoApprove": []
    }
  }
}
```

### 2. Claude Code CLI (One-Line Install)
```bash
claude mcp add ofac-sanctions-kyb-radar -- uvx --from git+https://github.com/allengoldon/ofac-sanctions-kyb-radar-mcp ofac-sanctions-kyb-radar-mcp --mcp
```

### 3. VS Code (`.vscode/mcp.json`)
```json
{
  "servers": {
    "ofac-sanctions-kyb-radar": {
      "type": "stdio",
      "command": "uvx",
      "args": ["--from", "git+https://github.com/allengoldon/ofac-sanctions-kyb-radar-mcp", "ofac-sanctions-kyb-radar-mcp", "--mcp"]
    }
  }
}
```

---

## Option B — Hosted Streamable HTTP MCP (Apify Cloud Standby, Zero Local Python)

- **Endpoint:** `https://mcp.apify.com/?actors=devpulse_labs/ofac-sanctions-kyb-radar-mcp`
- **Transport:** `streamable-http`
- **Header:** `Authorization: Bearer <APIFY_TOKEN>` (obtain a free Apify token at `https://console.apify.com/settings/integrations`)

```bash
claude mcp add --transport http ofac-sanctions-kyb-radar "https://mcp.apify.com/?actors=devpulse_labs/ofac-sanctions-kyb-radar-mcp"
```

### Local Self-Hosted Streamable HTTP Server (`/mcp` & `/healthz`)
```bash
uvx --from git+https://github.com/allengoldon/ofac-sanctions-kyb-radar-mcp ofac-sanctions-kyb-radar-mcp --mcp-http --http-host 127.0.0.1 --http-port 8080
```

---

## Verification Command (Read-Only Smoke Check)
```bash
uvx --from git+https://github.com/allengoldon/ofac-sanctions-kyb-radar-mcp ofac-sanctions-kyb-radar-mcp --entities 'Aerocaribbean Airlines' --sources ofac_sdn --max-matches-per-entity 2 --format json
```

## Commercial White-Label Reports & Production Kits
- **Vertical Kit:** [DevSecOps & KYB Pack ($29/$59)](https://havsoul.gumroad.com/l/devsecops-evidence-pack)
- **All-Access Bundle ($99 Solo / $149 Team):** https://havsoul.gumroad.com/l/devpulse-all-access-bundle
