"""Unit tests for OFAC/Trade.gov CSV parsing, Zero-PII enforcement, deduplication, and engine."""

from __future__ import annotations

import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict

_PROJECT_ROOT = str(Path(__file__).resolve().parent.parent)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from src.engine import SanctionsRadarEngine
from src.fetcher import FetchError
from src.models import ScreeningConfig
from src.sources import (
    parse_ofac_alt_csv,
    parse_ofac_primary_csv,
    parse_trade_csl_csv,
)

FIXED_NOW = datetime(2026, 12, 7, 12, 0, 0, tzinfo=timezone.utc)

SAMPLE_SDN_CSV = "\r\n".join(
    [
        '36,"AEROCARIBBEAN AIRLINES",-0- ,"CUBA",-0- ,-0- ,-0- ,-0- ,-0- ,-0- ,-0- ,-0- ',
        '4238,"MAR AZUL","vessel","CUBA",-0- ,"CL2192","Tug",-0- ,"212","Cuba","Samir de Navegacion S.A.","Vessel email ops@example.com; +53 7 800 1234."',
        '9999,"DOE, John Personal Individual","individual","SDGT",-0- ,-0- ,-0- ,-0- ,-0- ,-0- ,-0- ,"DOB 01 Jan 1970; Passport 12345."',
    ]
)

SAMPLE_ALT_CSV = "\r\n".join(
    [
        '36,12,"aka","AERO-CARIBBEAN",-0- ',
        '9999,13,"aka","JOHN DOE ALIAS",-0- ',
    ]
)

SAMPLE_CONS_PRIM_CSV = (
    '9640,"ABU TEIR, Mohammed","individual","NS-PLC",-0- ,-0- ,-0- ,-0- ,-0- ,-0- ,-0- ,"DOB 1951."\r\n'
    '17001,"GAZPROM NEFT","Entity","SSI",-0- ,-0- ,-0- ,-0- ,-0- ,-0- ,-0- ,"Executive Order 13662 Sectoral Sanctions."\r\n'
)

SAMPLE_CONS_ALT_CSV = '17001,201,"aka","GAZPROM NEFT PJSC",-0- \r\n'

SAMPLE_TRADE_CSL_CSV = "\n".join(
    [
        "_id,source,entity_number,type,programs,name,title,addresses,federal_register_notice,start_date,end_date,standard_order,license_requirement,license_policy,call_sign,vessel_type,gross_tonnage,gross_registered_tonnage,vessel_flag,vessel_owner,remarks,source_list_url,alt_names,citizenships,dates_of_birth,nationalities,places_of_birth,source_information_url,ids",
        'id-sdn-dup,"Specially Designated Nationals (SDN) - Treasury Department",36,Entity,CUBA,AEROCARIBBEAN AIRLINES,,"Havana, Cuba",,,,,,,,,,,,,https://sanctionssearch.ofac.treas.gov/,AERO-CARIBBEAN,,,,,,,',
        'id-bis-1,"Entity List (EL) - Bureau of Industry and Security",EL-88,Entity,BIS,Shenzhen Horizon Tech Co. Ltd.,,"100 Science Park, Shenzhen, China",89 FR 12345,,,,For all items subject to the EAR,Presumption of denial,,,,,,,Control note; contact: compliance@example.org,https://www.bis.gov/regulations/ear/744,Horizon Tech,,,,,,,',
        'id-ind-1,"Entity List (EL) - Bureau of Industry and Security",EL-99,,,Individual Person Hidden,,"1 Road, City",,,,,,,,,,,,,DOB 1980,https://www.bis.gov/,,Iranian,1980-01-01,Iranian,Tehran,,',
    ]
)


class _StubFetcher:
    def __init__(self, responses: Dict[str, object]) -> None:
        self._responses = responses

    def get_text(self, url: str) -> str:
        for key, val in self._responses.items():
            if key in url:
                if isinstance(val, Exception):
                    raise val
                return str(val)
        return ""


class TestSourcesAndEngine(unittest.TestCase):
    def test_ofac_parser_excludes_individuals_and_scrubs_pii(self) -> None:
        aliases = parse_ofac_alt_csv(SAMPLE_ALT_CSV)
        recs, raw_cnt, alias_cnt = parse_ofac_primary_csv(
            SAMPLE_SDN_CSV,
            source_id="ofac_sdn",
            list_code="OFAC_SDN",
            aliases_by_id=aliases,
        )
        self.assertEqual(raw_cnt, 3)
        self.assertEqual(len(recs), 2)  # Individual excluded!
        self.assertEqual(alias_cnt, 1)
        self.assertEqual(recs[0].primary_name, "AEROCARIBBEAN AIRLINES")
        self.assertEqual(recs[0].aliases, ["AERO-CARIBBEAN"])
        self.assertEqual(recs[1].entity_type, "vessel")
        self.assertEqual(recs[1].vessel_call_sign, "CL2192")
        self.assertNotIn("ops@example.com", recs[1].remarks)
        self.assertIn("[REDACTED_EMAIL]", recs[1].remarks)

    def test_trade_csl_parser_excludes_individuals_with_dob(self) -> None:
        recs, raw_cnt, _ = parse_trade_csl_csv(SAMPLE_TRADE_CSL_CSV)
        self.assertEqual(raw_cnt, 3)
        self.assertEqual(len(recs), 2)
        names = [r.primary_name for r in recs]
        self.assertNotIn("Individual Person Hidden", names)
        bis_rec = [r for r in recs if r.list_code == "BIS_EL"][0]
        self.assertEqual(bis_rec.country, "China")
        self.assertIn("[REDACTED_EMAIL]", bis_rec.remarks)

    def test_engine_end_to_end_dedup_partial_degradation_and_budget_stop(self) -> None:
        fetcher = _StubFetcher(
            {
                "sdn.csv": SAMPLE_SDN_CSV,
                "alt.csv": SAMPLE_ALT_CSV,
                "CONS_PRIM.CSV": SAMPLE_CONS_PRIM_CSV,
                "CONS_ALT.CSV": SAMPLE_CONS_ALT_CSV,
                "consolidated.csv": SAMPLE_TRADE_CSL_CSV,
            }
        )
        engine = SanctionsRadarEngine(fetcher=fetcher, now_provider=lambda: FIXED_NOW)
        cfg = ScreeningConfig.from_input(
            {
                "entities": [
                    "Aerocaribbean Airlines",
                    "Gazprom Neft",
                    "Shenzhen Horizon Tech",
                    "Acme Clean Logistics Inc.",
                ],
                "minSimilarityPct": 82,
            }
        )
        res = engine.run(cfg)

        # Duplicate SDN row inside consolidated.csv should be skipped because ofac_sdn succeeded!
        # 2 from ofac_sdn + 1 from ofac_cons + 1 from us_trade_csl = 4
        self.assertEqual(res.total_records_indexed, 4)
        self.assertEqual(res.total_entities_screened, 4)
        self.assertEqual(res.risk_breakdown["CRITICAL"], 1)  # Aerocaribbean Airlines
        self.assertEqual(res.risk_breakdown["HIGH"], 2)      # Gazprom Neft + Shenzhen Horizon Tech
        self.assertEqual(res.risk_breakdown["CLEAR"], 1)     # Acme Clean Logistics Inc.
        self.assertFalse(res.budget_stopped)

        # Billing: start ($0.005) + 3 lists ($0.030) + 4 entities ($0.016) = $0.051
        self.assertEqual(res.billing["total_micro_usd"], 51_000)
        self.assertIn("# COMPLIANCE_AUDIT_BRIEF", res.markdown_brief)
        self.assertIn("BLOCK_AND_ESCALATE_MLRO", res.markdown_brief)

        # Partial degradation: ofac_sdn fails -> us_trade_csl retains OFAC_SDN fallback!
        degraded_fetcher = _StubFetcher(
            {
                "sdn.csv": FetchError("HTTP 503 upstream"),
                "alt.csv": SAMPLE_ALT_CSV,
                "CONS_PRIM.CSV": SAMPLE_CONS_PRIM_CSV,
                "CONS_ALT.CSV": SAMPLE_CONS_ALT_CSV,
                "consolidated.csv": SAMPLE_TRADE_CSL_CSV,
            }
        )
        degraded_engine = SanctionsRadarEngine(
            fetcher=degraded_fetcher, now_provider=lambda: FIXED_NOW
        )
        degraded_res = degraded_engine.run(cfg)
        self.assertEqual(degraded_res.source_stats[0].status, "error")
        self.assertEqual(degraded_res.billing["events"]["sanctions-list-sync"], 2)
        self.assertEqual(degraded_res.risk_breakdown["CRITICAL"], 1)

        # Finite budget soft-stop: $0.019 allows start ($0.005) + 1 list ($0.010) + 1 entity ($0.004)
        budget_cfg = ScreeningConfig.from_input(
            {
                "entities": ["Aerocaribbean Airlines", "MAR AZUL"],
                "sources": ["ofac_sdn"],
                "maxBudgetUsd": 0.019,
            }
        )
        budget_res = engine.run(budget_cfg)
        self.assertTrue(budget_res.budget_stopped)
        self.assertEqual(budget_res.total_entities_screened, 1)
        self.assertEqual(budget_res.billing["total_micro_usd"], 19_000)


if __name__ == "__main__":
    unittest.main()
