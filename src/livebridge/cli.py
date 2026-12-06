"""Command line interface for LiveBridge.

The CLI is a thin wrapper around the engine modules.  It never performs
implicit file changes: conversion requires an explicit ``convert`` command and
``--dry-run`` is available for inspection.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .als_reader import AlsError, read_als
from .als_writer import unique_path
from .analyzer import analyze_document, format_analysis_markdown
from .comparator import (
    compare_files,
    format_comparison_markdown,
    unified_xml_diff,
    write_comparison_json,
)
from .content import format_content_verification, verify_content
from .converter import (
    ConversionBlockedError,
    ConversionError,
    ConversionOptions,
    ConversionValidationError,
    convert_file,
    resolve_target_profile,
)
from .diagnostics import (
    build_dry_run_report,
    default_report_base,
    write_dry_run_report,
)
from .inspector import format_inspection, inspect_document
from .reporting import (
    format_conversion_markdown,
    write_conversion_json,
    write_conversion_markdown,
)
from .rules.registry import all_rules, supported_directions
from .volatility import audit_volatility, format_volatile_audit


def _print_markdown(text: str) -> None:
    sys.stdout.write(text if text.endswith("\n") else text + "\n")


def _write_text(path: Path, text: str) -> Path:
    destination = unique_path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
    return destination


def _report_paths(base: Path) -> tuple[Path, Path]:
    if base.suffix.lower() == ".json":
        json_path = base
        md_path = base.with_suffix(".md")
    elif base.suffix.lower() == ".md":
        md_path = base
        json_path = base.with_suffix(".json")
    else:
        json_path = base.with_suffix(base.suffix + ".json") if base.suffix else Path(str(base) + ".json")
        md_path = base.with_suffix(base.suffix + ".md") if base.suffix else Path(str(base) + ".md")
    return json_path, md_path


def _cmd_inspect(args: argparse.Namespace) -> int:
    document = read_als(args.file)
    summary = inspect_document(document)
    if args.json:
        _print_markdown(json.dumps(summary, indent=2, ensure_ascii=False))
    else:
        _print_markdown(format_inspection(summary))
    if args.output:
        destination = _write_text(
            Path(args.output),
            json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
        )
        print(f"Wrote {destination}", file=sys.stderr)
    return 0


def _cmd_compare(args: argparse.Namespace) -> int:
    report = compare_files(args.left, args.right)
    if args.json:
        _print_markdown(json.dumps(report.as_dict(), indent=2, ensure_ascii=False))
    else:
        _print_markdown(format_comparison_markdown(report))
    if args.output:
        destination = write_comparison_json(report, Path(args.output))
        print(f"Wrote {destination}", file=sys.stderr)
    if args.xml_diff:
        left = read_als(args.left)
        right = read_als(args.right)
        diff = unified_xml_diff(left.tree, right.tree, args.left, args.right)
        destination = _write_text(Path(args.xml_diff), diff + "\n")
        print(f"Wrote {destination}", file=sys.stderr)
    return 0


def _cmd_analyze(args: argparse.Namespace) -> int:
    document = read_als(args.file)
    template = read_als(args.target_template) if args.target_template else None
    from .converter import resolve_target_profile

    profile = resolve_target_profile(document, template)
    analysis = analyze_document(
        document, profile, target_template=template.tree if template else None
    )
    if args.json:
        _print_markdown(json.dumps(analysis.as_dict(), indent=2, ensure_ascii=False))
    else:
        _print_markdown(format_analysis_markdown(analysis))
    if args.output:
        destination = _write_text(
            Path(args.output),
            json.dumps(analysis.as_dict(), indent=2, ensure_ascii=False) + "\n",
        )
        print(f"Wrote {destination}", file=sys.stderr)
    return 0 if analysis.strict_ready else 2


def _cmd_dry_run(args: argparse.Namespace) -> int:
    if args.mode == "lossy" and not args.allow_lossy:
        print(
            "Refusing lossy mode without --allow-lossy. Lossy conversion can "
            "remove project data.",
            file=sys.stderr,
        )
        return 2

    document = read_als(args.file)
    template = read_als(args.target_template) if args.target_template else None
    if template is not None and template.version.family != 12:
        print(
            "Target template must be a Live 12 project; got family "
            f"{template.version.family!r}",
            file=sys.stderr,
        )
        return 1

    profile = resolve_target_profile(document, template)
    analysis = analyze_document(
        document, profile, target_template=template.tree if template else None
    )
    conversion = None
    blocked = False
    block_reason: str | None = None

    if args.mode == "strict" and not analysis.strict_ready:
        blocked = True
        block_reason = "; ".join(
            f"{issue.rule_id}: {issue.message}"
            if issue.rule_id
            else f"{issue.category}: {issue.message}"
            for issue in analysis.errors
        )
    else:
        options = ConversionOptions(
            mode=args.mode,
            target_template=Path(args.target_template)
            if args.target_template
            else None,
            dry_run=True,
            compare_to_template=not args.no_template_compare,
        )
        try:
            conversion = convert_file(args.file, options)
        except ConversionBlockedError as exc:
            blocked = True
            block_reason = str(exc)
            if exc.analysis is not None:
                analysis = exc.analysis
        except ConversionValidationError as exc:
            print(f"Validation failed: {exc}", file=sys.stderr)
            return 3

    report = build_dry_run_report(
        str(Path(args.file)),
        args.mode,
        analysis,
        template=str(Path(args.target_template)) if args.target_template else None,
        conversion=conversion,
        blocked=blocked,
        block_reason=block_reason,
    )

    if args.json:
        _print_markdown(
            json.dumps(report.as_dict(), indent=2, ensure_ascii=False)
        )
    else:
        _print_markdown(report.markdown())

    if not args.no_report:
        base = Path(args.report) if args.report else default_report_base(args.file)
        json_path, markdown_path = write_dry_run_report(report, base)
        print(f"Wrote {json_path}", file=sys.stderr)
        print(f"Wrote {markdown_path}", file=sys.stderr)

    if not report.ok:
        return 2
    return 0


def _cmd_verify(args: argparse.Namespace) -> int:
    source = read_als(args.source)
    converted = read_als(args.converted)
    verification = verify_content(source.tree, converted.tree)
    if args.json:
        _print_markdown(
            json.dumps(verification.as_dict(), indent=2, ensure_ascii=False)
        )
    else:
        _print_markdown(
            format_content_verification(
                verification,
                source_label=str(source.path),
                converted_label=str(converted.path),
            )
        )
    if args.output:
        destination = _write_text(
            Path(args.output),
            json.dumps(verification.as_dict(), indent=2, ensure_ascii=False) + "\n",
        )
        print(f"Wrote {destination}", file=sys.stderr)
    return 0 if verification.ok else 3


def _cmd_audit_volatile(args: argparse.Namespace) -> int:
    left = read_als(args.left)
    right = read_als(args.right)
    audit = audit_volatility(left.tree, right.tree)
    if args.json:
        _print_markdown(
            json.dumps(audit.as_dict(), indent=2, ensure_ascii=False)
        )
    else:
        _print_markdown(format_volatile_audit(audit))
    if args.output:
        destination = _write_text(
            Path(args.output),
            json.dumps(audit.as_dict(), indent=2, ensure_ascii=False) + "\n",
        )
        print(f"Wrote {destination}", file=sys.stderr)
    return 0


def _cmd_rules(args: argparse.Namespace) -> int:
    metadata = [rule.metadata() for rule in all_rules()]
    if args.json:
        _print_markdown(json.dumps(metadata, indent=2, ensure_ascii=False))
        return 0
    lines = [
        "# LiveBridge rules",
        "",
        "Supported directions: "
        + ", ".join(f"{source}->{target}" for source, target in supported_directions()),
        "",
        "| Rule | Risk | Category | Description |",
        "| --- | --- | --- | --- |",
    ]
    for rule in metadata:
        lines.append(
            f"| `{rule['id']}` | {rule['risk']} | {rule['category']} | "
            f"{rule['description']} |"
        )
    _print_markdown("\n".join(lines) + "\n")
    return 0


def _cmd_convert(args: argparse.Namespace) -> int:
    if args.mode == "lossy" and not args.allow_lossy:
        print(
            "Refusing lossy mode without --allow-lossy. Lossy conversion can "
            "remove project data.",
            file=sys.stderr,
        )
        return 2
    options = ConversionOptions(
        mode=args.mode,
        target_template=Path(args.target_template) if args.target_template else None,
        output=Path(args.output) if args.output else None,
        overwrite=args.overwrite,
        dry_run=args.dry_run,
        compare_to_template=not args.no_template_compare,
    )
    try:
        result = convert_file(args.file, options)
    except ConversionBlockedError as exc:
        print(f"Blocked: {exc}", file=sys.stderr)
        if exc.analysis is not None:
            print(format_analysis_markdown(exc.analysis), file=sys.stderr)
        return 2
    except ConversionValidationError as exc:
        print(f"Validation failed: {exc}", file=sys.stderr)
        return 3
    except ConversionError as exc:
        print(f"Conversion failed: {exc}", file=sys.stderr)
        return 1

    markdown = format_conversion_markdown(result)
    _print_markdown(markdown)
    if args.report:
        json_path, md_path = _report_paths(Path(args.report))
        json_written = write_conversion_json(result, json_path)
        md_written = write_conversion_markdown(result, md_path)
        print(f"Wrote {json_written}", file=sys.stderr)
        print(f"Wrote {md_written}", file=sys.stderr)
    if args.json:
        _print_markdown(json.dumps(result.as_dict(), indent=2, ensure_ascii=False))
    return 0 if result.validation.ok else 3


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="livebridge",
        description=(
            "Local-first Ableton Live project converter. "
            "Only evidence-backed Live 13 -> Live 12 rules are implemented."
        ),
    )
    parser.add_argument("--version", action="version", version="livebridge 0.1.0")
    subparsers = parser.add_subparsers(dest="command", required=True)

    inspect_parser = subparsers.add_parser(
        "inspect", help="Inspect an ALS project without modifying it"
    )
    inspect_parser.add_argument("file", help="Path to a .als file")
    inspect_parser.add_argument("--json", action="store_true", help="Print JSON")
    inspect_parser.add_argument("--output", help="Write the JSON summary to a file")
    inspect_parser.set_defaults(func=_cmd_inspect)

    compare_parser = subparsers.add_parser(
        "compare", help="Compare two ALS projects structurally"
    )
    compare_parser.add_argument("left", help="Left/reference .als file")
    compare_parser.add_argument("right", help="Right/source .als file")
    compare_parser.add_argument("--json", action="store_true", help="Print JSON")
    compare_parser.add_argument("--output", help="Write the JSON comparison to a file")
    compare_parser.add_argument(
        "--xml-diff", help="Write a unified XML diff to a file"
    )
    compare_parser.set_defaults(func=_cmd_compare)

    analyze_parser = subparsers.add_parser(
        "analyze", help="Analyze conversion risks without writing a project"
    )
    analyze_parser.add_argument("file", help="Path to a .als file")
    analyze_parser.add_argument(
        "--target-template",
        help="Optional Live 12 project used for target metadata and parameter ranges",
    )
    analyze_parser.add_argument("--json", action="store_true", help="Print JSON")
    analyze_parser.add_argument("--output", help="Write the JSON analysis to a file")
    analyze_parser.set_defaults(func=_cmd_analyze)

    dry_run_parser = subparsers.add_parser(
        "dry-run",
        help=(
            "Analyze an arbitrary Live 13 project and write an incompatibility "
            "report without creating an .als file"
        ),
    )
    dry_run_parser.add_argument("file", help="Path to a Live 13 .als file")
    dry_run_parser.add_argument(
        "--target-template",
        help=(
            "Optional Live 12 project used for target metadata and parameter "
            "ranges. It does not need to correspond to the source project."
        ),
    )
    dry_run_parser.add_argument(
        "--mode",
        choices=("strict", "best-effort", "lossy"),
        default="strict",
        help="Conversion policy to assess (default: strict)",
    )
    dry_run_parser.add_argument(
        "--allow-lossy",
        action="store_true",
        help="Required to use --mode lossy",
    )
    dry_run_parser.add_argument(
        "--report",
        help=(
            "Base path for the JSON and Markdown report. Defaults to "
            "<source>.livebridge-report next to the original .als file."
        ),
    )
    dry_run_parser.add_argument(
        "--no-report",
        action="store_true",
        help="Print the report but do not write report files",
    )
    dry_run_parser.add_argument(
        "--no-template-compare",
        action="store_true",
        help="Do not compare the in-memory result against the target template",
    )
    dry_run_parser.add_argument("--json", action="store_true", help="Print JSON")
    dry_run_parser.set_defaults(func=_cmd_dry_run)

    verify_parser = subparsers.add_parser(
        "verify", help="Verify that musical content survived conversion"
    )
    verify_parser.add_argument("source", help="Original Live 13 .als file")
    verify_parser.add_argument("converted", help="Converted .als file")
    verify_parser.add_argument("--json", action="store_true", help="Print JSON")
    verify_parser.add_argument("--output", help="Write the JSON report to a file")
    verify_parser.set_defaults(func=_cmd_verify)

    volatile_parser = subparsers.add_parser(
        "audit-volatile",
        help="Review attributes classified as volatile between two projects",
    )
    volatile_parser.add_argument("left", help="Left/reference .als file")
    volatile_parser.add_argument("right", help="Right/compared .als file")
    volatile_parser.add_argument("--json", action="store_true", help="Print JSON")
    volatile_parser.add_argument("--output", help="Write the JSON audit to a file")
    volatile_parser.set_defaults(func=_cmd_audit_volatile)

    rules_parser = subparsers.add_parser("rules", help="List implemented rules")
    rules_parser.add_argument("--json", action="store_true", help="Print JSON")
    rules_parser.set_defaults(func=_cmd_rules)

    convert_parser = subparsers.add_parser(
        "convert", help="Convert a Live 13 project to Live 12"
    )
    convert_parser.add_argument("file", help="Path to a Live 13 .als file")
    convert_parser.add_argument(
        "-o", "--output", help="Output .als path (default: next to the source)"
    )
    convert_parser.add_argument(
        "--mode",
        choices=("strict", "best-effort", "lossy"),
        default="strict",
        help="Conversion policy (default: strict)",
    )
    convert_parser.add_argument(
        "--allow-lossy",
        action="store_true",
        help="Required to use --mode lossy",
    )
    convert_parser.add_argument(
        "--target-template",
        help=(
            "Live 12 project used to restore target-only parameter metadata. "
            "Strongly recommended; without it some Live 12 nodes cannot be restored."
        ),
    )
    convert_parser.add_argument(
        "--dry-run", action="store_true", help="Run all checks without writing a file"
    )
    convert_parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Allow overwriting an explicit output path (never the source)",
    )
    convert_parser.add_argument(
        "--no-template-compare",
        action="store_true",
        help="Do not compare the result against the target template",
    )
    convert_parser.add_argument(
        "--report",
        help=(
            "Base path for JSON and Markdown reports. A .json or .md suffix is "
            "honoured; otherwise both files are written."
        ),
    )
    convert_parser.add_argument("--json", action="store_true", help="Also print JSON")
    convert_parser.set_defaults(func=_cmd_convert)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except BrokenPipeError:
        return 0
    except AlsError as exc:
        print(f"ALS error: {exc}", file=sys.stderr)
        return 1
    except (OSError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
