"""Unit tests for MCP JSON-RPC 2.0 server, CLI entrypoint, and Apify .actor schema compliance."""

from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict

_PROJECT_ROOT = str(Path(__file__).resolve().parent.parent)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from src.billing import PPE_PRICES_MICRO_USD
from src.engine import SanctionsRadarEngine
from src.main import run_cli
from src.mcp_server import SanctionsKybMcpServer

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ACTOR_DIR = PROJECT_ROOT / ".actor"
FIXED_NOW = datetime(2026, 12, 7, 12, 0, 0, tzinfo=timezone.utc)


class _MockFetcher:
    def __init__(self) -> None:
        self._responses: Dict[str, str] = {
            "sdn.csv": '36,"AEROCARIBBEAN AIRLINES",-0- ,"CUBA",-0- ,-0- ,-0- ,-0- ,-0- ,-0- ,-0- ,-0- \r\n',
            "alt.csv": '36,12,"aka","AERO-CARIBBEAN",-0- \r\n',
            "CONS_PRIM.CSV": '17001,"GAZPROM NEFT","Entity","SSI",-0- ,-0- ,-0- ,-0- ,-0- ,-0- ,-0- ,-0- \r\n',
            "CONS_ALT.CSV": '17001,201,"aka","GAZPROM NEFT PJSC",-0- \r\n',
            "consolidated.csv": "_id,source,entity_number,type,programs,name\n",
        }

    def get_text(self, url: str) -> str:
        for key, body in self._responses.items():
            if key in url:
                return body
        return ""


class TestMcpCliAndSchemas(unittest.TestCase):
    def _make_engine(self) -> SanctionsRadarEngine:
        return SanctionsRadarEngine(fetcher=_MockFetcher(), now_provider=lambda: FIXED_NOW)

    def test_mcp_protocol_end_to_end_over_stdio(self) -> None:
        server = SanctionsKybMcpServer(engine=self._make_engine())

        requests = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
            {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}},
            {"jsonrpc": "2.0", "id": 2, "method": "ping"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/list"},
            {
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {"name": "list_supported_sources", "arguments": {}},
            },
            {
                "jsonrpc": "2.0",
                "id": 5,
                "method": "tools/call",
                "params": {
                    "name": "screen_entities",
                    "arguments": {
                        "entities": ["Aerocaribbean Airlines", "Clean Corp LLC"],
                        "min_similarity": 0.82,
                    },
                },
            },
            {
                "jsonrpc": "2.0",
                "id": 6,
                "method": "tools/call",
                "params": {
                    "name": "generate_compliance_audit_brief",
                    "arguments": {"entities": ["Aerocaribbean Airlines"]},
                },
            },
            {"jsonrpc": "2.0", "id": 7, "method": "resources/list"},
            {
                "jsonrpc": "2.0",
                "id": 8,
                "method": "resources/read",
                "params": {"uri": "sanctions-kyb://pricing"},
            },
            {"jsonrpc": "2.0", "id": 9, "method": "unknown/method"},
        ]

        stdin_buf = io.StringIO("\n".join(json.dumps(r) for r in requests) + "\n{bad json\n")
        stdout_buf = io.StringIO()
        server.serve_stdio(stdin=stdin_buf, stdout=stdout_buf)

        lines = [json.loads(line) for line in stdout_buf.getvalue().splitlines() if line.strip()]
        self.assertEqual(len(lines), 10)
        by_id = {msg["id"]: msg for msg in lines if msg.get("id") is not None}

        self.assertEqual(by_id[1]["result"]["serverInfo"]["name"], "ofac-sanctions-kyb-radar-mcp")
        self.assertEqual(by_id[2]["result"], {})
        tool_names = [t["name"] for t in by_id[3]["result"]["tools"]]
        self.assertEqual(
            tool_names,
            ["screen_entities", "generate_compliance_audit_brief", "list_supported_sources"],
        )
        self.assertEqual(len(by_id[4]["result"]["structuredContent"]["sources"]), 3)
        self.assertEqual(by_id[5]["result"]["structuredContent"]["total_entities_screened"], 2)
        self.assertEqual(by_id[5]["result"]["structuredContent"]["risk_breakdown"]["CRITICAL"], 1)
        self.assertIn(
            "# COMPLIANCE_AUDIT_BRIEF",
            by_id[6]["result"]["content"][0]["text"],
        )
        self.assertEqual(len(by_id[7]["result"]["resources"]), 2)
        self.assertIn("PAY_PER_EVENT", by_id[8]["result"]["contents"][0]["text"])
        self.assertEqual(by_id[9]["error"]["code"], -32601)
        self.assertEqual(lines[-1]["error"]["code"], -32700)

    def test_cli_outputs_json_and_compliance_brief_markdown(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            out_json = Path(tmpdir) / "report.json"
            out_md = Path(tmpdir) / "COMPLIANCE_AUDIT_BRIEF.md"
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = run_cli(
                    argv=[
                        "--entities",
                        "Aerocaribbean Airlines,Gazprom Neft",
                        "--output-json",
                        str(out_json),
                        "--output-md",
                        str(out_md),
                    ],
                    engine=self._make_engine(),
                )
            self.assertEqual(rc, 0)
            stdout_data = json.loads(buf.getvalue())
            self.assertEqual(stdout_data["total_entities_screened"], 2)
            self.assertTrue(out_json.is_file())
            self.assertTrue(out_md.is_file())
            brief_text = out_md.read_text(encoding="utf-8")
            self.assertIn("AEROCARIBBEAN AIRLINES", brief_text)
            self.assertIn("GAZPROM NEFT", brief_text)

    def test_apify_actor_schemas_follow_cloud_build_rules(self) -> None:
        required_files = [
            "actor.json",
            "input_schema.json",
            "output_schema.json",
            "dataset_schema.json",
            "pay_per_event_plan.json",
        ]
        for fname in required_files:
            self.assertTrue((ACTOR_DIR / fname).is_file(), f"Missing .actor/{fname}")

        actor = json.loads((ACTOR_DIR / "actor.json").read_text(encoding="utf-8"))
        self.assertEqual(actor["actorSpecification"], 1)
        self.assertRegex(actor["version"], r"^\d+\.\d+$")
        self.assertTrue((ACTOR_DIR / actor["dockerfile"]).is_file())

        input_schema = json.loads((ACTOR_DIR / "input_schema.json").read_text(encoding="utf-8"))
        self.assertEqual(input_schema["type"], "object")
        self.assertEqual(input_schema["schemaVersion"], 1)
        valid_apify_v1_types = {"string", "boolean", "integer", "array", "object"}
        props = input_schema["properties"]
        for name, spec in props.items():
            self.assertIn(spec["type"], valid_apify_v1_types, f"Invalid Apify v1 type on {name}")
            if spec.get("editor") == "stringList":
                self.assertNotIn("items", spec, f"stringList field '{name}' MUST NOT define 'items'")
            if spec.get("editor") == "json":
                self.assertNotIn("items", spec, f"json field '{name}' MUST NOT define 'items'")
        self.assertTrue(props["entities"].get("prefill"))
        self.assertTrue(props["sources"].get("prefill"))

        output_schema = json.loads((ACTOR_DIR / "output_schema.json").read_text(encoding="utf-8"))
        self.assertEqual(output_schema.get("type"), "object")
        self.assertEqual(output_schema.get("actorOutputSchemaVersion"), 1)
        self.assertIn("COMPLIANCE_AUDIT_BRIEF.md", output_schema["properties"]["brief"]["template"])

        dataset_schema = json.loads((ACTOR_DIR / "dataset_schema.json").read_text(encoding="utf-8"))
        self.assertEqual(dataset_schema.get("actorSpecification"), 1)
        self.assertIn("overview", dataset_schema.get("views", {}))

        ppe_plan = json.loads((ACTOR_DIR / "pay_per_event_plan.json").read_text(encoding="utf-8"))
        plan_prices = {ev["eventName"]: ev["priceMicroUsd"] for ev in ppe_plan["events"]}
        self.assertEqual(plan_prices, PPE_PRICES_MICRO_USD)


if __name__ == "__main__":
    unittest.main()
