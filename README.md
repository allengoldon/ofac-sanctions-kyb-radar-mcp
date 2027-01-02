# OFAC Sanctions & Global Trade Compliance KYB Radar MCP

[![MCP Registry](https://img.shields.io/badge/MCP_Registry-io.github.allengoldon%2Fofac--sanctions--kyb--radar--mcp-0ea5e9)](https://github.com/allengoldon/ofac-sanctions-kyb-radar-mcp) [![Glama MCP](https://img.shields.io/badge/Glama-MCP_Ready-10b981)](https://glama.ai/mcp/servers) [![Cline Install](https://img.shields.io/badge/Cline-llms--install.md-6366f1)](./llms-install.md) [![Hosted HTTP MCP](https://img.shields.io/badge/Apify_Standby-%2Fmcp_Streamable_HTTP-f59e0b)](https://mcp.apify.com/?actors=devpulse_labs/ofac-sanctions-kyb-radar-mcp) [![License: MIT](https://img.shields.io/badge/License-MIT-slate)](./LICENSE)

**Screen corporate, vessel, and aircraft entities against official US Treasury OFAC SDN, Non-SDN Consolidated, and Trade.gov BIS/ITAR lists with fuzzy matching and Zero-PII governance — zero API keys, zero scraping.**

| ☁️ Try Hosted Cloud MCP (24×7) | ⚡ Run Zero-Install via `uvx` | 📄 White-Label PDF & Commercial Kit |
| --- | --- | --- |
| [**Launch on Apify Cloud MCP →**](https://mcp.apify.com/?actors=devpulse_labs/ofac-sanctions-kyb-radar-mcp)<br>[Apify Store (`devpulse_labs`)](https://apify.com/devpulse_labs/ofac-sanctions-kyb-radar-mcp) | [**Copy `.vscode/mcp.json` & `uvx` →**](#quick-start-zero-install-uvx--ide-mcp-setup)<br>[GitHub Source](https://github.com/allengoldon/ofac-sanctions-kyb-radar-mcp) | [**Preview White-Label KYB PDF (`Cmd/Ctrl+P`) →**](https://allengoldon.github.io/previews/devsecops-compliance-dossier.html)<br>[**DevSecOps & KYB Pack ($29/$59)**](https://havsoul.gumroad.com/l/devsecops-evidence-pack) · [**US Regulatory Pack ($49/$99)**](https://havsoul.gumroad.com/l/us-regulatory-sec-federal-register-pack) |

> **All-Access Bundle & Automated CI/CD Gates:** [**DevPulse All-Access Bundle ($99 Solo / $149 Team · Save 60%+)**](https://havsoul.gumroad.com/l/devpulse-all-access-bundle) · [**US Regulatory Dossier Preview**](https://allengoldon.github.io/previews/us-regulatory-sec-federal-register-dossier.html) · [**DevPulse AI-Ready PR Gate (GitHub Marketplace)**](https://github.com/marketplace/actions/devpulse-ai-ready-pr-gate)

---

## Live Sample Output (Real Engine JSON + `COMPLIANCE_AUDIT_BRIEF.md`)

Running `ofac-sanctions-kyb-radar-mcp` screens entities against official OFAC SDN, Consolidated Non-SDN, and Trade.gov BIS/ITAR lists with Jaro-Winkler/Levenshtein fuzzy scoring and deterministic KYB escalation tiers:

```json
{
  "queried_entity": "Aerocaribbean Airlines",
  "risk_tier": "CRITICAL",
  "recommended_action": "BLOCK_AND_ESCALATE_MLRO",
  "composite_score": 97.8,
  "match_type": "fuzzy_high_confidence",
  "jaro_winkler_score": 0.98,
  "levenshtein_score": 0.96,
  "matched_name": "AEROCARIBBEAN AIRLINES",
  "list_code": "SDN",
  "entity_type": "entity",
  "programs": ["CUBA"],
  "country": "Cuba",
  "official_url": "https://sanctionslistservice.ofac.treas.gov/"
}
```

Sample `COMPLIANCE_AUDIT_BRIEF.md` Disposition Summary:

| # | Queried Entity | Risk Tier | Action | Hits | Top Score | Top Matched List Entry | List | Match Type |
| ---: | --- | --- | --- | ---: | ---: | --- | --- | --- |
| 1 | Aerocaribbean Airlines | **CRITICAL** | `BLOCK_AND_ESCALATE_MLRO` | 1 | 97.80% | AEROCARIBBEAN AIRLINES | `SDN` | `fuzzy_high_confidence` |

---

## Quick Start: Zero-Install `uvx` & IDE MCP Setup

No third-party dependencies required (Python 3.9+ standard library only).

### 1. Run Immediately via `uvx` (Zero Clone)

```bash
# Screen corporate entities against official OFAC & US Trade.gov lists
uvx --from git+https://github.com/allengoldon/ofac-sanctions-kyb-radar-mcp \
  ofac-sanctions-kyb-radar-mcp \
  --entities "Aerocaribbean Airlines,Gazprom Neft,Acme Global Logistics LLC" \
  --format markdown

# Local CLI run exporting JSON + COMPLIANCE_AUDIT_BRIEF.md
python3 -B -m src.main \
  --entities "Aerocaribean Airlines,MAR AZUL" \
  --sources "ofac_sdn,us_trade_csl" \
  --format markdown \
  --output-json ./out/kyb_screening.json \
  --output-md ./out/COMPLIANCE_AUDIT_BRIEF.md
```

### 2. Claude Code CLI (One-Command Setup — Local `uvx` or Hosted HTTP)

```bash
# Option A: Zero-clone local stdio via uvx (no API key required)
claude mcp add ofac-sanctions-kyb-radar -- uvx --from git+https://github.com/allengoldon/ofac-sanctions-kyb-radar-mcp ofac-sanctions-kyb-radar-mcp --mcp

# Option B: Direct Apify Hosted Streamable HTTP MCP (24x7 Standby)
claude mcp add --transport http ofac-sanctions-kyb-radar "https://mcp.apify.com/?actors=devpulse_labs/ofac-sanctions-kyb-radar-mcp"
```

### 3. VS Code (`.vscode/mcp.json`)

```json
{
  "servers": {
    "ofac-sanctions-kyb-radar": {
      "type": "stdio",
      "command": "uvx",
      "args": [
        "--from",
        "git+https://github.com/allengoldon/ofac-sanctions-kyb-radar-mcp",
        "ofac-sanctions-kyb-radar-mcp",
        "--mcp"
      ]
    }
  }
}
```

### 4. Claude Desktop, Cursor, Windsurf & Cline (`mcpServers`)

Paste into **`claude_desktop_config.json`** (Claude Desktop), **`.cursor/mcp.json`** (Cursor), **`~/.codeium/windsurf/mcp_config.json`** (Windsurf), or **`cline_mcp_settings.json`** (Cline — see also AI auto-install guide [`llms-install.md`](./llms-install.md)):

```json
{
  "mcpServers": {
    "ofac-sanctions-kyb-radar": {
      "command": "uvx",
      "args": [
        "--from",
        "git+https://github.com/allengoldon/ofac-sanctions-kyb-radar-mcp",
        "ofac-sanctions-kyb-radar-mcp",
        "--mcp"
      ]
    }
  }
}
```

### 5. Hosted Streamable JSON-RPC 2.0 HTTP Mode (`/mcp` & `/healthz`)

- **One-Click Cloud MCP (Apify Standby / Smithery Direct-Connect):** [`https://mcp.apify.com/?actors=devpulse_labs/ofac-sanctions-kyb-radar-mcp`](https://mcp.apify.com/?actors=devpulse_labs/ofac-sanctions-kyb-radar-mcp)
- **Apify Store Actor:** [`https://apify.com/devpulse_labs/ofac-sanctions-kyb-radar-mcp`](https://apify.com/devpulse_labs/ofac-sanctions-kyb-radar-mcp)
- **Local Self-Hosted HTTP MCP:** `python3 -B -m src.main --mcp-http --http-host 127.0.0.1 --http-port 8080`
- **Cline AI Agent Auto-Install Spec & 400×400 Marketplace Icon:** [`llms-install.md`](./llms-install.md) · [`assets/icon-400.png`](./assets/icon-400.png)
---

## Free CLI/MCP vs. Commercial White-Label Kit ($29–$59 / $99 Bundle)

| Capability | Free Open-Source CLI & MCP (MIT) | [DevSecOps & KYB Pack ($29/$59)](https://havsoul.gumroad.com/l/devsecops-evidence-pack) / [US RegTech Pack ($49/$99)](https://havsoul.gumroad.com/l/us-regulatory-sec-federal-register-pack) | [DevPulse All-Access Bundle ($99 Solo / $149 Team)](https://havsoul.gumroad.com/l/devpulse-all-access-bundle) |
| --- | :---: | :---: | :---: |
| Official OFAC SDN, Consolidated & BIS/ITAR fuzzy KYB screening | ✅ | ✅ | ✅ |
| `uvx` Stdio MCP Server + Apify Cloud MCP integration | ✅ | ✅ | ✅ |
| **White-label print/PDF KYB & Regulatory Dossiers** ([KYB Preview](https://allengoldon.github.io/previews/devsecops-compliance-dossier.html) · [RegTech Preview](https://allengoldon.github.io/previews/us-regulatory-sec-federal-register-dossier.html)) | — | ✅ | ✅ |
| **40-Question SOC 2 / Vendor KYB Bank + SEC EDGAR & Federal Register RegTech CLI** | — | ✅ | ✅ |
| **Zero-PII Audit Evidence Archive + Apify MCP Bridge Scripts** | — | ✅ | ✅ |
| **All 10+ DevSecOps, RegTech, AI FinOps, GEO/SEO & MCP Starter Kits (Save 60%+)** | — | — | ✅ |
| **Pricing Model** | Free (MIT) / Pay-Per-Event on Apify | **One-time purchase (Zero SaaS lock-in)** | **One-time purchase (All future v1.x updates)** |

---

## Key Capabilities

- **100% Official Free Public Lists (Zero API Keys, Zero Scraping):**
  - **US Treasury OFAC SDN (`ofac_sdn`):** `https://www.treasury.gov/ofac/downloads/sdn.csv` + `alt.csv` aliases.
  - **US Treasury OFAC Consolidated Non-SDN (`ofac_cons`):** `https://sanctionslistservice.ofac.treas.gov/api/PublicationPreview/exports/CONS_PRIM.CSV` + `CONS_ALT.CSV` (SSI, CMIC, CAPTA, NS-MBS, PLC).
  - **US Trade.gov Consolidated Screening List (`us_trade_csl`):** `https://data.trade.gov/downloadable_consolidated_screening_list/v1/consolidated.csv` (BIS Entity List, Denied Persons List, Unverified List, Military End User List, State Dept ITAR Debarred, Nonproliferation Sanctions).
- **Exact + Fuzzy Entity Matching (Jaro-Winkler & Levenshtein):** Unicode accent folding, corporate legal-suffix normalization (`LLC`, `Inc.`, `Ltd.`, `PJSC`, `GmbH`, `S.A.`), inverted token/trigram candidate indexing, and transparent `composite_score`, `jaro_winkler_score`, `levenshtein_score`, and `token_overlap_score` metrics.
- **KYB Risk Tiering & Escalation Actions:** `CRITICAL` (`BLOCK_AND_ESCALATE_MLRO`), `HIGH` (`HOLD_ENHANCED_DUE_DILIGENCE`), `MEDIUM` (`MANUAL_COMPLIANCE_REVIEW`), `LOW` (`LOG_AND_MONITOR`), `CLEAR` (`PROCEED_STANDARD_KYB`).
- **Strict Zero-PII Corporate/Vessel KYB Policy:** Excludes `individual` records and personal DOB/POB/citizenship metadata by default; scrubs emails, telephone numbers, and personal snippets from remarks and addresses.
- **SSRF-Hardened Networking:** Enforces HTTPS-only connections to allowlisted official `.gov` / OFAC publication hosts, blocks private/loopback/link-local/metadata IP resolutions, validates every redirect hop, and caps response sizes.

---

## Pay-Per-Event (PPE) Pricing & Input Configuration

| Event Name | Description | Unit Price (USD) |
| --- | --- | ---: |
| `apify-actor-start` | Charged once per Actor run initialization | `$0.005` |
| `sanctions-list-sync` | Charged per official sanctions/trade list source fetched and indexed | `$0.010` |
| `kyb-entity-screened` | Charged per corporate, vessel, or aircraft entity screened | `$0.004` |

Example batch run (3 official lists synced + 10 corporate entities screened): `$0.005 + 3 × $0.010 + 10 × $0.004 = $0.075`.

| Field | Type | Default | Description |
| --- | --- | --- | --- |
| `entities` | stringList | `["Aerocaribbean Airlines", "Gazprom Neft", "Acme Global Logistics LLC"]` | Corporate, vessel, or aircraft names to screen. |
| `sources` | stringList | `["ofac_sdn", "ofac_cons", "us_trade_csl"]` | Official lists to synchronize. |
| `entityTypes` | stringList | `["entity", "vessel", "aircraft"]` | Non-individual KYB entity types allowed in index. |
| `includeAliases` | boolean | `true` | Also fetch official OFAC `ALT.CSV` / `CONS_ALT.CSV` alias feeds. |
| `countries` / `programs` | stringList | `[]` | Optional country/vessel-flag or sanctions program filters (`RUSSIA-EO14024`, `CUBA`, `BIS_EL`). |
| `minSimilarityPct` | integer | `82` | Minimum composite similarity threshold (`50`–`100`%). |
| `maxMatchesPerEntity` | integer | `10` | Maximum ranked matches returned per entity (`1`–`50`). |
| `includeClearInDataset` | boolean | `true` | Emit a `CLEAR` disposition row to Dataset when an entity has zero hits. |
| `maxBudgetCents` | integer | `0` | Optional soft budget cap in USD cents (`0` inherits Apify spending limit). |

### Exposed MCP Tools & Resources

- **Tools:** `screen_entities`, `generate_compliance_audit_brief`, `list_supported_sources`
- **Resources:** `sanctions-kyb://sources`, `sanctions-kyb://pricing`
- **Output Artifacts:** Apify Dataset (`items`), Key-Value Store `OUTPUT`, Key-Value Store `COMPLIANCE_AUDIT_BRIEF.md`.

---

## Integrated DevSecOps & Vendor KYB Security Radar Matrix

Combine `ofac-sanctions-kyb-radar-mcp` with the rest of the DevPulse DevSecOps & KYB cluster for full-stack vendor, container, CVE, and perimeter due diligence:

| Tool / Pack | Focus Area | Links |
| --- | --- | --- |
| **`container-image-osv-dockerhub-radar-mcp`** | Docker Hub multi-arch tags, `:latest` digest drift, Dockerfile & SBOM OSV/KEV | [GitHub](https://github.com/allengoldon/container-image-osv-dockerhub-radar-mcp) · [Hosted MCP](https://mcp.apify.com/?actors=devpulse_labs/container-image-osv-dockerhub-radar-mcp) |
| **`cisa-kev-nvd-radar-mcp`** | CISA KEV active exploits, ransomware linkage, CVSS/SSVC & BOD SLAs | [GitHub](https://github.com/allengoldon/cisa-kev-nvd-radar-mcp) · [Hosted MCP](https://mcp.apify.com/?actors=devpulse_labs/cisa-kev-nvd-radar-mcp) |
| **`package-supply-chain-intel-mcp`** | npm & PyPI dependency OSV CVEs, bus factor, licenses & download velocity | [GitHub](https://github.com/allengoldon/package-supply-chain-intel-mcp) · [Hosted MCP](https://mcp.apify.com/?actors=devpulse_labs/package-supply-chain-intel-mcp) |
| **`domain-tls-dns-security-mcp`** | Perimeter TLS/SSL certs, SPF/DMARC/DKIM/CAA DNS & HTTP headers | [GitHub](https://github.com/allengoldon/domain-tls-dns-security-mcp) · [Hosted MCP](https://mcp.apify.com/?actors=devpulse_labs/domain-tls-dns-security-mcp) |
| **`devpulse-ai-ready-pr-gate`** | Free GitHub Action enforcing Dockerfile, OpenAPI, CSP/HSTS & SARIF gates | [GitHub Marketplace](https://github.com/marketplace/actions/devpulse-ai-ready-pr-gate) · [Source](https://github.com/allengoldon/devpulse-ai-ready-pr-gate) |
| **`DevSecOps & Vendor KYB Evidence Pack`** | Printable white-label HTML/PDF dossiers + 40-question SOC 2 / KYB pack ($29/$59) | [Live Preview](https://allengoldon.github.io/previews/devsecops-compliance-dossier.html) · [Buy on Gumroad](https://havsoul.gumroad.com/l/devsecops-evidence-pack) |

---

## Testing

```bash
python3 -B -m unittest discover -s tests -v
```

---

## Upgrade to Production Automation, White-Label Packs & 24×7 Hosted MCP

- **Vertical Toolkits:** [**DevSecOps & Vendor KYB Evidence Pack ($29 Solo / $59 Team)**](https://havsoul.gumroad.com/l/devsecops-evidence-pack) ([**Live Interactive Preview**](https://allengoldon.github.io/previews/devsecops-compliance-dossier.html) — press `Cmd/Ctrl+P` in browser to test white-label PDF export) and [**US Regulatory SEC/OFAC Pack ($49/$99)**](https://havsoul.gumroad.com/l/us-regulatory-sec-federal-register-pack) ([**RegTech Dossier Preview**](https://allengoldon.github.io/previews/us-regulatory-sec-federal-register-dossier.html)).
- **Full 10-in-1 Engineering, FinOps, GEO & DevSecOps Suite (Save 60%+):** Unlock the [**DevPulse All-Access Bundle ($99 Solo / $149 Team)**](https://havsoul.gumroad.com/l/devpulse-all-access-bundle).
- **Automated GitHub CI/CD PR Blocking Gate:** Enforce OpenAPI diffs, security headers, `llms.txt`, and SSRF checks on every PR with [**DevPulse AI-Ready PR Gate (GitHub Marketplace)**](https://github.com/marketplace/actions/devpulse-ai-ready-pr-gate) ([Source](https://github.com/allengoldon/devpulse-ai-ready-pr-gate)).
- **24×7 Hosted Cloud MCP & Apify Store:** Run zero-config scheduled jobs on [Apify Store (`devpulse_labs/ofac-sanctions-kyb-radar-mcp`)](https://apify.com/devpulse_labs/ofac-sanctions-kyb-radar-mcp) or wire Claude Desktop, Cursor, and Windsurf directly to [`https://mcp.apify.com/?actors=devpulse_labs/ofac-sanctions-kyb-radar-mcp`](https://mcp.apify.com/?actors=devpulse_labs/ofac-sanctions-kyb-radar-mcp) · [GitHub Source](https://github.com/allengoldon/ofac-sanctions-kyb-radar-mcp).
