"""Apify Actor and local CLI entrypoint for OFAC Sanctions & Trade Compliance KYB Radar."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, Optional, Sequence

from src.engine import SanctionsRadarEngine
from src.mcp_server import run_mcp_http, run_mcp_stdio
from src.models import SUPPORTED_ENTITY_TYPES, SUPPORTED_SOURCES, ScreeningConfig


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ofac-sanctions-kyb-radar-mcp",
        description=(
            "Screen corporate, vessel, and aircraft entities against official US Treasury "
            "OFAC SDN, OFAC Non-SDN Consolidated, and US Trade.gov Consolidated Screening Lists."
        ),
    )
    parser.add_argument(
        "--entities",
        type=str,
        default=None,
        help="Comma-separated corporate/vessel/aircraft entity names to screen.",
    )
    parser.add_argument(
        "--sources",
        type=str,
        default=",".join(SUPPORTED_SOURCES),
        help=f"Comma-separated sources: {','.join(SUPPORTED_SOURCES)}.",
    )
    parser.add_argument(
        "--entity-types",
        type=str,
        default=",".join(SUPPORTED_ENTITY_TYPES),
        help=f"Comma-separated allowed B2B entity types: {','.join(SUPPORTED_ENTITY_TYPES)}.",
    )
    parser.add_argument(
        "--no-aliases",
        action="store_true",
        help="Disable fetching OFAC ALT/CONS_ALT alias feeds.",
    )
    parser.add_argument(
        "--countries",
        type=str,
        default="",
        help="Optional comma-separated country/jurisdiction filter.",
    )
    parser.add_argument(
        "--programs",
        type=str,
        default="",
        help="Optional comma-separated sanctions program filter.",
    )
    parser.add_argument(
        "--min-similarity",
        type=float,
        default=0.82,
        help="Minimum fuzzy composite similarity threshold (0.50-1.00 or 50-100).",
    )
    parser.add_argument(
        "--max-matches-per-entity",
        type=int,
        default=10,
        help="Maximum ranked matches to return per entity (1-50).",
    )
    parser.add_argument(
        "--no-clear-in-dataset",
        action="store_true",
        help="Exclude CLEAR disposition items from dataset output.",
    )
    parser.add_argument(
        "--max-budget-usd",
        type=float,
        default=None,
        help="Optional finite PPE budget cap in USD.",
    )
    parser.add_argument(
        "--format",
        choices=("json", "markdown"),
        default="json",
        help="Stdout format for local CLI execution.",
    )
    parser.add_argument(
        "--output-json",
        type=str,
        default=None,
        help="Optional file path to write the full JSON screening report.",
    )
    parser.add_argument(
        "--output-md",
        type=str,
        default=None,
        help="Optional file path to write COMPLIANCE_AUDIT_BRIEF.md.",
    )
    parser.add_argument(
        "--mcp",
        action="store_true",
        help="Run as a JSON-RPC 2.0 stdio Model Context Protocol (MCP) server.",
    )
    parser.add_argument(
        "--mcp-http",
        action="store_true",
        help="Run as a Hosted JSON-RPC 2.0 HTTP MCP server (default 127.0.0.1:8080).",
    )
    parser.add_argument(
        "--http-host",
        type=str,
        default="127.0.0.1",
        help="Bind host for --mcp-http mode.",
    )
    parser.add_argument(
        "--http-port",
        type=int,
        default=8080,
        help="Bind port for --mcp-http mode.",
    )
    return parser


def _config_from_cli_args(args: argparse.Namespace) -> ScreeningConfig:
    raw: Dict[str, Any] = {
        "sources": args.sources,
        "entity_types": args.entity_types,
        "include_aliases": not args.no_aliases,
        "countries": args.countries,
        "programs": args.programs,
        "min_similarity": args.min_similarity,
        "max_matches_per_entity": args.max_matches_per_entity,
        "include_clear_in_dataset": not args.no_clear_in_dataset,
    }
    if args.entities is not None:
        raw["entities"] = args.entities
    if args.max_budget_usd is not None:
        raw["max_budget_usd"] = args.max_budget_usd

    return ScreeningConfig.from_input(
        raw,
        env_max_charge_usd=os.environ.get("ACTOR_MAX_TOTAL_CHARGE_USD"),
    )


def run_cli(
    argv: Optional[Sequence[str]] = None,
    engine: Optional[SanctionsRadarEngine] = None,
) -> int:
    """Execute the standalone CLI or MCP stdio server."""
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    if args.mcp:
        return run_mcp_stdio(engine=engine)
    if args.mcp_http:
        return run_mcp_http(host=args.http_host, port=args.http_port, engine=engine)

    config = _config_from_cli_args(args)
    active_engine = engine or SanctionsRadarEngine()
    result = active_engine.run(config)
    summary = result.to_summary_dict()

    if args.output_json:
        out_json = Path(args.output_json)
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(
            json.dumps(summary, indent=2, ensure_ascii=True) + "\n",
            encoding="utf-8",
        )

    if args.output_md:
        out_md = Path(args.output_md)
        out_md.parent.mkdir(parents=True, exist_ok=True)
        out_md.write_text(result.markdown_brief, encoding="utf-8")

    if args.format == "markdown":
        sys.stdout.write(result.markdown_brief)
    else:
        sys.stdout.write(json.dumps(summary, indent=2, ensure_ascii=True) + "\n")
    sys.stdout.flush()
    return 0


async def run_apify_actor() -> None:
    """Run inside the Apify platform runtime with PPE charging and Dataset/KV outputs."""
    from apify import Actor  # type: ignore[import-not-found]

    async with Actor:
        if os.environ.get("APIFY_META_ORIGIN", "").strip().upper() == "STANDBY":
            standby_port = int(os.environ.get("ACTOR_STANDBY_PORT", "8080"))
            Actor.log.info(
                f"Starting OFAC Sanctions KYB Radar Hosted MCP HTTP server on 0.0.0.0:{standby_port}"
            )
            await asyncio.to_thread(
                run_mcp_http, "0.0.0.0", standby_port, SanctionsRadarEngine()
            )
            return

        raw_input = await Actor.get_input() or {}
        config = ScreeningConfig.from_input(
            raw_input,
            env_max_charge_usd=os.environ.get("ACTOR_MAX_TOTAL_CHARGE_USD"),
        )
        engine = SanctionsRadarEngine()
        result = await asyncio.to_thread(engine.run, config)

        charge_fn = getattr(Actor, "charge", None)
        if callable(charge_fn):
            for event_name, count in result.billing.get("events", {}).items():
                if count > 0:
                    try:
                        await charge_fn(event_name=event_name, count=int(count))
                    except Exception as exc:  # pragma: no cover - platform SDK fallback
                        Actor.log.warning(
                            f"PPE charge warning for {event_name} x{count}: {exc}"
                        )

        if result.dataset_items:
            await Actor.push_data(result.dataset_items)

        await Actor.set_value("OUTPUT", result.to_summary_dict())
        await Actor.set_value(
            "COMPLIANCE_AUDIT_BRIEF.md",
            result.markdown_brief,
            content_type="text/markdown",
        )
        Actor.log.info(
            f"Completed OFAC KYB Screening run: screened={result.total_entities_screened}, "
            f"indexed={result.total_records_indexed}, hits={result.total_hits}, "
            f"total_usd={result.billing.get('total_usd')}"
        )


def _should_use_apify_runtime(argv: Sequence[str]) -> bool:
    if argv:
        return False
    if os.environ.get("APIFY_IS_AT_HOME", "").strip().lower() in ("1", "true", "yes"):
        return True
    try:
        import apify  # noqa: F401  # type: ignore[import-not-found]
    except ImportError:
        return False
    return bool(os.environ.get("APIFY_DEFAULT_KEY_VALUE_STORE_ID"))


def main(argv: Optional[Sequence[str]] = None) -> int:
    effective_argv = list(sys.argv[1:] if argv is None else argv)
    if _should_use_apify_runtime(effective_argv):
        asyncio.run(run_apify_actor())
        return 0
    return run_cli(effective_argv)


if __name__ == "__main__":
    raise SystemExit(main())
