"""Unit tests for Jaro-Winkler, Levenshtein, legal-suffix normalization, and KYB risk tiering."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

_PROJECT_ROOT = str(Path(__file__).resolve().parent.parent)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from src.matcher import (
    SanctionsSearchIndex,
    classify_risk_tier,
    jaro_similarity,
    jaro_winkler_similarity,
    levenshtein_distance,
    levenshtein_similarity,
    normalize_entity_name,
    strip_legal_suffixes,
)
from src.models import SanctionsRecord


class TestMatcher(unittest.TestCase):
    def test_string_similarity_algorithms(self) -> None:
        self.assertAlmostEqual(jaro_similarity("martha", "marhta"), 0.9444, places=4)
        self.assertAlmostEqual(jaro_winkler_similarity("martha", "marhta"), 0.9611, places=4)
        self.assertEqual(levenshtein_distance("kitten", "sitting"), 3)
        self.assertAlmostEqual(levenshtein_similarity("aerocaribbean", "aerocaribean"), 0.9231, places=4)
        self.assertEqual(jaro_similarity("", "abc"), 0.0)
        self.assertEqual(levenshtein_similarity("exact", "exact"), 1.0)

    def test_normalization_and_legal_suffix_stripping(self) -> None:
        norm = normalize_entity_name("Société Générale & Co., Ltd.")
        self.assertEqual(norm, "societe generale and co ltd")
        core = strip_legal_suffixes("gazprom neft pjsc")
        self.assertEqual(core, "gazprom neft")

    def test_risk_tier_classification(self) -> None:
        tier_crit, action_crit = classify_risk_tier("OFAC_SDN", 1.0, True)
        self.assertEqual(tier_crit, "CRITICAL")
        self.assertEqual(action_crit, "BLOCK_AND_ESCALATE_MLRO")

        tier_high, _ = classify_risk_tier("BIS_EL", 1.0, True)
        self.assertEqual(tier_high, "HIGH")

        tier_uvl, _ = classify_risk_tier("BIS_UVL", 0.95, False)
        self.assertEqual(tier_uvl, "MEDIUM")

        tier_fuzzy_med, _ = classify_risk_tier("OFAC_SDN", 0.84, False)
        self.assertEqual(tier_fuzzy_med, "MEDIUM")

    def test_trigram_index_catches_typos_and_aliases_over_large_corpus(self) -> None:
        records = [
            SanctionsRecord(
                source="ofac_sdn",
                source_name="US Treasury OFAC SDN List",
                list_code="OFAC_SDN",
                entity_id="36",
                primary_name="AEROCARIBBEAN AIRLINES",
                entity_type="entity",
                programs=["CUBA"],
                aliases=["AERO-CARIBBEAN"],
                country="CUBA",
            ),
            SanctionsRecord(
                source="us_trade_csl",
                source_name="Entity List (EL) - Bureau of Industry and Security",
                list_code="BIS_EL",
                entity_id="EL-100",
                primary_name="Gazprom Neft PJSC",
                entity_type="entity",
                programs=["RUSSIA-EO14024"],
                aliases=["GAZPROM NEFT"],
                country="Russia",
            ),
        ]
        # Pad >500 synthetic records to trigger the inverted token + trigram candidate prefilter.
        for i in range(520):
            records.append(
                SanctionsRecord(
                    source="ofac_sdn",
                    source_name="US Treasury OFAC SDN List",
                    list_code="OFAC_SDN",
                    entity_id=f"SYN-{i}",
                    primary_name=f"Synthetic Maritime Holdings {i} Ltd",
                    entity_type="entity",
                    programs=["NPWMD"],
                )
            )

        idx = SanctionsSearchIndex(records)

        # Typo on primary name ("Aerocaribean" missing one 'b')
        hits_typo = idx.search("Aerocaribean Airlines", min_similarity=0.80)
        self.assertTrue(hits_typo)
        self.assertEqual(hits_typo[0].entity_id, "36")
        self.assertEqual(hits_typo[0].risk_tier, "CRITICAL")
        self.assertGreater(hits_typo[0].jaro_winkler_score, 0.95)

        # Alias + legal suffix match
        hits_alias = idx.search("Aero-Caribbean LLC", min_similarity=0.82)
        self.assertTrue(hits_alias)
        self.assertEqual(hits_alias[0].entity_id, "36")
        self.assertEqual(hits_alias[0].matched_on, "alias:AERO-CARIBBEAN")

        # Clean unrelated company returns zero hits
        hits_clean = idx.search("Pacific Northwest Coffee Roasters Inc.", min_similarity=0.82)
        self.assertEqual(hits_clean, [])


if __name__ == "__main__":
    unittest.main()
