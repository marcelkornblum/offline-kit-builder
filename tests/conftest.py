"""Shared pytest fixtures for offline-kit-builder tests."""
from __future__ import annotations

from collections.abc import Callable
from functools import partial
from pathlib import Path
import pytest

from offline_kit_builder.models import (
    BuildConfig,
    DrawerGroup,
    HeaderNumber,
    NavTile,
    SiteMode,
    Urgency,
)

PACKAGE_DIR = Path(__file__).resolve().parents[1] / "offline_kit_builder"

SAMPLE_DRAWER_GROUPS: tuple[DrawerGroup, ...] = (
    DrawerGroup(
        title="Offline Map",
        links=(
            NavTile(
                title="Offline Map",
                description="Maps and local services without signal",
                href="/maps/",
                variant="maps",
            ),
        ),
    ),
    DrawerGroup(
        title="Reference Library",
        links=(
            NavTile(
                title="Wikipedia",
                description="Offline encyclopaedia",
                href="https://reference.example.test/wikipedia",
                variant="library",
                external=True,
            ),
        ),
    ),
)

SAMPLE_DRAWER_NUMBERS: tuple[HeaderNumber, ...] = (
    HeaderNumber(label="999 Emergency", dial="999", urgency=Urgency.CRITICAL),
    HeaderNumber(label="111 NHS", dial="111", urgency=Urgency.HIGH),
    HeaderNumber(label="105 Power", dial="105", urgency=Urgency.STANDARD),
    HeaderNumber(label="0800 111 999 Gas", dial="0800111999", urgency=Urgency.CRITICAL),
    HeaderNumber(label="101 Police", dial="101", urgency=Urgency.STANDARD),
)


def _create_build_config(
    tmp_path: Path,
    source_dir: Path,
    mode: SiteMode,
    valid_map_categories: frozenset[str] = frozenset(),
) -> BuildConfig:
    """Build a test BuildConfig targeting a subdirectory of tmp_path."""
    output_dir = tmp_path / f"out-{mode.value}"
    return BuildConfig(
        source_dir=source_dir,
        output_dir=output_dir,
        mode=mode,
        site_title="Test Site",
        site_subtitle="Test Subtitle",
        drawer_groups=SAMPLE_DRAWER_GROUPS if mode is SiteMode.CARDS else (),
        drawer_numbers=SAMPLE_DRAWER_NUMBERS if mode is SiteMode.CARDS else (),
        templates_dir=PACKAGE_DIR / "templates",
        static_dir=PACKAGE_DIR / "static",
        valid_map_categories=valid_map_categories,
    )


@pytest.fixture
def sample_cards_dir(tmp_path: Path) -> Path:
    """Create a temporary source directory with two valid Action Cards."""
    source_dir = tmp_path / "cards"
    source_dir.mkdir()
    (source_dir / "bleeding.md").write_text(
        """---
title: "Catastrophic Bleeding"
category: "Critical Safety"
urgency: "critical"
priority: 200
source_name: "CitizenAID"
source_url: "https://www.citizenaid.org/"
last_verified: "2026-12-27"
emergency_numbers:
  - "999 — Ambulance"
summary: "Direct pressure, wound packing, and tourniquet steps."
keywords:
  - tourniquet
  - bleeding
---

> [!CAUTION] Act Fast
> Call **999** and apply firm direct pressure immediately.

See [[water-card|Water Card]] for hydration.
""",
        encoding="utf-8",
    )
    (source_dir / "water-card.md").write_text(
        """---
title: "Water Purification"
category: "Water & Sanitation"
urgency: "high"
priority: 40
source_name: "GOV.UK Prepare"
source_url: "https://prepare.campaign.gov.uk/"
last_verified: "2026-12-27"
emergency_numbers:
  - "111 — NHS 111"
summary: "Boiling and unscented bleach dosing."
---

| Concentration | Per 1 Litre |
| :--- | :--- |
| 5% bleach | 2 drops |
""",
        encoding="utf-8",
    )
    return source_dir


@pytest.fixture
def sample_runbook_dir(tmp_path: Path) -> Path:
    """Create a temporary Obsidian-style runbook folder with images and PDFs."""
    source_dir = tmp_path / "runbook"
    assets_dir = source_dir / "attachments"
    assets_dir.mkdir(parents=True)
    (assets_dir / "stopcock.jpg").write_bytes(b"fake-jpg-bytes")
    (assets_dir / "boiler-manual.pdf").write_bytes(b"%PDF-1.4")

    (source_dir / "Shutoffs.md").write_text(
        """# Household Shutoffs

> [!WARNING] Gas Valve
> Turn 90 degrees across the pipe and call **0800 111 999**.

![[stopcock.jpg|Under-sink water stopcock]]

![[boiler-manual.pdf|Boiler Manual]]

See [[Local Contacts]] for phone numbers.
""",
        encoding="utf-8",
    )
    (source_dir / "Local Contacts.md").write_text(
        """# Local Contacts

- GP Surgery: 01234 567890
""",
        encoding="utf-8",
    )
    return source_dir


@pytest.fixture
def build_config_factory(tmp_path: Path) -> Callable[..., BuildConfig]:
    """Return a factory creating BuildConfig instances targeting tmp_path."""
    return partial(_create_build_config, tmp_path)
