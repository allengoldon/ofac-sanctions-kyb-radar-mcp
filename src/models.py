"""Data models and input normalization for OFAC Sanctions & Trade Compliance KYB Radar."""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, Iterable, List, Mapping, Optional, Tuple

SUPPORTED_SOURCES: Tuple[str, ...] = ("ofac_sdn", "ofac_cons", "us_trade_csl")
SUPPORTED_ENTITY_TYPES: Tuple[str, ...] = ("entity", "vessel", "aircraft")

SOURCE_LABELS: Dict[str, str] = {
    "ofac_sdn": "US Treasury OFAC SDN List",
    "ofac_cons": "US Treasury OFAC Consolidated Non-SDN List",
    "us_trade_csl": "US Trade.gov Consolidated Screening List (BIS / State / OFAC)",
}

RISK_TIER_ORDER: Dict[str, int] = {
    "CRITICAL": 4,
    "HIGH": 3,
    "MEDIUM": 2,
    "LOW": 1,
    "CLEAR": 0,
}

RISK_ACTIONS: Dict[str, str] = {
    "CRITICAL": "BLOCK_AND_ESCALATE_MLRO",
    "HIGH": "HOLD_ENHANCED_DUE_DILIGENCE",
    "MEDIUM": "MANUAL_COMPLIANCE_REVIEW",
    "LOW": "LOG_AND_MONITOR",
    "CLEAR": "PROCEED_STANDARD_KYB",
}


def _clean_string_list(value: Any) -> Tuple[str, ...]:
    """Normalize a list or comma/semicolon-separated string into unique stripped strings."""
    if value is None:
        return ()
    items: Iterable[Any]
    if isinstance(value, str):
        # Support comma or newline delimited input strings cleanly.
        items = value.replace("\n", ",").split(",")
    elif isinstance(value, (list, tuple, set)):
        items = value
    else:
        return ()
    seen = set()
    cleaned: List[str] = []
    for raw in items:
        text = str(raw).strip()
        if not text:
            continue
        key = text.lower()
        if key not in seen:
            seen.add(key)
            cleaned.append(text)
    return tuple(cleaned)


def _clamp_int(value: Any, default: int, minimum: int, maximum: int) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return default
    return max(minimum, min(maximum, parsed))


def _parse_bool(value: Any, default: bool) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    text = str(value).strip().lower()
    if text in ("1", "true", "yes", "y", "on"):
        return True
    if text in ("0", "false", "no", "n", "off"):
        return False
    return default


def parse_optional_budget_usd(value: Any) -> Optional[float]:
    """Parse an optional budget limit in USD safely.

    Returns ``None`` when unlimited, empty, non-finite (e.g., ``float('inf')``
    from Apify Unlimited budget runs), or non-positive.
    """
    if value is None or value == "":
        return None
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(parsed) or parsed <= 0.0:
        return None
    return parsed


def _parse_min_similarity(data: Mapping[str, Any]) -> float:
    """Accept either minSimilarityPct (50..100) or minSimilarity (0.50..1.00 or 50..100)."""
    raw_pct = data.get("minSimilarityPct", data.get("min_similarity_pct"))
    raw_sim = data.get("minSimilarity", data.get("min_similarity"))
    val = raw_sim if raw_sim is not None else raw_pct
    if val is None or val == "":
        return 0.82
    try:
        num = float(val)
    except (TypeError, ValueError):
        return 0.82
    if not math.isfinite(num):
        return 0.82
    if num > 1.0:
        num = num / 100.0
    return round(max(0.50, min(1.0, num)), 4)


@dataclass(frozen=True)
class ScreeningConfig:
    """Normalized execution configuration for B2B KYB sanctions & trade screening."""

    entities: Tuple[str, ...] = (
        "Aerocaribbean Airlines",
        "Gazprom Neft",
        "Acme Global Logistics LLC",
    )
    sources: Tuple[str, ...] = SUPPORTED_SOURCES
    entity_types: Tuple[str, ...] = SUPPORTED_ENTITY_TYPES
    include_aliases: bool = True
    countries: Tuple[str, ...] = ()
    programs: Tuple[str, ...] = ()
    min_similarity: float = 0.82
    max_matches_per_entity: int = 10
    include_clear_in_dataset: bool = True
    max_budget_usd: Optional[float] = None
    timeout_seconds: float = 30.0

    @classmethod
    def from_input(
        cls,
        raw: Optional[Mapping[str, Any]] = None,
        env_max_charge_usd: Optional[str] = None,
    ) -> "ScreeningConfig":
        """Build a validated ScreeningConfig from Apify camelCase or CLI snake_case dict."""
        data: Mapping[str, Any] = raw or {}

        has_entities = "entities" in data and data.get("entities") is not None
        raw_entities = _clean_string_list(data.get("entities")) if has_entities else ()
        if not has_entities and data.get("entity") is not None:
            raw_entities = _clean_string_list(data.get("entity"))
            has_entities = True

        if not has_entities:
            entities: Tuple[str, ...] = (
                "Aerocaribbean Airlines",
                "Gazprom Neft",
                "Acme Global Logistics LLC",
            )
        else:
            entities = raw_entities[:200]

        raw_sources = _clean_string_list(data.get("sources"))
        if raw_sources:
            sources = tuple(
                s.lower() for s in raw_sources if s.lower() in SUPPORTED_SOURCES
            )
            if not sources:
                sources = SUPPORTED_SOURCES
        else:
            sources = SUPPORTED_SOURCES

        raw_types = _clean_string_list(
            data.get("entityTypes", data.get("entity_types"))
        )
        if raw_types:
            entity_types = tuple(
                t.lower() for t in raw_types if t.lower() in SUPPORTED_ENTITY_TYPES
            )
            if not entity_types:
                entity_types = SUPPORTED_ENTITY_TYPES
        else:
            entity_types = SUPPORTED_ENTITY_TYPES

        include_aliases = _parse_bool(
            data.get("includeAliases", data.get("include_aliases")),
            default=True,
        )
        countries = _clean_string_list(data.get("countries"))
        programs = _clean_string_list(data.get("programs"))
        min_similarity = _parse_min_similarity(data)

        max_matches_per_entity = _clamp_int(
            data.get("maxMatchesPerEntity", data.get("max_matches_per_entity", 10)),
            default=10,
            minimum=1,
            maximum=50,
        )
        include_clear_in_dataset = _parse_bool(
            data.get("includeClearInDataset", data.get("include_clear_in_dataset")),
            default=True,
        )

        # Budget priority: explicit finite USD or cents input, bounded by platform cap if both finite.
        explicit_usd = parse_optional_budget_usd(
            data.get("maxBudgetUsd", data.get("max_budget_usd"))
        )
        if explicit_usd is None:
            raw_cents = data.get("maxBudgetCents", data.get("max_budget_cents"))
            try:
                cents_val = int(raw_cents) if raw_cents is not None else 0
            except (TypeError, ValueError):
                cents_val = 0
            if cents_val > 0:
                explicit_usd = cents_val / 100.0

        env_usd = parse_optional_budget_usd(env_max_charge_usd)
        if explicit_usd is not None and env_usd is not None:
            max_budget_usd: Optional[float] = min(explicit_usd, env_usd)
        elif explicit_usd is not None:
            max_budget_usd = explicit_usd
        else:
            max_budget_usd = env_usd

        raw_timeout = data.get("timeoutSeconds", data.get("timeout_seconds", 30.0))
        try:
            timeout_seconds = float(raw_timeout)
            if not math.isfinite(timeout_seconds):
                timeout_seconds = 30.0
        except (TypeError, ValueError):
            timeout_seconds = 30.0
        timeout_seconds = max(3.0, min(90.0, timeout_seconds))

        return cls(
            entities=entities,
            sources=sources,
            entity_types=entity_types,
            include_aliases=include_aliases,
            countries=countries,
            programs=programs,
            min_similarity=min_similarity,
            max_matches_per_entity=max_matches_per_entity,
            include_clear_in_dataset=include_clear_in_dataset,
            max_budget_usd=max_budget_usd,
            timeout_seconds=timeout_seconds,
        )


@dataclass
class SanctionsRecord:
    """Normalized, Zero-PII corporate/vessel/aircraft entry from an official sanctions or trade list."""

    source: str
    source_name: str
    list_code: str
    entity_id: str
    primary_name: str
    entity_type: str  # "entity" | "vessel" | "aircraft"
    programs: List[str] = field(default_factory=list)
    aliases: List[str] = field(default_factory=list)
    country: str = ""
    addresses: List[str] = field(default_factory=list)
    vessel_call_sign: str = ""
    vessel_type: str = ""
    vessel_flag: str = ""
    vessel_owner: str = ""
    vessel_tonnage: str = ""
    federal_register_notice: str = ""
    license_requirement: str = ""
    license_policy: str = ""
    remarks: str = ""
    official_url: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class EntityMatch:
    """A single scored hit between a queried KYB entity and an official list record."""

    queried_entity: str
    risk_tier: str
    recommended_action: str
    composite_score: float
    exact_match: bool
    match_type: str
    jaro_winkler_score: float
    levenshtein_score: float
    token_overlap_score: float
    matched_name: str
    matched_on: str  # "primary_name" or "alias:<alias>"
    source: str
    source_name: str
    list_code: str
    entity_id: str
    entity_type: str
    programs: List[str] = field(default_factory=list)
    country: str = ""
    addresses: List[str] = field(default_factory=list)
    aliases: List[str] = field(default_factory=list)
    vessel_call_sign: str = ""
    vessel_type: str = ""
    vessel_flag: str = ""
    vessel_owner: str = ""
    federal_register_notice: str = ""
    license_requirement: str = ""
    license_policy: str = ""
    remarks: str = ""
    official_url: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class EntityScreeningResult:
    """Aggregated KYB compliance disposition for one queried entity."""

    queried_entity: str
    normalized_query: str
    overall_risk_tier: str
    recommended_action: str
    hit_count: int
    top_score: float
    matches: List[EntityMatch] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "queried_entity": self.queried_entity,
            "normalized_query": self.normalized_query,
            "overall_risk_tier": self.overall_risk_tier,
            "recommended_action": self.recommended_action,
            "hit_count": self.hit_count,
            "top_score": self.top_score,
            "matches": [m.to_dict() for m in self.matches],
        }

    def to_clear_dataset_item(self) -> Dict[str, Any]:
        """Structured dataset item representing a CLEAR KYB disposition."""
        return {
            "queried_entity": self.queried_entity,
            "risk_tier": "CLEAR",
            "recommended_action": RISK_ACTIONS["CLEAR"],
            "composite_score": 0.0,
            "exact_match": False,
            "match_type": "none",
            "jaro_winkler_score": 0.0,
            "levenshtein_score": 0.0,
            "token_overlap_score": 0.0,
            "matched_name": "",
            "matched_on": "none",
            "source": "all_queried_lists",
            "source_name": "All Queried Official Sanctions & Trade Lists",
            "list_code": "CLEAR",
            "entity_id": "",
            "entity_type": "kyb_disposition",
            "programs": [],
            "country": "",
            "addresses": [],
            "aliases": [],
            "vessel_call_sign": "",
            "vessel_type": "",
            "vessel_flag": "",
            "vessel_owner": "",
            "federal_register_notice": "",
            "license_requirement": "",
            "license_policy": "",
            "remarks": "No matching sanctions or export-control records above threshold.",
            "official_url": "https://sanctionslistservice.ofac.treas.gov/",
        }


@dataclass
class SourceExecutionStat:
    """Per-source synchronization telemetry."""

    source: str
    source_name: str
    status: str
    raw_records_parsed: int = 0
    kyb_entities_indexed: int = 0
    aliases_attached: int = 0
    error: Optional[str] = None
    duration_ms: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ScreeningRunResult:
    """Complete output of a KYB sanctions screening run."""

    run_timestamp: str
    query_summary: Dict[str, Any]
    total_entities_requested: int
    total_entities_screened: int
    total_records_indexed: int
    total_hits: int
    risk_breakdown: Dict[str, int]
    budget_stopped: bool
    source_stats: List[SourceExecutionStat]
    billing: Dict[str, Any]
    entity_results: List[EntityScreeningResult]
    dataset_items: List[Dict[str, Any]]
    markdown_brief: str

    def to_summary_dict(self) -> Dict[str, Any]:
        return {
            "run_timestamp": self.run_timestamp,
            "query_summary": self.query_summary,
            "total_entities_requested": self.total_entities_requested,
            "total_entities_screened": self.total_entities_screened,
            "total_records_indexed": self.total_records_indexed,
            "total_hits": self.total_hits,
            "risk_breakdown": self.risk_breakdown,
            "budget_stopped": self.budget_stopped,
            "source_stats": [s.to_dict() for s in self.source_stats],
            "billing": self.billing,
            "entity_results": [r.to_dict() for r in self.entity_results],
        }
