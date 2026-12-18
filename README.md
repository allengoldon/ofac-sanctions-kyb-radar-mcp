# OFAC Sanctions & Trade Compliance KYB Radar MCP

[![Indexed on TensorBlock MCP Index](https://mcp-index.tensorblock.co/v1/servers/github-allengoldon-ofac-sanctions-kyb-radar-mcp-d3b141ff/badge.svg)](https://www.tensorblock.co/mcp/servers/github-allengoldon-ofac-sanctions-kyb-radar-mcp-d3b141ff)

Screen corporate, vessel, and aircraft entities against official **U.S. Treasury OFAC** and **U.S. Department of Commerce / Trade.gov** sanctions and export-control lists from a single Apify Actor, standalone Python CLI, or **Model Context Protocol (MCP)** stdio server.

> **Run 24×7 Hosted or Upgrade Your Workflow:**
> - **Run Hosted on Apify Store / Cloud MCP:** [Apify Store (`devpulse_labs/ofac-sanctions-kyb-radar-mcp`)](https://apify.com/devpulse_labs/ofac-sanctions-kyb-radar-mcp) · [One-Click Hosted MCP (`mcp.apify.com`)](https://mcp.apify.com/?actors=devpulse_labs/ofac-sanctions-kyb-radar-mcp) · [GitHub Source](https://github.com/allengoldon/ofac-sanctions-kyb-radar-mcp)
> - **Need Audit-Ready White-Label HTML/PDF KYB & Regulatory Dossiers?** → [**DevSecOps & Vendor KYB Pack ($29/$59)**](https://havsoul.gumroad.com/l/devsecops-evidence-pack) ([Preview](https://allengoldon.github.io/previews/devsecops-compliance-dossier.html)) · [**US Regulatory SEC/OFAC Pack ($49/$99)**](https://havsoul.gumroad.com/l/us-regulatory-sec-federal-register-pack) ([Preview](https://allengoldon.github.io/previews/us-regulatory-sec-federal-register-dossier.html))
> - **Get All 10+ Engineering, GEO, DevSecOps & MCP Kits (Save 60%+):** → [**DevPulse All-Access Bundle ($99 Solo / $149 Team)**](https://havsoul.gumroad.com/l/devpulse-all-access-bundle)
> - **Enforce Automated GitHub CI/CD PR Blocking Gates:** → [**DevPulse AI-Ready PR Gate (GitHub Marketplace)**](https://github.com/marketplace/actions/devpulse-ai-ready-pr-gate)

Designed for B2B Know-Your-Business (KYB), trade compliance, maritime/logistics screening, fintech onboarding, and AI agent workflows that require deterministic fuzzy matching, audit-grade risk tiering, and strict Zero-PII corporate-only governance.

---

## Live Sample Output (Real Engine JSON + `COMPLIANCE_AUDIT_BRIEF.md`)

Running `ofac-sanctions-kyb-radar-mcp` screens entities against official OFAC SDN, Consolidated Non-SDN, and Trade.gov BIS/ITAR lists with fuzzy matching and KYB escalation tiers:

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

## Key Capabilities

- **100% Official Free Public Lists (Zero API Keys, Zero Scraping):**
  - **US Treasury OFAC SDN (`ofac_sdn`):** `https://www.treasury.gov/ofac/downloads/sdn.csv` + `alt.csv` aliases.
  - **US Treasury OFAC Consolidated Non-SDN (`ofac_cons`):** `https://sanctionslistservice.ofac.treas.gov/api/PublicationPreview/exports/CONS_PRIM.CSV` + `CONS_ALT.CSV` (SSI, CMIC, CAPTA, NS-MBS, PLC).
  - **US Trade.gov Consolidated Screening List (`us_trade_csl`):** `https://data.trade.gov/downloadable_consolidated_screening_list/v1/consolidated.csv` (BIS Entity List, Denied Persons List, Unverified List, Military End User List, State Dept ITAR Debarred, Nonproliferation Sanctions).
- **Exact + Fuzzy Entity Matching (Jaro-Winkler & Levenshtein):**
  - Unicode accent folding, corporate legal-suffix normalization (`LLC`, `Inc.`, `Ltd.`, `PJSC`, `GmbH`, `S.A.`, etc.), inverted token/trigram candidate indexing, and transparent `composite_score`, `jaro_winkler_score`, `levenshtein_score`, and `token_overlap_score` metrics.
- **KYB Risk Tiering & Escalation Actions:**
  - `CRITICAL` (`BLOCK_AND_ESCALATE_MLRO`), `HIGH` (`HOLD_ENHANCED_DUE_DILIGENCE`), `MEDIUM` (`MANUAL_COMPLIANCE_REVIEW`), `LOW` (`LOG_AND_MONITOR`), `CLEAR` (`PROCEED_STANDARD_KYB`).
- **Audit-Ready `COMPLIANCE_AUDIT_BRIEF.md`:**
  - Generates a structured Markdown compliance audit report alongside Apify Dataset items and `OUTPUT` JSON summary.
- **Strict Zero-PII Corporate/Vessel KYB Policy:**
  - Excludes `individual` records and rows with personal DOB/POB/citizenship metadata by default; scrubs emails, telephone numbers, and DOB/POB/passport snippets from remarks and addresses.
- **SSRF-Hardened Networking:**
  - Enforces HTTPS-only connections to allowlisted official `.gov` / official OFAC S3 publication hosts, blocks private/loopback/link-local/metadata IP resolutions, validates every HTTP redirect destination, and caps response sizes.
- **Exact Micro-USD PPE Ledger:**
  - Supports Apify Pay-Per-Event (PPE) billing with `math.isfinite()` protection for Unlimited platform runs and graceful soft-stopping under finite budget caps.

---

## Pay-Per-Event (PPE) Pricing

| Event Name | Description | Unit Price (USD) |
| --- | --- | ---: |
| `apify-actor-start` | Charged once per Actor run initialization | `$0.005` |
| `sanctions-list-sync` | Charged per official sanctions/trade list source fetched and indexed | `$0.010` |
| `kyb-entity-screened` | Charged per corporate, vessel, or aircraft entity screened | `$0.004` |

Example batch run (3 official lists synced + 10 corporate entities screened): `$0.005 + 3 × $0.010 + 10 × $0.004 = $0.075`.

---

## Input Configuration

| Field | Type | Default | Description |
| --- | --- | --- | --- |
| `entities` | stringList | `["Aerocaribbean Airlines", "Gazprom Neft", "Acme Global Logistics LLC"]` | Corporate, vessel, or aircraft names to screen. |
| `sources` | stringList | `["ofac_sdn", "ofac_cons", "us_trade_csl"]` | Official lists to synchronize (`ofac_sdn`, `ofac_cons`, `us_trade_csl`). |
| `entityTypes` | stringList | `["entity", "vessel", "aircraft"]` | Non-individual KYB entity types allowed in index (`entity`, `vessel`, `aircraft`). |
| `includeAliases` | boolean | `true` | Also fetch official OFAC `ALT.CSV` / `CONS_ALT.CSV` alias feeds. |
| `countries` | stringList | `[]` | Optional country or vessel-flag filter (e.g., `Russia`, `Cuba`, `Iran`). |
| `programs` | stringList | `[]` | Optional sanctions program filter (e.g., `RUSSIA-EO14024`, `CUBA`, `BIS_EL`). |
| `minSimilarityPct` | integer | `82` | Minimum composite similarity threshold (`50`–`100`%). |
| `maxMatchesPerEntity` | integer | `10` | Maximum ranked matches returned per entity (`1`–`50`). |
| `includeClearInDataset` | boolean | `true` | Emit a `CLEAR` disposition row to Dataset when an entity has zero hits. |
| `maxBudgetCents` | integer | `0` | Optional soft budget cap in USD cents (`0` inherits Apify spending limit). |

---

## Output Artifacts

1. **Dataset (`items`):** Ranked KYB hit records (and optional `CLEAR` disposition items) with `queried_entity`, `risk_tier`, `recommended_action`, `composite_score`, `match_type`, `jaro_winkler_score`, `levenshtein_score`, `matched_name`, `matched_on`, `list_code`, `source_name`, `entity_id`, `entity_type`, `programs`, `country`, vessel fields, and `official_url`.
2. **Key-Value Store `OUTPUT`:** Full JSON screening summary with per-source sync telemetry, `risk_breakdown`, exact micro-USD `billing` breakdown, and `entity_results`.
3. **Key-Value Store `COMPLIANCE_AUDIT_BRIEF.md`:** Executive Markdown KYB compliance audit brief with source coverage table, entity disposition matrix, and detailed hit evidence cards.

---

## Local CLI Usage

No third-party dependencies are required for local CLI or MCP mode (Python 3.9+ standard library only).

```bash
# Screen entities against live official OFAC & US Trade.gov lists (JSON output)
python3 -B -m src.main \
  --entities "Aerocaribbean Airlines,Gazprom Neft,Acme Global Logistics LLC" \
  --min-similarity 0.82

# Generate COMPLIANCE_AUDIT_BRIEF.md and JSON audit report
python3 -B -m src.main \
  --entities "Aerocaribean Airlines,MAR AZUL" \
  --sources "ofac_sdn,us_trade_csl" \
  --format markdown \
  --output-json ./out/kyb_screening.json \
  --output-md ./out/COMPLIANCE_AUDIT_BRIEF.md
```

---

## MCP Server Integration (JSON-RPC 2.0 over stdio)

Start the MCP server directly:

```bash
python3 -B -m src.main --mcp
```

Example MCP client configuration (Claude Desktop / Cursor / Windsurf):

```json
{
  "mcpServers": {
    "ofac-sanctions-kyb-radar": {
      "command": "python3",
      "args": ["-B", "-m", "src.main", "--mcp"],
      "cwd": "/path/to/ofac-sanctions-kyb-radar-mcp"
    }
  }
}
```

### Exposed MCP Tools

- `screen_entities`: Screens corporate/vessel/aircraft entities against live official OFAC & US Trade.gov lists and returns risk-tiered JSON + PPE telemetry.
- `generate_compliance_audit_brief`: Screens entities and generates an audit-ready `COMPLIANCE_AUDIT_BRIEF.md` report.
- `list_supported_sources`: Returns official endpoint metadata, coverage, and Zero-PII KYB policy.

### Exposed MCP Resources

- `sanctions-kyb://sources`: JSON catalog of supported official sanctions & trade lists.
- `sanctions-kyb://pricing`: JSON Pay-Per-Event pricing schedule.

---

## Testing

```bash
python3 -B -m unittest discover -s tests -v
```

---

## Upgrade to Production Automation, White-Label Packs & 24×7 Hosted MCP

- **Vertical Toolkit:** [**DevSecOps & Vendor KYB Evidence Pack ($29 Solo / $59 Team)**](https://havsoul.gumroad.com/l/devsecops-evidence-pack) — Includes printable White-Label HTML/PDF compliance reports ([**Live Interactive Preview**](https://allengoldon.github.io/previews/devsecops-compliance-dossier.html) — press `Cmd/Ctrl+P` in browser to test white-label PDF export), a 40-question SOC 2 / vendor KYB answer bank, and Apify MCP bridge scripts.
- **Full 10-in-1 Engineering, FinOps, GEO & DevSecOps Suite (Save 60%+):** Unlock the [**DevPulse All-Access Bundle ($99 Solo / $149 Team)**](https://havsoul.gumroad.com/l/devpulse-all-access-bundle).
- **Automated GitHub CI/CD PR Blocking Gate:** Enforce OpenAPI diffs, security headers, `llms.txt`, and SSRF checks on every PR with [**DevPulse AI-Ready PR Gate (GitHub Marketplace)**](https://github.com/marketplace/actions/devpulse-ai-ready-pr-gate).
- **24×7 Hosted Cloud MCP & Apify Store:** Run zero-config scheduled jobs on [Apify Store (`devpulse_labs/ofac-sanctions-kyb-radar-mcp`)](https://apify.com/devpulse_labs/ofac-sanctions-kyb-radar-mcp) or wire Claude Desktop, Cursor, and Windsurf directly to [`https://mcp.apify.com/?actors=devpulse_labs/ofac-sanctions-kyb-radar-mcp`](https://mcp.apify.com/?actors=devpulse_labs/ofac-sanctions-kyb-radar-mcp) · [GitHub Source](https://github.com/allengoldon/ofac-sanctions-kyb-radar-mcp).
