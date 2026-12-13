# OFAC Sanctions & Trade Compliance KYB Radar MCP

**Quick Try (Zero-Clone):** `uvx --from git+https://github.com/allengoldon/ofac-sanctions-kyb-radar-mcp ofac-sanctions-kyb-radar-mcp --mcp` *(run `--help` for CLI flags, or `pip install git+https://github.com/allengoldon/ofac-sanctions-kyb-radar-mcp`)*

Screen corporate, vessel, and aircraft entities against official **U.S. Treasury OFAC** and **U.S. Department of Commerce / Trade.gov** sanctions and export-control lists from a single Apify Actor, standalone Python CLI, or **Model Context Protocol (MCP)** stdio server.

Designed for B2B Know-Your-Business (KYB), trade compliance, maritime/logistics screening, fintech onboarding, and AI agent workflows that require deterministic fuzzy matching, audit-grade risk tiering, and strict Zero-PII corporate-only governance.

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

## Hosted Cloud MCP & Companion DevPulse Labs Tools

- **Run Hosted on Apify Store:** [Apify Actor (`devpulse_labs/ofac-sanctions-kyb-radar-mcp`)](https://apify.com/devpulse_labs/ofac-sanctions-kyb-radar-mcp) — Pay-Per-Event pricing with a free tier.
- **One-Click Hosted MCP Endpoint:** [`https://mcp.apify.com/?actors=devpulse_labs/ofac-sanctions-kyb-radar-mcp`](https://mcp.apify.com/?actors=devpulse_labs/ofac-sanctions-kyb-radar-mcp) *(connect Claude Desktop, Cursor, or Windsurf using your Apify API token via `@apify/actors-mcp-server`).*
- **Build Your Own Hardened MCP Servers:** [**MCP Server & AI Agent Guardrail Production Starter Kit (`$29` Starter / `$49` Pro)**](https://havsoul.gumroad.com/l/mcp-production-starter-kit) — 5 Python stdlib & TypeScript ESM `stdio` + Streamable HTTP templates with SSRF DNS-pinning, token-bucket rate limiting, prompt-injection quarantine, and micro-USD budget circuit breakers.
- **Clip Web Tables & Technical Docs Offline:** [**Web Table & Docs Clipper Pro (`$19` Personal / `$49` Team)**](https://havsoul.gumroad.com/l/web-table-docs-clipper-pro) — 100% client-side Chrome extension (`connect-src 'none'`) exporting HTML tables (`colspan`/`rowspan`) & docs to GFM Markdown, deduplicated JSON, and Excel-safe UTF-8 CSV.
- **Audit Websites for AI Search (GEO/SEO):** [**AI Search GEO/SEO Agency Delivery Kit (`$29` Solo / `$59` Agency)**](https://havsoul.gumroad.com/l/ai-geo-audit-agency-kit) + free browser [**DevPulse GEO Tools (`llms.txt`, 14 AI Bots `robots.txt` & JSON-LD)**](https://allengoldon.github.io/llms-txt-geo-tools/).
- **Save 60%+ With the Flagship Bundle:** [**DevPulse All-Access Bundle (`$99` Solo / `$149` Agency Unlimited)**](https://havsoul.gumroad.com/l/devpulse-all-access-bundle) **(`LIVE!`)** — flagship B2B engineering kits + Unified Audit Runner + All-18 Live Apify MCP Enterprise Bridge.
- **Full Ecosystem Hub:** Explore all 24 MCP servers (18 live on Apify), 13 live Gumroad packs, 16 zero-upload browser suites, 2 live Chrome Web Store extensions, and 1 GitHub Action at [github.com/allengoldon](https://github.com/allengoldon).
