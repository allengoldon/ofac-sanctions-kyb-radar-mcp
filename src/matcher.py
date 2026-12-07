"""Exact & fuzzy entity matching (Jaro-Winkler, Levenshtein, token overlap) and KYB risk tiering."""

from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from typing import Dict, List, Sequence, Set, Tuple

from src.models import EntityMatch, RISK_ACTIONS, RISK_TIER_ORDER, SanctionsRecord

_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")
_WHITESPACE_RE = re.compile(r"\s+")

LEGAL_SUFFIXES = frozenset(
    {
        "llc",
        "inc",
        "incorporated",
        "corp",
        "corporation",
        "ltd",
        "limited",
        "plc",
        "co",
        "company",
        "sa",
        "sas",
        "sarl",
        "gmbh",
        "ag",
        "bv",
        "nv",
        "pte",
        "oyj",
        "ab",
        "as",
        "jsc",
        "pjsc",
        "ojsc",
        "cjsc",
        "ooo",
        "zao",
        "pao",
        "ao",
        "srl",
        "spa",
        "kk",
        "dmcc",
        "fzco",
        "fze",
        "lp",
        "llp",
        "holdings",
        "holding",
        "group",
        "intl",
        "international",
        "the",
    }
)

PRIMARY_BLOCKING_LISTS = frozenset({"OFAC_SDN", "BIS_DPL", "STATE_DTC"})
UNVERIFIED_FLAG_LISTS = frozenset({"BIS_UVL"})


def normalize_entity_name(name: str) -> str:
    """Fold Unicode accents, normalize '&' -> 'and', and keep lowercase alphanumerics."""
    if not name:
        return ""
    decomposed = unicodedata.normalize("NFKD", str(name))
    ascii_only = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    lowered = ascii_only.lower().replace("&", " and ")
    cleaned = _NON_ALNUM_RE.sub(" ", lowered)
    return _WHITESPACE_RE.sub(" ", cleaned).strip()


def strip_legal_suffixes(norm_name: str) -> str:
    """Remove common corporate legal-form tokens when non-suffix tokens remain."""
    if not norm_name:
        return ""
    tokens = norm_name.split()
    core_tokens = [tok for tok in tokens if tok not in LEGAL_SUFFIXES]
    if not core_tokens:
        return norm_name
    return " ".join(core_tokens)


def jaro_similarity(s1: str, s2: str) -> float:
    """Compute exact Jaro string similarity in [0.0, 1.0]."""
    if s1 == s2:
        return 1.0
    len1, len2 = len(s1), len(s2)
    if len1 == 0 or len2 == 0:
        return 0.0

    match_distance = max(0, (max(len1, len2) // 2) - 1)
    s1_matches = [False] * len1
    s2_matches = [False] * len2

    matches = 0
    for i in range(len1):
        start = max(0, i - match_distance)
        end = min(i + match_distance + 1, len2)
        for j in range(start, end):
            if s2_matches[j]:
                continue
            if s1[i] == s2[j]:
                s1_matches[i] = True
                s2_matches[j] = True
                matches += 1
                break

    if matches == 0:
        return 0.0

    transpositions = 0
    k = 0
    for i in range(len1):
        if not s1_matches[i]:
            continue
        while not s2_matches[k]:
            k += 1
        if s1[i] != s2[k]:
            transpositions += 1
        k += 1

    return (
        (matches / len1)
        + (matches / len2)
        + ((matches - transpositions / 2.0) / matches)
    ) / 3.0


def jaro_winkler_similarity(
    s1: str,
    s2: str,
    prefix_scale: float = 0.1,
    max_prefix: int = 4,
) -> float:
    """Compute Jaro-Winkler similarity in [0.0, 1.0] with Winkler prefix boost."""
    jaro = jaro_similarity(s1, s2)
    if jaro <= 0.0:
        return 0.0
    prefix = 0
    limit = min(len(s1), len(s2), max_prefix)
    for i in range(limit):
        if s1[i] == s2[i]:
            prefix += 1
        else:
            break
    return min(1.0, jaro + prefix * prefix_scale * (1.0 - jaro))


def levenshtein_distance(s1: str, s2: str) -> int:
    """Compute Levenshtein edit distance in O(min(len(s1), len(s2))) memory."""
    if s1 == s2:
        return 0
    if len(s1) < len(s2):
        s1, s2 = s2, s1
    if not s2:
        return len(s1)

    previous_row = list(range(len(s2) + 1))
    for i, c1 in enumerate(s1, start=1):
        current_row = [i]
        for j, c2 in enumerate(s2, start=1):
            insertions = previous_row[j] + 1
            deletions = current_row[j - 1] + 1
            substitutions = previous_row[j - 1] + (0 if c1 == c2 else 1)
            current_row.append(min(insertions, deletions, substitutions))
        previous_row = current_row
    return previous_row[-1]


def levenshtein_similarity(s1: str, s2: str) -> float:
    """Compute normalized Levenshtein similarity in [0.0, 1.0]."""
    if s1 == s2:
        return 1.0
    max_len = max(len(s1), len(s2))
    if max_len == 0:
        return 1.0
    dist = levenshtein_distance(s1, s2)
    return max(0.0, 1.0 - (dist / max_len))


def token_overlap_score(norm_a: str, norm_b: str) -> float:
    """Compute token Jaccard + containment blend for multi-word corporate names."""
    toks_a = {t for t in norm_a.split() if len(t) >= 2}
    toks_b = {t for t in norm_b.split() if len(t) >= 2}
    if not toks_a or not toks_b:
        return 0.0
    inter = len(toks_a & toks_b)
    if inter == 0:
        return 0.0
    union = len(toks_a | toks_b)
    jaccard = inter / union
    containment = inter / min(len(toks_a), len(toks_b))
    # Only grant strong containment bonus if >=2 tokens or single long distinctive token matched.
    if inter == 1 and max(len(t) for t in (toks_a & toks_b)) < 6:
        containment *= 0.6
    return round(0.60 * jaccard + 0.40 * containment, 4)


@dataclass(frozen=True)
class NamePairScore:
    composite_score: float
    exact_match: bool
    match_type: str
    jaro_winkler_score: float
    levenshtein_score: float
    token_overlap_score: float


def score_name_pair(
    query_norm: str,
    query_core: str,
    target_norm: str,
    target_core: str,
    is_alias: bool = False,
) -> NamePairScore:
    """Score similarity between a normalized query and target entity surface."""
    if not query_norm or not target_norm:
        return NamePairScore(0.0, False, "none", 0.0, 0.0, 0.0)

    if query_norm == target_norm:
        return NamePairScore(
            composite_score=1.0,
            exact_match=True,
            match_type="exact_alias" if is_alias else "exact",
            jaro_winkler_score=1.0,
            levenshtein_score=1.0,
            token_overlap_score=1.0,
        )

    if query_core and target_core and len(query_core) >= 4 and query_core == target_core:
        jw_full = jaro_winkler_similarity(query_norm, target_norm)
        lev_full = levenshtein_similarity(query_norm, target_norm)
        return NamePairScore(
            composite_score=0.97,
            exact_match=True,
            match_type="exact_core_alias" if is_alias else "exact_core",
            jaro_winkler_score=round(max(0.95, jw_full), 4),
            levenshtein_score=round(max(0.92, lev_full), 4),
            token_overlap_score=1.0,
        )

    jw_full = jaro_winkler_similarity(query_norm, target_norm)
    lev_full = levenshtein_similarity(query_norm, target_norm)
    tok_full = token_overlap_score(query_norm, target_norm)

    if len(query_core) >= 4 and len(target_core) >= 4:
        jw_core = jaro_winkler_similarity(query_core, target_core)
        lev_core = levenshtein_similarity(query_core, target_core)
        tok_core = token_overlap_score(query_core, target_core)
        jw = max(jw_full, jw_core)
        lev = max(lev_full, lev_core)
        tok = max(tok_full, tok_core)
    else:
        jw, lev, tok = jw_full, lev_full, tok_full

    # Blend pure string similarity (resistant to single-char typos splitting tokens)
    # with token-assisted similarity (helpful for word-order / extra-token variants).
    string_blend = (0.55 * jw) + (0.45 * lev)
    token_blend = (0.45 * jw) + (0.35 * lev) + (0.20 * tok)
    composite = min(0.995, max(string_blend, token_blend))

    if composite >= 0.90:
        match_type = "fuzzy_high"
    elif composite >= 0.80:
        match_type = "fuzzy_medium"
    else:
        match_type = "fuzzy_low"

    return NamePairScore(
        composite_score=round(composite, 4),
        exact_match=False,
        match_type=match_type,
        jaro_winkler_score=round(jw, 4),
        levenshtein_score=round(lev, 4),
        token_overlap_score=round(tok, 4),
    )


def classify_risk_tier(
    list_code: str,
    composite_score: float,
    exact_match: bool,
) -> Tuple[str, str]:
    """Map list authority + match confidence to a KYB risk tier and action."""
    if list_code in PRIMARY_BLOCKING_LISTS:
        if exact_match or composite_score >= 0.94:
            tier = "CRITICAL"
        elif composite_score >= 0.86:
            tier = "HIGH"
        elif composite_score >= 0.78:
            tier = "MEDIUM"
        else:
            tier = "LOW"
    elif list_code in UNVERIFIED_FLAG_LISTS:
        tier = "MEDIUM" if (exact_match or composite_score >= 0.85) else "LOW"
    else:
        if exact_match or composite_score >= 0.92:
            tier = "HIGH"
        elif composite_score >= 0.82:
            tier = "MEDIUM"
        else:
            tier = "LOW"
    return tier, RISK_ACTIONS[tier]


def _char_trigrams(text: str) -> Set[str]:
    compact = text.replace(" ", "")
    if len(compact) < 3:
        return {compact} if compact else set()
    return {compact[i : i + 3] for i in range(len(compact) - 2)}


@dataclass(frozen=True)
class _IndexedSurface:
    record_idx: int
    raw_name: str
    norm_full: str
    norm_core: str
    is_alias: bool


class SanctionsSearchIndex:
    """In-memory inverted token + trigram index for fast exact & fuzzy KYB screening."""

    def __init__(self, records: Sequence[SanctionsRecord]) -> None:
        self.records: List[SanctionsRecord] = list(records)
        self._surfaces_by_record: List[List[_IndexedSurface]] = []
        self._exact_map: Dict[str, Set[int]] = defaultdict(set)
        self._token_index: Dict[str, Set[int]] = defaultdict(set)
        self._trigram_index: Dict[str, Set[int]] = defaultdict(set)

        for idx, rec in enumerate(self.records):
            surfaces: List[_IndexedSurface] = []
            self._add_surface(idx, rec.primary_name, is_alias=False, out=surfaces)
            for alias in rec.aliases:
                self._add_surface(idx, alias, is_alias=True, out=surfaces)
            self._surfaces_by_record.append(surfaces)

    def _add_surface(
        self,
        idx: int,
        raw_name: str,
        is_alias: bool,
        out: List[_IndexedSurface],
    ) -> None:
        norm_full = normalize_entity_name(raw_name)
        if not norm_full:
            return
        norm_core = strip_legal_suffixes(norm_full)
        out.append(_IndexedSurface(idx, raw_name, norm_full, norm_core, is_alias))
        self._exact_map[norm_full].add(idx)
        if norm_core:
            self._exact_map[norm_core].add(idx)
        for tok in norm_full.split():
            if len(tok) >= 3 and tok not in LEGAL_SUFFIXES:
                self._token_index[tok].add(idx)
        for tri in _char_trigrams(norm_core or norm_full):
            self._trigram_index[tri].add(idx)

    def _candidate_indices(self, query_norm: str, query_core: str) -> List[int]:
        if len(self.records) <= 400:
            return list(range(len(self.records)))

        candidates: Set[int] = set()
        candidates.update(self._exact_map.get(query_norm, ()))
        if query_core:
            candidates.update(self._exact_map.get(query_core, ()))

        for tok in query_norm.split():
            if len(tok) >= 3 and tok not in LEGAL_SUFFIXES:
                candidates.update(self._token_index.get(tok, ()))

        # Trigram voting catches typos where tokens fail exact lookup.
        q_tris = _char_trigrams(query_core or query_norm)
        if q_tris:
            tri_counts: Dict[int, int] = defaultdict(int)
            for tri in q_tris:
                for rec_idx in self._trigram_index.get(tri, ()):
                    tri_counts[rec_idx] += 1
            min_hits = max(1, int(len(q_tris) * 0.25))
            ranked_tris = sorted(
                (
                    (cnt, rec_idx)
                    for rec_idx, cnt in tri_counts.items()
                    if cnt >= min_hits
                ),
                reverse=True,
            )
            for _, rec_idx in ranked_tris[:400]:
                candidates.add(rec_idx)

        return sorted(candidates)

    def search(
        self,
        queried_entity: str,
        min_similarity: float = 0.82,
        max_matches: int = 10,
    ) -> List[EntityMatch]:
        """Screen a single entity string against the indexed records."""
        query_norm = normalize_entity_name(queried_entity)
        query_core = strip_legal_suffixes(query_norm)
        if not query_norm:
            return []

        candidate_ids = self._candidate_indices(query_norm, query_core)
        matches: List[EntityMatch] = []

        for rec_idx in candidate_ids:
            rec = self.records[rec_idx]
            best_pair: NamePairScore | None = None
            best_surface: _IndexedSurface | None = None

            for surface in self._surfaces_by_record[rec_idx]:
                pair = score_name_pair(
                    query_norm=query_norm,
                    query_core=query_core,
                    target_norm=surface.norm_full,
                    target_core=surface.norm_core,
                    is_alias=surface.is_alias,
                )
                if best_pair is None or pair.composite_score > best_pair.composite_score:
                    best_pair = pair
                    best_surface = surface

            if best_pair is None or best_surface is None:
                continue
            if best_pair.composite_score < min_similarity:
                continue

            tier, action = classify_risk_tier(
                rec.list_code,
                best_pair.composite_score,
                best_pair.exact_match,
            )
            matched_on = (
                f"alias:{best_surface.raw_name}"
                if best_surface.is_alias
                else "primary_name"
            )
            matches.append(
                EntityMatch(
                    queried_entity=queried_entity,
                    risk_tier=tier,
                    recommended_action=action,
                    composite_score=round(best_pair.composite_score * 100.0, 2),
                    exact_match=best_pair.exact_match,
                    match_type=best_pair.match_type,
                    jaro_winkler_score=best_pair.jaro_winkler_score,
                    levenshtein_score=best_pair.levenshtein_score,
                    token_overlap_score=best_pair.token_overlap_score,
                    matched_name=rec.primary_name,
                    matched_on=matched_on,
                    source=rec.source,
                    source_name=rec.source_name,
                    list_code=rec.list_code,
                    entity_id=rec.entity_id,
                    entity_type=rec.entity_type,
                    programs=list(rec.programs),
                    country=rec.country,
                    addresses=list(rec.addresses),
                    aliases=list(rec.aliases[:12]),
                    vessel_call_sign=rec.vessel_call_sign,
                    vessel_type=rec.vessel_type,
                    vessel_flag=rec.vessel_flag,
                    vessel_owner=rec.vessel_owner,
                    federal_register_notice=rec.federal_register_notice,
                    license_requirement=rec.license_requirement,
                    license_policy=rec.license_policy,
                    remarks=rec.remarks,
                    official_url=rec.official_url,
                )
            )

        matches.sort(
            key=lambda m: (
                -RISK_TIER_ORDER.get(m.risk_tier, 0),
                -m.composite_score,
                -m.jaro_winkler_score,
                m.matched_name,
            )
        )
        return matches[:max_matches]
