"""Official public sanctions & trade compliance list adapters with Zero-PII KYB enforcement."""

from __future__ import annotations

import csv
import io
import re
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from src.models import SOURCE_LABELS, SanctionsRecord, ScreeningConfig

OFAC_SDN_CSV_URL: str = "https://www.treasury.gov/ofac/downloads/sdn.csv"
OFAC_ALT_CSV_URL: str = "https://www.treasury.gov/ofac/downloads/alt.csv"
OFAC_CONS_PRIM_CSV_URL: str = (
    "https://sanctionslistservice.ofac.treas.gov/api/PublicationPreview/exports/CONS_PRIM.CSV"
)
OFAC_CONS_ALT_CSV_URL: str = (
    "https://sanctionslistservice.ofac.treas.gov/api/PublicationPreview/exports/CONS_ALT.CSV"
)
US_TRADE_CSL_CSV_URL: str = (
    "https://data.trade.gov/downloadable_consolidated_screening_list/v1/consolidated.csv"
)

OFAC_SEARCH_PORTAL_URL: str = "https://sanctionssearch.ofac.treas.gov/"
OFAC_SLS_PORTAL_URL: str = "https://sanctionslistservice.ofac.treas.gov/"
TRADE_CSL_PORTAL_URL: str = "https://www.trade.gov/consolidated-screening-list"

_NULL_MARKER = "-0-"
_WHITESPACE_RE = re.compile(r"\s+")
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(
    r"(?<!\w)(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{2,4}\)?[\s.-]?)\d{3,4}[\s.-]?\d{3,5}(?!\w)"
)
_PERSONAL_PII_SNIPPET_RE = re.compile(
    r"\b(?:DOB|POB|Passport|National ID No\.?|Tax ID No\.?|Citizen|Nationality)\b[^;\n]*;?",
    re.IGNORECASE,
)

_CSL_SOURCE_TO_LIST_CODE: Tuple[Tuple[str, str], ...] = (
    ("Specially Designated Nationals", "OFAC_SDN"),
    ("Sectoral Sanctions Identifications", "OFAC_SSI"),
    ("Non-SDN Chinese Military-Industrial Complex", "OFAC_CMIC"),
    ("Non-SDN Menu-Based Sanctions", "OFAC_NSMBS"),
    ("Palestinian Legislative Council", "OFAC_PLC"),
    ("Capta List", "OFAC_CAP"),
    ("Entity List", "BIS_EL"),
    ("Denied Persons List", "BIS_DPL"),
    ("Unverified List", "BIS_UVL"),
    ("Military End User", "BIS_MEU"),
    ("ITAR Debarred", "STATE_DTC"),
    ("Nonproliferation Sanctions", "STATE_ACN"),
)


def _clean_ofac_field(value: Optional[str]) -> str:
    if value is None:
        return ""
    text = str(value).strip()
    if not text or text == _NULL_MARKER:
        return ""
    return _WHITESPACE_RE.sub(" ", text).strip()


def scrub_pii(text: str) -> str:
    """Redact personal email addresses, telephone numbers, and DOB/POB/passport snippets."""
    if not text:
        return ""
    cleaned = _EMAIL_RE.sub("[REDACTED_EMAIL]", text)
    cleaned = _PHONE_RE.sub("[REDACTED_PHONE]", cleaned)
    cleaned = _PERSONAL_PII_SNIPPET_RE.sub("", cleaned)
    return _WHITESPACE_RE.sub(" ", cleaned).strip(" ;")


def truncate_text(text: str, max_len: int = 420) -> str:
    if len(text) <= max_len:
        return text
    return text[: max_len - 3].rstrip() + "..."


def _split_programs(raw_programs: str) -> List[str]:
    if not raw_programs:
        return []
    parts = re.split(r"[;,|]+", raw_programs)
    seen = set()
    result: List[str] = []
    for p in parts:
        cleaned = p.strip()
        if cleaned and cleaned != _NULL_MARKER and cleaned.lower() not in seen:
            seen.add(cleaned.lower())
            result.append(cleaned)
    return result


def parse_ofac_alt_csv(csv_text: str) -> Dict[str, List[str]]:
    """Parse OFAC ALT.CSV or CONS_ALT.CSV into {entity_id: [aliases...]}."""
    aliases_by_id: Dict[str, List[str]] = {}
    if not csv_text:
        return aliases_by_id

    reader = csv.reader(io.StringIO(csv_text))
    for row in reader:
        if len(row) < 4:
            continue
        ent_id = _clean_ofac_field(row[0])
        alt_name = _clean_ofac_field(row[3])
        if not ent_id or not alt_name:
            continue
        bucket = aliases_by_id.setdefault(ent_id, [])
        if alt_name not in bucket:
            bucket.append(alt_name)
    return aliases_by_id


def _normalize_ofac_entity_type(raw_type: str) -> Optional[str]:
    lowered = raw_type.strip().lower()
    if lowered == "individual":
        return None  # Strictly excluded in B2B KYB mode
    if lowered == "vessel":
        return "vessel"
    if lowered == "aircraft":
        return "aircraft"
    return "entity"


def _extract_remarks_country(remarks: str) -> str:
    if not remarks:
        return ""
    m = re.search(
        r"\b(?:country|registered|flag)\s*[:=]?\s*([A-Za-z][A-Za-z\s-]{2,35})",
        remarks,
        re.IGNORECASE,
    )
    if m:
        return m.group(1).strip(" .;,")
    return ""


def parse_ofac_primary_csv(
    csv_text: str,
    source_id: str,
    list_code: str,
    aliases_by_id: Optional[Mapping[str, Sequence[str]]] = None,
    allowed_entity_types: Sequence[str] = ("entity", "vessel", "aircraft"),
) -> Tuple[List[SanctionsRecord], int, int]:
    """Parse OFAC SDN.CSV or CONS_PRIM.CSV into Zero-PII corporate/vessel/aircraft records."""
    records: List[SanctionsRecord] = []
    raw_count = 0
    aliases_attached = 0
    alias_lookup = aliases_by_id or {}
    allowed_set = {t.lower() for t in allowed_entity_types}

    reader = csv.reader(io.StringIO(csv_text))
    for row in reader:
        if len(row) < 4:
            continue
        ent_id = _clean_ofac_field(row[0])
        name = _clean_ofac_field(row[1])
        if not ent_id or not name:
            continue
        raw_count += 1

        raw_type = _clean_ofac_field(row[2])
        norm_type = _normalize_ofac_entity_type(raw_type)
        if norm_type is None or norm_type not in allowed_set:
            continue

        programs = _split_programs(_clean_ofac_field(row[3]))
        call_sign = _clean_ofac_field(row[5]) if len(row) > 5 else ""
        vessel_type = _clean_ofac_field(row[6]) if len(row) > 6 else ""
        tonnage = _clean_ofac_field(row[7]) if len(row) > 7 else ""
        vessel_flag = _clean_ofac_field(row[9]) if len(row) > 9 else ""
        vessel_owner = _clean_ofac_field(row[10]) if len(row) > 10 else ""
        remarks_raw = _clean_ofac_field(row[11]) if len(row) > 11 else ""
        remarks = truncate_text(scrub_pii(remarks_raw))

        ent_aliases = list(alias_lookup.get(ent_id, ()))
        aliases_attached += len(ent_aliases)
        country = vessel_flag or _extract_remarks_country(remarks)

        records.append(
            SanctionsRecord(
                source=source_id,
                source_name=SOURCE_LABELS[source_id],
                list_code=list_code,
                entity_id=ent_id,
                primary_name=name,
                entity_type=norm_type,
                programs=programs,
                aliases=ent_aliases,
                country=country,
                vessel_call_sign=call_sign,
                vessel_type=vessel_type,
                vessel_flag=vessel_flag,
                vessel_owner=scrub_pii(vessel_owner),
                vessel_tonnage=tonnage,
                remarks=remarks,
                official_url=OFAC_SEARCH_PORTAL_URL,
            )
        )

    return records, raw_count, aliases_attached


def _map_csl_list_code(source_label: str) -> str:
    for prefix, code in _CSL_SOURCE_TO_LIST_CODE:
        if prefix.lower() in source_label.lower():
            return code
    return "US_TRADE_CSL"


def _normalize_csl_entity_type(row: Mapping[str, Any]) -> Optional[str]:
    raw_type = str(row.get("type") or "").strip().lower()
    if raw_type == "individual":
        return None
    if raw_type == "vessel":
        return "vessel"
    if raw_type == "aircraft":
        return "aircraft"
    if raw_type == "entity":
        return "entity"

    # For empty type in BIS/State feeds, exclude rows carrying personal DOB/POB/citizenship fields.
    for personal_field in ("dates_of_birth", "places_of_birth", "citizenships"):
        if str(row.get(personal_field) or "").strip():
            return None
    return "entity"


def _split_csl_multi(raw_value: Optional[str]) -> List[str]:
    if not raw_value:
        return []
    parts = [p.strip() for p in str(raw_value).split(";") if p.strip()]
    seen = set()
    out: List[str] = []
    for part in parts:
        cleaned = scrub_pii(part)
        if cleaned and cleaned.lower() not in seen:
            seen.add(cleaned.lower())
            out.append(cleaned)
    return out


def _extract_csl_country(addresses: Sequence[str], vessel_flag: str) -> str:
    if vessel_flag:
        return vessel_flag
    if not addresses:
        return ""
    first = addresses[0]
    parts = [p.strip() for p in first.split(",") if p.strip()]
    if parts:
        last = parts[-1]
        if 2 <= len(last) <= 32:
            return last
    return ""


def parse_trade_csl_csv(
    csv_text: str,
    allowed_entity_types: Sequence[str] = ("entity", "vessel", "aircraft"),
) -> Tuple[List[SanctionsRecord], int, int]:
    """Parse US Trade.gov Consolidated Screening List CSV into Zero-PII KYB records."""
    records: List[SanctionsRecord] = []
    raw_count = 0
    aliases_attached = 0
    allowed_set = {t.lower() for t in allowed_entity_types}

    reader = csv.DictReader(io.StringIO(csv_text))
    for row in reader:
        name = _WHITESPACE_RE.sub(" ", str(row.get("name") or "")).strip()
        if not name:
            continue
        raw_count += 1

        norm_type = _normalize_csl_entity_type(row)
        if norm_type is None or norm_type not in allowed_set:
            continue

        source_label = str(row.get("source") or "").strip()
        list_code = _map_csl_list_code(source_label)
        ent_id = str(row.get("entity_number") or row.get("_id") or name).strip()
        programs = _split_programs(str(row.get("programs") or ""))
        if not programs and list_code:
            programs = [list_code]

        alt_names = _split_csl_multi(row.get("alt_names"))
        aliases_attached += len(alt_names)
        addresses = _split_csl_multi(row.get("addresses"))[:5]
        vessel_flag = str(row.get("vessel_flag") or "").strip()
        country = _extract_csl_country(addresses, vessel_flag)
        official_url = (
            str(row.get("source_list_url") or "").strip() or TRADE_CSL_PORTAL_URL
        )
        remarks = truncate_text(scrub_pii(str(row.get("remarks") or "")))

        records.append(
            SanctionsRecord(
                source="us_trade_csl",
                source_name=source_label or SOURCE_LABELS["us_trade_csl"],
                list_code=list_code,
                entity_id=ent_id,
                primary_name=name,
                entity_type=norm_type,
                programs=programs,
                aliases=alt_names,
                country=country,
                addresses=addresses,
                vessel_call_sign=str(row.get("call_sign") or "").strip(),
                vessel_type=str(row.get("vessel_type") or "").strip(),
                vessel_flag=vessel_flag,
                vessel_owner=scrub_pii(str(row.get("vessel_owner") or "").strip()),
                vessel_tonnage=str(row.get("gross_tonnage") or "").strip(),
                federal_register_notice=str(
                    row.get("federal_register_notice") or ""
                ).strip(),
                license_requirement=str(row.get("license_requirement") or "").strip(),
                license_policy=str(row.get("license_policy") or "").strip(),
                remarks=remarks,
                official_url=official_url,
            )
        )

    return records, raw_count, aliases_attached


def record_matches_filters(
    record: SanctionsRecord,
    config: ScreeningConfig,
) -> bool:
    """Apply optional country and sanctions program filters."""
    if config.countries:
        haystack = " ".join(
            [record.country, record.vessel_flag, " ".join(record.addresses)]
        ).lower()
        if not any(c.lower() in haystack for c in config.countries):
            return False

    if config.programs:
        prog_haystack = " ".join(
            [record.list_code, record.source_name, " ".join(record.programs)]
        ).lower()
        if not any(p.lower() in prog_haystack for p in config.programs):
            return False

    return True


def _fetch_primary_and_aliases(
    primary_url: str,
    alt_url: str,
    include_aliases: bool,
    fetch_text: Callable[[str], str],
) -> Tuple[str, Dict[str, List[str]]]:
    """Fetch primary OFAC CSV and optional ALT CSV concurrently with non-fatal ALT fallback."""
    if not include_aliases:
        return fetch_text(primary_url), {}

    with ThreadPoolExecutor(max_workers=2) as pool:
        primary_future = pool.submit(fetch_text, primary_url)
        alt_future = pool.submit(fetch_text, alt_url)
        primary_text = primary_future.result()
        try:
            alt_text = alt_future.result()
            aliases = parse_ofac_alt_csv(alt_text)
        except Exception:
            # Non-fatal fallback: continue with primary names if ALT feed fails transiently.
            aliases = {}
    return primary_text, aliases


def fetch_source_records(
    source_id: str,
    config: ScreeningConfig,
    fetch_text: Callable[[str], str],
) -> Tuple[List[SanctionsRecord], int, int]:
    """Download and parse records for a single official sanctions/trade list source."""
    if source_id == "ofac_sdn":
        sdn_text, aliases = _fetch_primary_and_aliases(
            OFAC_SDN_CSV_URL,
            OFAC_ALT_CSV_URL,
            config.include_aliases,
            fetch_text,
        )
        return parse_ofac_primary_csv(
            sdn_text,
            source_id="ofac_sdn",
            list_code="OFAC_SDN",
            aliases_by_id=aliases,
            allowed_entity_types=config.entity_types,
        )

    if source_id == "ofac_cons":
        cons_text, aliases = _fetch_primary_and_aliases(
            OFAC_CONS_PRIM_CSV_URL,
            OFAC_CONS_ALT_CSV_URL,
            config.include_aliases,
            fetch_text,
        )
        return parse_ofac_primary_csv(
            cons_text,
            source_id="ofac_cons",
            list_code="OFAC_CONS",
            aliases_by_id=aliases,
            allowed_entity_types=config.entity_types,
        )

    if source_id == "us_trade_csl":
        csl_text = fetch_text(US_TRADE_CSL_CSV_URL)
        return parse_trade_csl_csv(
            csl_text,
            allowed_entity_types=config.entity_types,
        )

    raise ValueError(f"Unsupported sanctions source: {source_id}")


def get_supported_sources_catalog() -> List[Dict[str, Any]]:
    """Return static metadata about supported official sanctions & trade lists and Zero-PII KYB policy."""
    return [
        {
            "source_id": "ofac_sdn",
            "name": SOURCE_LABELS["ofac_sdn"],
            "endpoints": [OFAC_SDN_CSV_URL, OFAC_ALT_CSV_URL],
            "publisher": "U.S. Department of the Treasury — Office of Foreign Assets Control (OFAC)",
            "auth_required": False,
            "coverage": "Specially Designated Nationals and Blocked Persons (entities, vessels, aircraft) + AKA/FKA aliases",
            "pii_policy": "Strict B2B KYB: individual records, DOB/POB, passport/national IDs, emails, and phones are excluded/redacted.",
        },
        {
            "source_id": "ofac_cons",
            "name": SOURCE_LABELS["ofac_cons"],
            "endpoints": [OFAC_CONS_PRIM_CSV_URL, OFAC_CONS_ALT_CSV_URL],
            "publisher": "U.S. Department of the Treasury — Office of Foreign Assets Control (OFAC)",
            "auth_required": False,
            "coverage": "OFAC Consolidated Non-SDN Sanctions List (SSI, CMIC, CAPTA, NS-MBS, PLC) + aliases",
            "pii_policy": "Strict B2B KYB: corporate/vessel/aircraft screening only; personal PII excluded/redacted.",
        },
        {
            "source_id": "us_trade_csl",
            "name": SOURCE_LABELS["us_trade_csl"],
            "endpoints": [US_TRADE_CSL_CSV_URL],
            "publisher": "U.S. Department of Commerce International Trade Administration (Trade.gov)",
            "auth_required": False,
            "coverage": "BIS Entity List (EL), Denied Persons List (DPL), Unverified List (UVL), Military End User (MEU), State Dept ITAR Debarred (DTC), Nonproliferation (ACN), and Treasury lists",
            "pii_policy": "Strict B2B KYB: individual rows and personal DOB/citizenship/POB fields excluded; text scrubbed.",
        },
    ]
