"""Core KYB sanctions screening orchestration, deduplication, and COMPLIANCE_AUDIT_BRIEF.md generator."""

from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple

from src.billing import (
    BillingLedger,
    EVENT_ACTOR_START,
    EVENT_ENTITY_SCREENED,
    EVENT_LIST_SYNC,
)
from src.fetcher import FetchError, SafeHttpFetcher
from src.matcher import (
    SanctionsSearchIndex,
    normalize_entity_name,
)
from src.models import (
    EntityMatch,
    EntityScreeningResult,
    RISK_ACTIONS,
    RISK_TIER_ORDER,
    SOURCE_LABELS,
    SanctionsRecord,
    ScreeningConfig,
    ScreeningRunResult,
    SourceExecutionStat,
)
from src.sources import fetch_source_records, record_matches_filters

_OFAC_CONS_CSL_CODES = frozenset(
    {"OFAC_SSI", "OFAC_CMIC", "OFAC_NSMBS", "OFAC_PLC", "OFAC_CAP"}
)


def _format_utc_iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_compliance_audit_brief(
    run_timestamp: str,
    config: ScreeningConfig,
    source_stats: Sequence[SourceExecutionStat],
    entity_results: Sequence[EntityScreeningResult],
    risk_breakdown: Dict[str, int],
    total_records_indexed: int,
    billing: Dict[str, Any],
) -> str:
    """Render an audit-ready COMPLIANCE_AUDIT_BRIEF.md report."""
    lines: List[str] = [
        "# COMPLIANCE_AUDIT_BRIEF — OFAC Sanctions & Trade Compliance KYB Report",
        "",
        f"- **Generated (UTC):** `{run_timestamp}`",
        f"- **Entities Screened:** `{len(entity_results)}` / `{len(config.entities)}` requested",
        f"- **Official Lists Synchronized:** `{', '.join(config.sources)}` (`{total_records_indexed}` KYB corporate/vessel/aircraft records indexed)",
        f"- **Allowed Entity Types:** `{', '.join(config.entity_types)}` (Strict Zero-PII B2B KYB: individuals excluded)",
        f"- **Similarity Threshold:** `{config.min_similarity * 100:.1f}%` (Jaro-Winkler + Levenshtein + Token Overlap)",
        (
            f"- **Risk Disposition Summary:** "
            f"`CRITICAL={risk_breakdown.get('CRITICAL', 0)}`, "
            f"`HIGH={risk_breakdown.get('HIGH', 0)}`, "
            f"`MEDIUM={risk_breakdown.get('MEDIUM', 0)}`, "
            f"`LOW={risk_breakdown.get('LOW', 0)}`, "
            f"`CLEAR={risk_breakdown.get('CLEAR', 0)}`"
        ),
        (
            f"- **PPE Billing Summary:** `${billing.get('total_usd', 0.0):.6f} USD` "
            f"(budget stopped: `{billing.get('budget_stopped', False)}`)"
        ),
        "",
        "## Official Source Synchronization",
        "",
        "| Source | Status | Raw Records | KYB Entities Indexed | Aliases Attached | Duration (ms) |",
        "| --- | --- | ---: | ---: | ---: | ---: |",
    ]

    for stat in source_stats:
        err_suffix = f" ({stat.error[:64]})" if stat.error else ""
        lines.append(
            f"| {stat.source_name} | {stat.status}{err_suffix} | {stat.raw_records_parsed} | "
            f"{stat.kyb_entities_indexed} | {stat.aliases_attached} | {stat.duration_ms} |"
        )

    lines.extend(["", "## Entity Screening Disposition Summary", ""])
    if not entity_results:
        lines.append("_No entities were screened (empty input or budget cap reached prior to screening)._")
        return "\n".join(lines) + "\n"

    lines.extend(
        [
            "| # | Queried Entity | Risk Tier | Action | Hits | Top Score | Top Matched List Entry | List | Match Type |",
            "| ---: | --- | --- | --- | ---: | ---: | --- | --- | --- |",
        ]
    )

    for idx, res in enumerate(entity_results, start=1):
        safe_q = res.queried_entity.replace("|", "/").strip()
        if res.matches:
            top = res.matches[0]
            safe_m = top.matched_name.replace("|", "/").strip()
            lines.append(
                f"| {idx} | {safe_q} | **{res.overall_risk_tier}** | `{res.recommended_action}` | "
                f"{res.hit_count} | {res.top_score:.2f}% | {safe_m} | `{top.list_code}` | `{top.match_type}` |"
            )
        else:
            lines.append(
                f"| {idx} | {safe_q} | CLEAR | `{res.recommended_action}` | 0 | 0.00% | — | — | `none` |"
            )

    hit_results = [r for r in entity_results if r.matches]
    lines.extend(["", "## Detailed Hit Evidence & Escalation Audit Cards", ""])
    if not hit_results:
        lines.append(
            "_All screened entities returned CLEAR against the indexed official lists at the configured similarity threshold._"
        )
    else:
        for res in hit_results:
            lines.append(
                f"### {res.queried_entity} — `{res.overall_risk_tier}` (`{res.recommended_action}`)"
            )
            for m_idx, match in enumerate(res.matches, start=1):
                progs = ", ".join(match.programs) if match.programs else "n/a"
                lines.extend(
                    [
                        f"#### Match {m_idx}: {match.matched_name} (`{match.list_code}` / ID `{match.entity_id}`)",
                        f"- **Risk Tier / Action:** `{match.risk_tier}` -> `{match.recommended_action}`",
                        (
                            f"- **Similarity Breakdown:** Composite `{match.composite_score:.2f}%` | "
                            f"Jaro-Winkler `{match.jaro_winkler_score:.4f}` | "
                            f"Levenshtein `{match.levenshtein_score:.4f}` | "
                            f"Token Overlap `{match.token_overlap_score:.4f}` | "
                            f"Match Type `{match.match_type}` (`{match.matched_on}`)"
                        ),
                        f"- **Entity Type / Country:** `{match.entity_type}` | {match.country or 'Unspecified'}",
                        f"- **Programs / Authority:** `{progs}` ({match.source_name})",
                    ]
                )
                if match.vessel_call_sign or match.vessel_flag or match.vessel_owner:
                    lines.append(
                        f"- **Vessel Details:** Call Sign `{match.vessel_call_sign or 'n/a'}` | "
                        f"Type `{match.vessel_type or 'n/a'}` | Flag `{match.vessel_flag or 'n/a'}` | "
                        f"Owner `{match.vessel_owner or 'n/a'}`"
                    )
                if match.addresses:
                    lines.append(f"- **Registered Addresses:** {'; '.join(match.addresses[:3])}")
                if match.aliases:
                    lines.append(f"- **Known Aliases (AKAs):** {', '.join(match.aliases[:6])}")
                if match.federal_register_notice or match.license_policy:
                    lines.append(
                        f"- **Trade Controls:** FR Notice `{match.federal_register_notice or 'n/a'}` | "
                        f"License Policy `{match.license_policy or 'n/a'}` | "
                        f"Requirement `{match.license_requirement or 'n/a'}`"
                    )
                if match.remarks:
                    lines.append(f"- **Remarks (PII-Scrubbed):** {match.remarks}")
                lines.append(f"- **Official Reference:** {match.official_url}")
                lines.append("")

    lines.extend(
        [
            "---",
            "## Compliance & Zero-PII Policy Notice",
            "",
            "- **Scope:** Automated point-in-time KYB screening against official free public U.S. Treasury OFAC and U.S. Department of Commerce / Trade.gov lists for corporate, vessel, and aircraft entities only.",
            "- **Zero-PII Enforcement:** Individual person records and personal attributes (DOB, POB, passport/national ID, personal email/phone) are excluded and redacted.",
            "- **Governance:** Automated fuzzy hits (`CRITICAL`, `HIGH`, `MEDIUM`, `LOW`) require human compliance / MLRO disposition prior to onboarding, shipment, or wire release. This brief is an operational screening aid and does not constitute formal legal advice.",
        ]
    )
    return "\n".join(lines).rstrip() + "\n"


class SanctionsRadarEngine:
    """Coordinates official OFAC/Trade.gov list syncing, fuzzy KYB matching, PPE billing, and reporting."""

    def __init__(
        self,
        fetcher: Optional[SafeHttpFetcher] = None,
        now_provider: Optional[Callable[[], datetime]] = None,
        charge_callback: Optional[Callable[[str, int], None]] = None,
    ) -> None:
        self._fetcher = fetcher
        self._now_provider = now_provider or (lambda: datetime.now(timezone.utc))
        self._charge_callback = charge_callback

    def run(self, config: ScreeningConfig) -> ScreeningRunResult:
        now = self._now_provider().astimezone(timezone.utc)
        run_timestamp = _format_utc_iso(now)
        fetcher = self._fetcher or SafeHttpFetcher(timeout_seconds=config.timeout_seconds)
        ledger = BillingLedger(
            max_budget_usd=config.max_budget_usd,
            charge_callback=self._charge_callback,
        )

        source_stats: List[SourceExecutionStat] = []
        risk_breakdown: Dict[str, int] = {
            "CRITICAL": 0,
            "HIGH": 0,
            "MEDIUM": 0,
            "LOW": 0,
            "CLEAR": 0,
        }

        if not ledger.charge(EVENT_ACTOR_START, 1):
            for src in config.sources:
                source_stats.append(
                    SourceExecutionStat(
                        source=src,
                        source_name=SOURCE_LABELS.get(src, src),
                        status="budget_stopped",
                        error="Budget exhausted before actor start.",
                    )
                )
            billing_dict = ledger.to_dict()
            brief = build_compliance_audit_brief(
                run_timestamp=run_timestamp,
                config=config,
                source_stats=source_stats,
                entity_results=[],
                risk_breakdown=risk_breakdown,
                total_records_indexed=0,
                billing=billing_dict,
            )
            return ScreeningRunResult(
                run_timestamp=run_timestamp,
                query_summary=self._query_summary(config),
                total_entities_requested=len(config.entities),
                total_entities_screened=0,
                total_records_indexed=0,
                total_hits=0,
                risk_breakdown=risk_breakdown,
                budget_stopped=True,
                source_stats=source_stats,
                billing=billing_dict,
                entity_results=[],
                dataset_items=[],
                markdown_brief=brief,
            )

        records_by_source: Dict[str, List[SanctionsRecord]] = {}
        ok_sources: Set[str] = set()

        for source_id in config.sources:
            t0 = time.monotonic()
            stat = SourceExecutionStat(
                source=source_id,
                source_name=SOURCE_LABELS.get(source_id, source_id),
                status="ok",
            )
            if not ledger.can_afford(EVENT_LIST_SYNC, 1):
                ledger.charge(EVENT_LIST_SYNC, 1)  # marks budget_stopped=True
                stat.status = "budget_stopped"
                stat.error = "Budget exhausted before syncing source."
                source_stats.append(stat)
                continue

            try:
                recs, raw_count, aliases_attached = fetch_source_records(
                    source_id=source_id,
                    config=config,
                    fetch_text=fetcher.get_text,
                )
                ledger.charge(EVENT_LIST_SYNC, 1)
                filtered = [r for r in recs if record_matches_filters(r, config)]
                records_by_source[source_id] = filtered
                ok_sources.add(source_id)
                stat.raw_records_parsed = raw_count
                stat.kyb_entities_indexed = len(filtered)
                stat.aliases_attached = aliases_attached
            except FetchError as exc:
                stat.status = "error"
                stat.error = str(exc)
            except Exception as exc:  # pragma: no cover - defensive fallback
                stat.status = "error"
                stat.error = f"Unexpected source parse error: {exc}"

            stat.duration_ms = int((time.monotonic() - t0) * 1000)
            source_stats.append(stat)

        # Deduplicate overlapping OFAC records inside us_trade_csl when authoritative OFAC sources succeeded.
        indexed_records: List[SanctionsRecord] = []
        for source_id in config.sources:
            recs = records_by_source.get(source_id, [])
            if source_id == "us_trade_csl":
                for r in recs:
                    if r.list_code == "OFAC_SDN" and "ofac_sdn" in ok_sources:
                        continue
                    if r.list_code in _OFAC_CONS_CSL_CODES and "ofac_cons" in ok_sources:
                        continue
                    indexed_records.append(r)
            else:
                indexed_records.extend(recs)

        search_index = SanctionsSearchIndex(indexed_records)
        entity_results: List[EntityScreeningResult] = []
        dataset_items: List[Dict[str, Any]] = []
        total_hits = 0

        for entity_name in config.entities:
            if not ledger.charge(EVENT_ENTITY_SCREENED, 1):
                break
            matches: List[EntityMatch] = search_index.search(
                queried_entity=entity_name,
                min_similarity=config.min_similarity,
                max_matches=config.max_matches_per_entity,
            )
            if matches:
                top_tier = max(
                    (m.risk_tier for m in matches),
                    key=lambda t: RISK_TIER_ORDER.get(t, 0),
                )
                top_score = max(m.composite_score for m in matches)
            else:
                top_tier = "CLEAR"
                top_score = 0.0

            risk_breakdown[top_tier] = risk_breakdown.get(top_tier, 0) + 1
            total_hits += len(matches)

            disposition = EntityScreeningResult(
                queried_entity=entity_name,
                normalized_query=normalize_entity_name(entity_name),
                overall_risk_tier=top_tier,
                recommended_action=RISK_ACTIONS[top_tier],
                hit_count=len(matches),
                top_score=round(top_score, 2),
                matches=matches,
            )
            entity_results.append(disposition)

            if matches:
                for m in matches:
                    dataset_items.append(m.to_dict())
            elif config.include_clear_in_dataset:
                dataset_items.append(disposition.to_clear_dataset_item())

        billing_dict = ledger.to_dict()
        brief = build_compliance_audit_brief(
            run_timestamp=run_timestamp,
            config=config,
            source_stats=source_stats,
            entity_results=entity_results,
            risk_breakdown=risk_breakdown,
            total_records_indexed=len(indexed_records),
            billing=billing_dict,
        )

        return ScreeningRunResult(
            run_timestamp=run_timestamp,
            query_summary=self._query_summary(config),
            total_entities_requested=len(config.entities),
            total_entities_screened=len(entity_results),
            total_records_indexed=len(indexed_records),
            total_hits=total_hits,
            risk_breakdown=risk_breakdown,
            budget_stopped=ledger.budget_stopped,
            source_stats=source_stats,
            billing=billing_dict,
            entity_results=entity_results,
            dataset_items=dataset_items,
            markdown_brief=brief,
        )

    @staticmethod
    def _query_summary(config: ScreeningConfig) -> Dict[str, Any]:
        return {
            "entities": list(config.entities),
            "sources": list(config.sources),
            "entity_types": list(config.entity_types),
            "include_aliases": config.include_aliases,
            "countries": list(config.countries),
            "programs": list(config.programs),
            "min_similarity": config.min_similarity,
            "max_matches_per_entity": config.max_matches_per_entity,
            "include_clear_in_dataset": config.include_clear_in_dataset,
            "max_budget_usd": config.max_budget_usd,
        }
