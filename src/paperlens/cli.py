"""Command line interface for the PaperLens scaffold."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Sequence

from paperlens import __version__
from paperlens.config import DEFAULT_LIBRARY_DIR
from paperlens.exports import EXPORT_FORMATS, export_paper
from paperlens.fetchers import fetch_paper
from paperlens.library import add_paper, get_paper, ingest_pdf, init_library, list_papers
from paperlens.llm import check_llm_config
from paperlens.parsers import parse_paper
from paperlens.reading import generate_reading
from paperlens.resolvers import dumps_resolved, resolve_input
from paperlens.rubrics import check_rubric, list_rubrics
from paperlens.search import query_library
from paperlens.schemas import SCHEMA_NAMES, supported_depths, supported_profiles


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="paperlens",
        description="Auditable paper-reading assistant.",
    )
    parser.add_argument("--version", action="version", version=f"paperlens {__version__}")

    subparsers = parser.add_subparsers(dest="command")

    init_parser = subparsers.add_parser("init", help="Initialize a local PaperLens library.")
    init_parser.add_argument(
        "--library",
        type=Path,
        default=DEFAULT_LIBRARY_DIR,
        help="Library directory to initialize.",
    )

    add_parser = subparsers.add_parser("add", help="Add a paper record from metadata.")
    add_parser.add_argument("--library", type=Path, default=DEFAULT_LIBRARY_DIR)
    add_parser.add_argument("--resolve", default="", help="Resolve metadata from an arXiv ID/URL, DOI/URL, or title.")
    add_parser.add_argument("--title", default="", help="Paper title.")
    add_parser.add_argument("--arxiv", default="", help="arXiv ID.")
    add_parser.add_argument("--doi", default="", help="DOI.")
    add_parser.add_argument("--url", default="", help="Source URL.")
    add_parser.add_argument("--pdf-url", default="", help="PDF URL.")
    add_parser.add_argument("--abstract", default="", help="Paper abstract.")
    add_parser.add_argument("--author", action="append", default=[], help="Author name.")
    add_parser.add_argument("--venue", default="", help="Publication venue.")
    add_parser.add_argument("--year", default="", help="Publication year.")
    add_parser.add_argument("--publisher", default="", help="Publisher.")
    add_parser.add_argument("--tag", action="append", default=[], help="Tag to attach.")
    add_parser.add_argument("--json", action="store_true", help="Print machine-readable JSON.")

    ingest_parser = subparsers.add_parser("ingest", help="Ingest a local PDF.")
    ingest_parser.add_argument("--library", type=Path, default=DEFAULT_LIBRARY_DIR)
    ingest_parser.add_argument("--pdf", type=Path, required=True, help="Path to a local PDF.")
    ingest_parser.add_argument("--title", default=None, help="Paper title. Defaults to PDF stem.")
    ingest_parser.add_argument("--arxiv", default="", help="arXiv ID.")
    ingest_parser.add_argument("--doi", default="", help="DOI.")
    ingest_parser.add_argument("--url", default="", help="Source URL.")
    ingest_parser.add_argument("--tag", action="append", default=[], help="Tag to attach.")
    ingest_parser.add_argument(
        "--no-copy",
        action="store_true",
        help="Reference the PDF instead of copying it into the library.",
    )
    ingest_parser.add_argument("--json", action="store_true", help="Print machine-readable JSON.")

    fetch_parser = subparsers.add_parser("fetch", help="Resolve and download a remote paper PDF.")
    fetch_parser.add_argument("input", help="arXiv ID/URL, DOI/URL, title, or direct PDF URL.")
    fetch_parser.add_argument("--library", type=Path, default=DEFAULT_LIBRARY_DIR)
    fetch_parser.add_argument("--title", default="", help="Override paper title.")
    fetch_parser.add_argument("--tag", action="append", default=[], help="Tag to attach.")
    fetch_parser.add_argument(
        "--parse",
        action="store_true",
        help="Parse the paper after fetching.",
    )
    fetch_parser.add_argument(
        "--read",
        action="store_true",
        help="Generate reading artifacts after fetching. Implies --parse.",
    )
    fetch_parser.add_argument(
        "--backend",
        choices=["auto", "basic", "pymupdf", "docling", "docling-ocr"],
        default="auto",
        help="Parser backend to use with --parse or --read.",
    )
    fetch_parser.add_argument(
        "--mode",
        choices=["quick", "standard", "deep"],
        default="quick",
        help="Reading mode to use with --read.",
    )
    fetch_parser.add_argument(
        "--profile",
        choices=supported_profiles(),
        default="default",
        help="Analysis profile to use with --read.",
    )
    fetch_parser.add_argument("--venue", default="", help="Reviewer rubric venue or family ID.")
    fetch_parser.add_argument("--confidential", action="store_true", help="Mark reading artifacts as confidential.")
    fetch_parser.add_argument("--json", action="store_true", help="Print machine-readable JSON.")

    list_parser = subparsers.add_parser("list", help="List papers in a library.")
    list_parser.add_argument("--library", type=Path, default=DEFAULT_LIBRARY_DIR)
    list_parser.add_argument("--json", action="store_true", help="Print machine-readable JSON.")

    resolve_parser = subparsers.add_parser("resolve", help="Resolve paper metadata from an input.")
    resolve_parser.add_argument("input", help="arXiv ID/URL, DOI/URL, or title.")
    resolve_parser.add_argument("--json", action="store_true", help="Print machine-readable JSON.")

    parse_parser = subparsers.add_parser("parse", help="Parse an ingested paper source.")
    parse_parser.add_argument("--library", type=Path, default=DEFAULT_LIBRARY_DIR)
    parse_parser.add_argument("--paper", required=True, help="Paper ID to parse.")
    parse_parser.add_argument(
        "--backend",
        choices=["auto", "basic", "pymupdf", "docling", "docling-ocr"],
        default="auto",
        help="Parser backend to use.",
    )
    parse_parser.add_argument("--json", action="store_true", help="Print machine-readable JSON.")

    read_parser = subparsers.add_parser("read", help="Generate reading artifacts.")
    read_parser.add_argument("--library", type=Path, default=DEFAULT_LIBRARY_DIR)
    read_parser.add_argument("--paper", required=True, help="Paper ID to read.")
    read_parser.add_argument(
        "--mode",
        choices=["quick", "standard", "deep"],
        default="quick",
        help="Reading mode.",
    )
    read_parser.add_argument(
        "--profile",
        choices=supported_profiles(),
        default="default",
        help="Analysis profile.",
    )
    read_parser.add_argument(
        "--confidential",
        action="store_true",
        help="Mark generated reading artifacts as confidential.",
    )
    read_parser.add_argument("--venue", default="", help="Reviewer rubric venue or family ID.")
    read_parser.add_argument(
        "--generator",
        choices=["offline", "llm"],
        default="offline",
        help="Reading generator to use.",
    )
    read_parser.add_argument("--json", action="store_true", help="Print machine-readable JSON.")

    query_parser = subparsers.add_parser("query", help="Search the local PaperLens library.")
    query_parser.add_argument("query", help="Search query.")
    query_parser.add_argument("--library", type=Path, default=DEFAULT_LIBRARY_DIR)
    query_parser.add_argument("--limit", type=int, default=10)
    query_parser.add_argument(
        "--include-confidential",
        action="store_true",
        help="Include confidential paper cards in search results.",
    )
    query_parser.add_argument("--json", action="store_true", help="Print machine-readable JSON.")

    export_parser = subparsers.add_parser("export", help="Export paper artifacts.")
    export_parser.add_argument("--library", type=Path, default=DEFAULT_LIBRARY_DIR)
    export_parser.add_argument("--paper", required=True, help="Paper ID to export.")
    export_parser.add_argument("--format", choices=EXPORT_FORMATS, required=True)
    export_parser.add_argument("--output", type=Path, default=None, help="Optional output file.")

    rubrics_parser = subparsers.add_parser("rubrics", help="Inspect reviewer rubric registry.")
    rubrics_subparsers = rubrics_parser.add_subparsers(dest="rubrics_command")
    rubrics_list = rubrics_subparsers.add_parser("list", help="List available rubric scaffolds.")
    rubrics_list.add_argument("--json", action="store_true", help="Print machine-readable JSON.")
    rubrics_check = rubrics_subparsers.add_parser("check", help="Check a venue rubric scaffold.")
    rubrics_check.add_argument("--venue", required=True, help="Venue or family rubric ID.")
    rubrics_check.add_argument("--json", action="store_true", help="Print machine-readable JSON.")

    llm_parser = subparsers.add_parser("llm", help="Inspect LLM configuration.")
    llm_subparsers = llm_parser.add_subparsers(dest="llm_command")
    llm_check = llm_subparsers.add_parser("check", help="Check LLM environment configuration.")
    llm_check.add_argument("--json", action="store_true", help="Print machine-readable JSON.")

    modes_parser = subparsers.add_parser("modes", help="List supported depths and profiles.")
    modes_parser.add_argument("--json", action="store_true", help="Print machine-readable JSON.")

    schema_parser = subparsers.add_parser("schemas", help="List planned schema names.")
    schema_parser.add_argument("--json", action="store_true", help="Print machine-readable JSON.")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "init":
        return _init_library(args.library)
    if args.command == "add":
        return _add_paper(args)
    if args.command == "ingest":
        return _ingest_pdf(args)
    if args.command == "fetch":
        return _fetch_paper(args)
    if args.command == "list":
        return _list_papers(args.library, as_json=args.json)
    if args.command == "resolve":
        return _resolve(args.input, as_json=args.json)
    if args.command == "parse":
        return _parse_paper(args.library, paper_id=args.paper, backend=args.backend, as_json=args.json)
    if args.command == "read":
        return _read_paper(args)
    if args.command == "query":
        return _query_library(args)
    if args.command == "export":
        return _export_paper(args)
    if args.command == "rubrics":
        return _rubrics(args)
    if args.command == "llm":
        return _llm(args)
    if args.command == "modes":
        return _print_modes(as_json=args.json)
    if args.command == "schemas":
        return _print_schemas(as_json=args.json)

    parser.print_help()
    return 0


def _init_library(library: Path) -> int:
    init_library(library)
    print(f"Initialized PaperLens library at {library}")
    return 0


def _add_paper(args: argparse.Namespace) -> int:
    try:
        resolved = resolve_input(args.resolve) if args.resolve else None
        title = args.title or (resolved.title if resolved else "")
        record, created = add_paper(
            args.library,
            title=title,
            arxiv_id=args.arxiv or (resolved.arxiv_id if resolved else ""),
            doi=args.doi or (resolved.doi if resolved else ""),
            url=args.url or (resolved.url if resolved else ""),
            pdf_url=args.pdf_url or (resolved.pdf_url if resolved else ""),
            abstract=args.abstract or (resolved.abstract if resolved else ""),
            authors=args.author or (resolved.authors if resolved else []),
            venue=args.venue or (resolved.venue if resolved else ""),
            year=args.year or (resolved.year if resolved else ""),
            publisher=args.publisher or (resolved.publisher if resolved else ""),
            tags=args.tag,
        )
    except (OSError, ValueError) as exc:
        print(f"Error: {exc}")
        return 2
    return _print_record_result(record.to_dict(), created=created, as_json=args.json)


def _ingest_pdf(args: argparse.Namespace) -> int:
    try:
        record, created = ingest_pdf(
            args.library,
            pdf=args.pdf,
            title=args.title,
            arxiv_id=args.arxiv,
            doi=args.doi,
            url=args.url,
            tags=args.tag,
            copy_pdf=not args.no_copy,
        )
    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}")
        return 2
    return _print_record_result(record.to_dict(), created=created, as_json=args.json)


def _fetch_paper(args: argparse.Namespace) -> int:
    try:
        result = fetch_paper(
            args.library,
            args.input,
            title=args.title,
            tags=args.tag,
        )
        outputs: list[str] = []
        parse_result = None
        read_result = None
        if args.parse or args.read:
            parse_result = parse_paper(args.library, result.record, backend=args.backend)
            if parse_result.status not in {"ok", "partial"}:
                raise ValueError("; ".join(parse_result.warnings) or "parse failed")
        if args.read:
            read_result = generate_reading(
                args.library,
                result.record,
                mode=args.mode,
                profile=args.profile,
                confidential=args.confidential,
                venue=args.venue,
            )
            outputs = read_result.outputs
    except (OSError, ValueError) as exc:
        print(f"Error: {exc}")
        return 2

    payload = {
        "created": result.created,
        "paper": result.record.to_dict(),
        "pdf_url": result.pdf_url,
        "resolved": result.resolved.to_dict(),
        "parse": None
        if parse_result is None
        else {
            "status": parse_result.status,
            "backend": parse_result.backend,
            "warnings": parse_result.warnings,
        },
        "read": None
        if read_result is None
        else {
            "mode": read_result.mode,
            "status": read_result.status,
            "outputs": outputs,
            "warnings": read_result.warnings,
        },
    }
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        action = "Fetched" if result.created else "Already exists"
        print(f"{action}: {result.record.paper_id} | {result.record.title}")
        print(f"PDF: {result.pdf_url}")
        if parse_result is not None:
            print(f"Parsed: {parse_result.status} ({parse_result.backend})")
        if read_result is not None:
            print(f"Generated {read_result.mode} reading")
            for output in outputs:
                print(f"- {output}")
    return 0


def _list_papers(library: Path, *, as_json: bool) -> int:
    records = [record.to_dict() for record in list_papers(library)]
    if as_json:
        print(json.dumps({"papers": records}, ensure_ascii=False, indent=2))
        return 0
    if not records:
        print("No papers found.")
        return 0
    for record in records:
        bits = [record["paper_id"], record["title"]]
        if record.get("arxiv_id"):
            bits.append(f"arXiv:{record['arxiv_id']}")
        if record.get("doi"):
            bits.append(f"doi:{record['doi']}")
        print(" | ".join(bits))
    return 0


def _resolve(value: str, *, as_json: bool) -> int:
    try:
        paper = resolve_input(value)
    except (OSError, ValueError) as exc:
        print(f"Error: {exc}")
        return 2
    if as_json:
        print(dumps_resolved(paper), end="")
    else:
        print(f"Source: {paper.source}")
        print(f"Title: {paper.title or 'not found'}")
        print(f"arXiv: {paper.arxiv_id or 'not found'}")
        print(f"DOI: {paper.doi or 'not found'}")
        print(f"URL: {paper.url or 'not found'}")
        print(f"PDF: {paper.pdf_url or 'not found'}")
        if paper.authors:
            print("Authors: " + ", ".join(paper.authors))
    return 0


def _parse_paper(library: Path, *, paper_id: str, backend: str, as_json: bool) -> int:
    try:
        record = get_paper(library, paper_id)
        result = parse_paper(library, record, backend=backend)
    except KeyError as exc:
        print(f"Error: {exc}")
        return 2
    except ValueError as exc:
        print(f"Error: {exc}")
        return 2
    payload = {
        "paper_id": record.paper_id,
        "status": result.status,
        "backend": result.backend,
        "warnings": result.warnings,
    }
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(f"Parsed {record.paper_id}: {result.status} ({result.backend})")
        for warning in result.warnings:
            print(f"Warning: {warning}")
    return 0 if result.status in {"ok", "partial"} else 2


def _read_paper(args: argparse.Namespace) -> int:
    try:
        record = get_paper(args.library, args.paper)
        result = generate_reading(
            args.library,
            record,
            mode=args.mode,
            profile=args.profile,
            confidential=args.confidential,
            generator=args.generator,
            venue=args.venue,
        )
    except (KeyError, FileNotFoundError, RuntimeError, ValueError) as exc:
        print(f"Error: {exc}")
        return 2
    payload = {
        "paper_id": record.paper_id,
        "mode": result.mode,
        "status": result.status,
        "outputs": result.outputs,
        "warnings": result.warnings,
    }
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(f"Generated {result.mode} reading for {record.paper_id}")
        for output in result.outputs:
            print(f"- {output}")
        for warning in result.warnings:
            print(f"Warning: {warning}")
    return 0


def _query_library(args: argparse.Namespace) -> int:
    results = query_library(
        args.library,
        args.query,
        limit=args.limit,
        include_confidential=args.include_confidential,
    )
    payload = [result.to_dict() for result in results]
    if args.json:
        print(json.dumps({"results": payload}, ensure_ascii=False, indent=2))
    elif not payload:
        print("No matching papers found.")
    else:
        for item in payload:
            print(f"{item['paper_id']} | score={item['score']} | {item['title']} | {item['reason']}")
    return 0


def _export_paper(args: argparse.Namespace) -> int:
    try:
        record = get_paper(args.library, args.paper)
        content = export_paper(args.library, record, fmt=args.format)
    except (KeyError, ValueError, json.JSONDecodeError) as exc:
        print(f"Error: {exc}")
        return 2
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(content, encoding="utf-8")
    else:
        print(content, end="")
    return 0


def _rubrics(args: argparse.Namespace) -> int:
    if args.rubrics_command == "list":
        payload = list_rubrics()
        if args.json:
            print(json.dumps({"rubrics": payload}, ensure_ascii=False, indent=2))
        else:
            for rubric in payload:
                print(
                    f"{rubric['rubric_id']} | family={rubric['family']} | "
                    f"stale_after_days={rubric['stale_after_days']}"
                )
        return 0
    if args.rubrics_command == "check":
        payload = check_rubric(args.venue)
        if args.json:
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        else:
            print(f"{payload.get('venue_name', args.venue)}: {payload['status']}")
            print(payload["message"])
        return 0 if payload["status"] != "unknown" else 2
    print("Error: expected rubrics subcommand: list or check")
    return 2


def _llm(args: argparse.Namespace) -> int:
    if args.llm_command != "check":
        print("Error: expected llm subcommand: check")
        return 2
    payload = check_llm_config()
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(f"Provider: {payload['provider']}")
        print(f"Model configured: {payload['model_configured']}")
        print(f"API key configured: {payload['api_key_configured']}")
        print(f"Configured: {payload['configured']}")
        if payload["missing"]:
            print("Missing: " + ", ".join(payload["missing"]))
    return 0 if payload["configured"] else 2


def _print_record_result(record: dict, *, created: bool, as_json: bool) -> int:
    if as_json:
        print(json.dumps({"created": created, "paper": record}, ensure_ascii=False, indent=2))
    else:
        action = "Added" if created else "Already exists"
        print(f"{action}: {record['paper_id']} | {record['title']}")
    return 0


def _print_modes(*, as_json: bool) -> int:
    payload = {
        "depths": supported_depths(),
        "profiles": supported_profiles(),
    }
    if as_json:
        print(json.dumps(payload, indent=2))
    else:
        print("Depths:")
        for depth in payload["depths"]:
            print(f"- {depth}")
        print("Profiles:")
        for profile in payload["profiles"]:
            print(f"- {profile}")
    return 0


def _print_schemas(*, as_json: bool) -> int:
    if as_json:
        print(json.dumps({"schemas": SCHEMA_NAMES}, indent=2))
    else:
        for name in SCHEMA_NAMES:
            print(name)
    return 0
