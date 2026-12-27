"""Unit tests for offline-kit-builder."""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
import pytest

from offline_kit_builder.builder import (
    build_site,
    parse_document_metadata,
    parse_valid_map_categories,
)
from offline_kit_builder.models import (
    BuildConfig,
    FrontmatterError,
    SiteConfigError,
    SiteMode,
)


def test_build_site_cards_mode_sorts_by_priority_and_renders_drawer_and_sheets(
    sample_cards_dir: Path,
    build_config_factory: Callable[..., BuildConfig],
) -> None:
    config = build_config_factory(source_dir=sample_cards_dir, mode=SiteMode.CARDS)
    result = build_site(config=config)

    assert result.document_count == 2
    assert result.slugs == ("water-card", "bleeding")

    portal_html = (config.output_dir / "index.html").read_text(encoding="utf-8")
    assert "portal.js" in portal_html
    assert "ui.js" in portal_html
    assert "data-drawer" in portal_html
    assert "Offline Map" in portal_html
    assert "reference.example.test/wikipedia" in portal_html
    assert 'href="/maps/"' in portal_html
    assert 'href="tel:999"' in portal_html
    assert 'href="tel:0800111999"' in portal_html
    assert "tourniquet" in portal_html
    assert 'data-title="catastrophic bleeding"' in portal_html
    assert "zero internet or login required" not in portal_html
    assert "urgency-badge" not in portal_html
    assert "category-label" not in portal_html
    assert "Action Cards" not in portal_html
    assert 'href="cards/bleeding.html"' in portal_html

    bleeding_html = (config.output_dir / "cards" / "bleeding.html").read_text(encoding="utf-8")
    assert "ui.js" in bleeding_html
    assert "portal.js" not in bleeding_html
    assert "data-context-bar" in bleeding_html
    assert "data-floating-pill" in bleeding_html
    assert 'data-sheet="call"' in bleeding_html
    assert 'data-sheet="nearby"' not in bleeding_html
    assert 'href="tel:999"' in bleeding_html
    assert 'class="admonition danger"' in bleeding_html
    assert '<p class="admonition-title">Act Fast</p>' in bleeding_html
    assert 'href="water-card.html"' in bleeding_html
    assert "CitizenAID" in bleeding_html

    water_html = (config.output_dir / "cards" / "water-card.html").read_text(encoding="utf-8")
    assert "portal.js" not in water_html
    assert "<table>" in water_html

    manifest_text = (config.output_dir / "manifest.webmanifest").read_text(encoding="utf-8")
    assert '"display": "standalone"' in manifest_text
    sw_text = (config.output_dir / "sw.js").read_text(encoding="utf-8")
    assert "./cards/bleeding.html" in sw_text
    assert 'url.pathname.startsWith("/maps/")' in sw_text


def test_build_site_cards_mode_rejects_missing_frontmatter_fields(
    tmp_path: Path,
    build_config_factory: Callable[..., BuildConfig],
) -> None:
    bad_dir = tmp_path / "bad-cards"
    bad_dir.mkdir()
    (bad_dir / "incomplete.md").write_text(
        """---
title: "Incomplete Card"
---

Body text.
""",
        encoding="utf-8",
    )
    config = build_config_factory(source_dir=bad_dir, mode=SiteMode.CARDS)

    with pytest.raises(FrontmatterError, match="missing required frontmatter fields"):
        build_site(config=config)


def test_build_site_cards_mode_rejects_invalid_urgency(
    tmp_path: Path,
    build_config_factory: Callable[..., BuildConfig],
) -> None:
    bad_dir = tmp_path / "bad-urgency"
    bad_dir.mkdir()
    (bad_dir / "bad.md").write_text(
        """---
title: "Bad Urgency"
category: "Safety"
urgency: "extreme"
source_name: "GOV.UK"
source_url: "https://www.gov.uk/"
last_verified: "2026-12-27"
emergency_numbers:
  - "999"
---

Body text.
""",
        encoding="utf-8",
    )
    config = build_config_factory(source_dir=bad_dir, mode=SiteMode.CARDS)

    with pytest.raises(FrontmatterError, match="invalid urgency"):
        build_site(config=config)


def test_build_site_runbook_mode_resolves_obsidian_syntax_and_copies_assets(
    sample_runbook_dir: Path,
    build_config_factory: Callable[..., BuildConfig],
) -> None:
    config = build_config_factory(source_dir=sample_runbook_dir, mode=SiteMode.RUNBOOK)
    result = build_site(config=config)

    assert result.document_count == 2
    assert result.asset_count == 2
    assert (config.output_dir / "assets" / "attachments" / "stopcock.jpg").is_file()
    assert (config.output_dir / "assets" / "attachments" / "boiler-manual.pdf").is_file()

    shutoffs_html = (config.output_dir / "cards" / "shutoffs.html").read_text(encoding="utf-8")
    assert "portal.js" not in shutoffs_html
    assert 'href="tel:0800111999"' in shutoffs_html
    assert 'alt="Under-sink water stopcock"' in shutoffs_html
    assert 'src="../assets/attachments/stopcock.jpg"' in shutoffs_html
    assert 'href="../assets/attachments/boiler-manual.pdf"' in shutoffs_html
    assert 'class="attachment-link"' in shutoffs_html
    assert 'href="local-contacts.html"' in shutoffs_html
    assert 'class="admonition warning"' in shutoffs_html


def test_build_site_preserves_nested_lists_with_two_or_three_space_indents(
    tmp_path: Path,
    build_config_factory: Callable[..., BuildConfig],
) -> None:
    source_dir = tmp_path / "nested"
    source_dir.mkdir()
    (source_dir / "steps.md").write_text(
        """# Steps

1. First step.
2. Second step with options:
   - Option A
   - Option B
3. Third step:
  - Sub-item with 2 spaces
""",
        encoding="utf-8",
    )
    config = build_config_factory(source_dir=source_dir, mode=SiteMode.RUNBOOK)
    build_site(config=config)

    html_text = (config.output_dir / "cards" / "steps.html").read_text(encoding="utf-8")
    assert html_text.count("<ul>") == 2
    assert "<li>Option A</li>" in html_text
    assert "<li>Sub-item with 2 spaces</li>" in html_text
    assert "<li>Second step with options:</li>" not in html_text


def test_five_digit_sms_short_code_renders_intact_sms_link(
    tmp_path: Path,
    build_config_factory: Callable[..., BuildConfig],
) -> None:
    source_dir = tmp_path / "sms"
    source_dir.mkdir()
    (source_dir / "crisis.md").write_text(
        """---
title: "Crisis Support"
category: "Medical"
urgency: "standard"
source_name: "NHS"
source_url: "https://www.nhs.uk/"
last_verified: "2026-12-27"
emergency_numbers:
  - "85258 — Text SHOUT for free 24/7 crisis text support"
---

Text SHOUT to **85258** if you cannot speak aloud.
""",
        encoding="utf-8",
    )
    config = build_config_factory(source_dir=source_dir, mode=SiteMode.CARDS)
    build_site(config=config)

    html_text = (config.output_dir / "cards" / "crisis.html").read_text(encoding="utf-8")
    assert 'href="sms:85258"' in html_text
    assert '<strong class="emergency-button-number">85258</strong>' in html_text
    assert 'href="tel:852"' not in html_text


def test_structured_emergency_numbers_render_service_and_when_separately(
    tmp_path: Path,
    build_config_factory: Callable[..., BuildConfig],
) -> None:
    source_dir = tmp_path / "structured-nums"
    source_dir.mkdir()
    (source_dir / "gas.md").write_text(
        """---
title: "Gas Leak"
category: "Home"
urgency: "critical"
source_name: "GOV.UK"
source_url: "https://www.gov.uk/"
last_verified: "2026-12-27"
emergency_numbers:
  - number: "0800 111 999"
    service: "Gas Emergency"
    when: "Smell gas or suspected leak"
---

Leave the building immediately.
""",
        encoding="utf-8",
    )
    config = build_config_factory(source_dir=source_dir, mode=SiteMode.CARDS)
    build_site(config=config)

    portal_html = (config.output_dir / "index.html").read_text(encoding="utf-8")
    assert '<span class="card-number-label">Gas Emergency</span>' in portal_html
    assert "Smell gas or suspected leak" not in portal_html.split('class="card-numbers"')[1]

    card_html = (config.output_dir / "cards" / "gas.html").read_text(encoding="utf-8")
    assert '<strong class="emergency-button-service">Gas Emergency</strong>' in card_html
    assert '<span class="emergency-button-when">Smell gas or suspected leak</span>' in card_html


def test_sw_cache_version_changes_when_card_content_changes_and_unescapes_entities(
    tmp_path: Path,
    build_config_factory: Callable[..., BuildConfig],
) -> None:
    source_dir = tmp_path / "sw-ver"
    source_dir.mkdir()
    card_path = source_dir / "guide.md"
    card_path.write_text(
        """---
title: "Hospital & A&E"
category: "Medical"
urgency: "high"
source_name: "NHS"
source_url: "https://www.nhs.uk/"
last_verified: "2026-12-27"
emergency_numbers:
  - number: "999"
    service: "Ambulance"
---

Go to A&E straight away.
""",
        encoding="utf-8",
    )
    config = build_config_factory(source_dir=source_dir, mode=SiteMode.CARDS)
    build_site(config=config)
    sw_before = (config.output_dir / "sw.js").read_text(encoding="utf-8")
    portal_html = (config.output_dir / "index.html").read_text(encoding="utf-8")
    assert 'data-body="go to a&amp;e straight away."' in portal_html

    card_path.write_text(
        card_path.read_text(encoding="utf-8") + "\nBring your medicines list.\n",
        encoding="utf-8",
    )
    build_site(config=config)
    sw_after = (config.output_dir / "sw.js").read_text(encoding="utf-8")
    assert sw_before.splitlines()[0] != sw_after.splitlines()[0]


def test_parse_valid_map_categories_accepts_valid_slugs_and_rejects_malformed() -> None:
    assert parse_valid_map_categories(raw_items=None) == frozenset()
    assert parse_valid_map_categories(raw_items=["hospital", "fire_station"]) == frozenset(
        {"hospital", "fire_station"}
    )

    with pytest.raises(SiteConfigError, match="must be a list"):
        parse_valid_map_categories(raw_items="hospital")

    with pytest.raises(SiteConfigError, match="Invalid map category slug"):
        parse_valid_map_categories(raw_items=["bad-slug"])


def test_map_categories_parses_valid_slugs_and_renders_nearby_links(
    tmp_path: Path,
    build_config_factory: Callable[..., BuildConfig],
) -> None:
    source_dir = tmp_path / "map-cats"
    source_dir.mkdir()
    card_path = source_dir / "first-aid.md"
    card_path.write_text(
        """---
title: "First Aid"
category: "Medical"
urgency: "critical"
source_name: "NHS"
source_url: "https://www.nhs.uk/"
last_verified: "2026-12-27"
emergency_numbers:
  - "999 — Ambulance"
map_categories:
  - hospital
  - aed
---

Start CPR immediately.
""",
        encoding="utf-8",
    )
    allowed = frozenset({"hospital", "aed", "pharmacy"})
    metadata = parse_document_metadata(
        frontmatter={
            "title": "First Aid",
            "category": "Medical",
            "urgency": "critical",
            "source_name": "NHS",
            "source_url": "https://www.nhs.uk/",
            "last_verified": "2026-12-27",
            "emergency_numbers": ["999 — Ambulance"],
            "map_categories": ["hospital", "aed"],
        },
        source_path=card_path,
        mode=SiteMode.CARDS,
        valid_map_categories=allowed,
    )
    assert metadata.map_categories == ("hospital", "aed")

    config = build_config_factory(
        source_dir=source_dir,
        mode=SiteMode.CARDS,
        valid_map_categories=allowed,
    )
    build_site(config=config)
    html_text = (config.output_dir / "cards" / "first-aid.html").read_text(encoding="utf-8")
    assert 'data-sheet="nearby"' in html_text
    assert 'href="/maps/?categories=hospital"' in html_text
    assert 'href="/maps/?categories=aed"' in html_text
    assert 'href="/maps/?categories=hospital,aed"' in html_text


def test_build_site_rejects_unknown_duplicate_and_malformed_map_categories(
    tmp_path: Path,
    build_config_factory: Callable[..., BuildConfig],
) -> None:
    allowed = frozenset({"hospital", "aed"})
    cases = [
        ("unknown.md", "map_categories:\n  - helipad\n", "unknown map_categories entry 'helipad'"),
        ("dup.md", "map_categories:\n  - aed\n  - aed\n", "duplicate map_categories entry 'aed'"),
        ("scalar.md", "map_categories: hospital\n", "map_categories must be a list"),
        ("badslug.md", "map_categories:\n  - Bad Slug\n", "invalid map_categories slug"),
    ]
    for filename, snippet, expected_error in cases:
        case_dir = tmp_path / filename.replace(".md", "")
        case_dir.mkdir()
        (case_dir / filename).write_text(
            f"""---
title: "Test Card"
category: "Medical"
urgency: "high"
source_name: "NHS"
source_url: "https://www.nhs.uk/"
last_verified: "2026-12-27"
emergency_numbers:
  - "999"
{snippet}---

Body.
""",
            encoding="utf-8",
        )
        config = build_config_factory(
            source_dir=case_dir,
            mode=SiteMode.CARDS,
            valid_map_categories=allowed,
        )
        with pytest.raises(FrontmatterError, match=expected_error):
            build_site(config=config)


def test_build_site_runbook_ignores_underscore_templates_and_assets(
    tmp_path: Path,
    build_config_factory: Callable[..., BuildConfig],
) -> None:
    source_dir = tmp_path / "runbook"
    (source_dir / "_templates").mkdir(parents=True)
    (source_dir / "_templates" / "Runbook Page.md").write_text(
        "---\ntitle: Template\n---\nTemplate body.\n",
        encoding="utf-8",
    )
    (source_dir / "_templates" / "diagram.png").write_bytes(b"png")
    (source_dir / "Water Stopcock.md").write_text(
        "---\ntitle: Water Stopcock\ncategory: Utilities\n---\nUnder the sink.\n",
        encoding="utf-8",
    )
    config = build_config_factory(source_dir=source_dir, mode=SiteMode.RUNBOOK)
    result = build_site(config=config)

    assert result.document_count == 1
    assert result.slugs == ("water-stopcock",)
    assert result.asset_count == 0


def test_build_site_renders_hidden_probe_url_on_drawer_group(
    sample_cards_dir: Path,
    build_config_factory: Callable[..., BuildConfig],
) -> None:
    from dataclasses import replace
    from offline_kit_builder.models import DrawerGroup

    base_config = build_config_factory(source_dir=sample_cards_dir, mode=SiteMode.CARDS)
    config = replace(
        base_config,
        drawer_groups=(
            DrawerGroup(
                title="Home Guide",
                href="https://house.kornblums.org",
                description="Home shutoffs and manuals",
                probe_url="https://house.kornblums.org/ping",
            ),
        ),
    )
    build_site(config=config)
    portal_html = (config.output_dir / "index.html").read_text(encoding="utf-8")
    assert 'data-probe-url="https://house.kornblums.org/ping" hidden' in portal_html


def test_build_site_merges_and_replaces_card_numbers_from_site_config(
    tmp_path: Path,
    build_config_factory: Callable[..., BuildConfig],
) -> None:
    from dataclasses import replace
    from offline_kit_builder.builder import parse_card_numbers

    cards_dir = tmp_path / "cards"
    cards_dir.mkdir()
    (cards_dir / "water-purification.md").write_text(
        """---
title: "Safe Drinking Water"
category: "Water"
urgency: "high"
source_name: "GOV.UK"
source_url: "https://gov.uk/"
last_verified: "2026-12-27"
emergency_numbers:
  - number: "111"
    service: "NHS 111"
  - service: "Regional water supplier"
    when: "Check your water bill"
---

Boil water for 1 minute.
""",
        encoding="utf-8",
    )
    base_config = build_config_factory(source_dir=cards_dir, mode=SiteMode.CARDS)
    config = replace(
        base_config,
        card_numbers=parse_card_numbers(
            raw_items={
                "water-purification": [
                    {
                        "number": "0800 555 0100",
                        "service": "Example Water Co",
                        "when": "24/7 leaks",
                        "replaces_service": "Regional water supplier",
                    }
                ]
            }
        ),
    )
    build_site(config=config)
    card_html = (config.output_dir / "cards" / "water-purification.html").read_text(encoding="utf-8")
    assert 'href="tel:08005550100"' in card_html
    assert "Example Water Co" in card_html
    assert "Regional water supplier" not in card_html
