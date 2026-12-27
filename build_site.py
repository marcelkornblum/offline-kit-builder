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
    parse_card_numbers,
    parse_drawer_groups,
    parse_header_numbers,
    parse_valid_map_categories,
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
        help="Optional YAML file defining site_title, site_subtitle, drawer_groups, and drawer_numbers.",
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

    default_title = "Emergency Information" if mode is SiteMode.CARDS else "Household Runbook"
    default_subtitle = (
        "Step-by-step guidance for medical, home, and weather emergencies."
        if mode is SiteMode.CARDS
        else "Local household notes, shutoffs, and manuals."
    )

    config = BuildConfig(
        source_dir=args.source.resolve(),
        output_dir=args.output.resolve(),
        mode=mode,
        site_title=args.title or str(site_yaml.get("site_title") or default_title),
        site_subtitle=args.subtitle or str(site_yaml.get("site_subtitle") or default_subtitle),
        drawer_groups=parse_drawer_groups(raw_items=site_yaml.get("drawer_groups")),
        drawer_numbers=parse_header_numbers(
            raw_items=site_yaml.get("drawer_numbers"),
            field_name="drawer_numbers",
        ),
        templates_dir=MODULE_DIR / "templates",
        static_dir=MODULE_DIR / "static",
        valid_map_categories=parse_valid_map_categories(
            raw_items=site_yaml.get("valid_map_categories")
        ),
        map_base_href=str(site_yaml.get("map_base_href") or "/maps/").strip(),
        card_numbers=parse_card_numbers(raw_items=site_yaml.get("card_numbers")),
    )
    result = build_site(config=config)
    print(
        f"Built {result.document_count} documents and {result.asset_count} assets into {result.output_dir}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
