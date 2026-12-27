#!/usr/bin/python3
"""CLI entrypoint for building an offline Action Cards or Obsidian Runbook static site."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

PACKAGE_ROOT = Path(__file__).resolve().parent
if str(PACKAGE_ROOT) not in sys.path:
    sys.path.insert(0, str(PACKAGE_ROOT))

from offline_kit_builder.builder import (
    build_site,
    load_site_yaml,
    parse_header_numbers,
    parse_nav_tiles,
)
from offline_kit_builder.models import BuildConfig, SiteMode

MODULE_DIR = PACKAGE_ROOT / "offline_kit_builder"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for the static site builder."""
    parser = argparse.ArgumentParser(
        description="Build an offline emergency cards or Obsidian runbook static HTML site."
    )
    parser.add_argument(
        "--source",
        type=Path,
        required=True,
        help="Directory containing Markdown source files and optional assets.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="Destination directory for generated HTML and static files.",
    )
    parser.add_argument(
        "--mode",
        choices=[mode.value for mode in SiteMode],
        default=SiteMode.CARDS.value,
        help="Build mode: 'cards' (strict Action Card frontmatter) or 'runbook' (Obsidian notes).",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=None,
        help="Optional YAML file defining site_title, site_subtitle, nav_tiles, primary_numbers, and extra_numbers.",
    )
    parser.add_argument(
        "--title",
        type=str,
        default=None,
        help="Override site header title.",
    )
    parser.add_argument(
        "--subtitle",
        type=str,
        default=None,
        help="Override site header subtitle.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Run the static site build and report the compiled document count."""
    args = parse_args(argv=argv)
    mode = SiteMode(args.mode)
    site_yaml = load_site_yaml(config_path=args.config.resolve()) if args.config else {}

    default_title = "Offline Emergency Kit" if mode is SiteMode.CARDS else "Household Runbook"
    default_subtitle = (
        "Offline emergency action cards."
        if mode is SiteMode.CARDS
        else "Local household notes, shutoffs, and manuals."
    )

    config = BuildConfig(
        source_dir=args.source.resolve(),
        output_dir=args.output.resolve(),
        mode=mode,
        site_title=args.title or str(site_yaml.get("site_title") or default_title),
        site_subtitle=args.subtitle or str(site_yaml.get("site_subtitle") or default_subtitle),
        nav_tiles=parse_nav_tiles(raw_items=site_yaml.get("nav_tiles")),
        primary_numbers=parse_header_numbers(
            raw_items=site_yaml.get("primary_numbers"),
            field_name="primary_numbers",
        ),
        extra_numbers=parse_header_numbers(
            raw_items=site_yaml.get("extra_numbers"),
            field_name="extra_numbers",
        ),
        templates_dir=MODULE_DIR / "templates",
        static_dir=MODULE_DIR / "static",
    )
    result = build_site(config=config)
    print(
        f"Built {result.document_count} documents and {result.asset_count} assets into {result.output_dir}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
