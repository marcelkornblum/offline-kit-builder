"""Typed domain models and configuration constants for the static site generator."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path


class SiteMode(str, Enum):
    """Supported build modes for the shared generator."""

    CARDS = "cards"
    RUNBOOK = "runbook"


class Urgency(str, Enum):
    """Canonical urgency levels ordered from highest to lowest priority."""

    CRITICAL = "critical"
    HIGH = "high"
    STANDARD = "standard"

    @property
    def sort_rank(self) -> int:
        """Return numeric rank for sorting highest urgency first."""
        return _URGENCY_RANK[self]

    @property
    def label(self) -> str:
        """Return human-readable badge text."""
        return _URGENCY_LABEL[self]


_URGENCY_RANK: dict[Urgency, int] = {
    Urgency.CRITICAL: 0,
    Urgency.HIGH: 1,
    Urgency.STANDARD: 2,
}

_URGENCY_LABEL: dict[Urgency, str] = {
    Urgency.CRITICAL: "Immediate Danger",
    Urgency.HIGH: "Urgent Action",
    Urgency.STANDARD: "Essential Guide",
}

REQUIRED_CARD_FIELDS: tuple[str, ...] = (
    "title",
    "category",
    "urgency",
    "source_name",
    "source_url",
    "last_verified",
    "emergency_numbers",
)

IMAGE_EXTENSIONS: frozenset[str] = frozenset(
    {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"}
)
ATTACHMENT_EXTENSIONS: frozenset[str] = frozenset({".pdf"})
STATIC_ASSET_EXTENSIONS: frozenset[str] = IMAGE_EXTENSIONS | ATTACHMENT_EXTENSIONS


class FrontmatterError(ValueError):
    """Raised when a Markdown document has missing or invalid frontmatter."""


class SiteConfigError(ValueError):
    """Raised when a site configuration YAML file is malformed."""


@dataclass(frozen=True)
class NavTile:
    """Header navigation link rendered across portal and document pages."""

    title: str
    description: str
    href: str
    variant: str = "library"
    external: bool = False


@dataclass(frozen=True)
class HeaderNumber:
    """Quick-dial phone button rendered in the global navigation drawer."""

    label: str
    dial: str
    urgency: Urgency = Urgency.STANDARD
    display: str = ""
    description: str = ""


@dataclass(frozen=True)
class EmergencyContact:
    """Structured phone or SMS contact rendered as a clickable link."""

    dial: str
    display: str
    service: str
    when: str = ""
    urgency: Urgency = Urgency.STANDARD
    scheme: str = "tel"
    replaces_service: str = ""


@dataclass(frozen=True)
class DocumentMetadata:
    """Validated frontmatter metadata for an Action Card or Runbook note."""

    title: str
    category: str
    urgency: Urgency
    priority: int
    source_name: str
    source_url: str
    last_verified: str
    emergency_numbers: tuple[str, ...]
    emergency_contacts: tuple[EmergencyContact, ...]
    summary: str
    keywords: tuple[str, ...]
    map_categories: tuple[str, ...] = ()


@dataclass(frozen=True)
class DrawerGroup:
    """Top-level navigation entry or titled group inside the global slide-over drawer."""

    title: str
    href: str = ""
    description: str = ""
    links: tuple[NavTile, ...] = ()
    probe_url: str = ""


@dataclass(frozen=True)
class MapCategoryLink:
    """Filtered Offline Map link derived from a card's map_categories frontmatter."""

    slug: str
    label: str
    href: str


@dataclass(frozen=True)
class SectionLink:
    """In-page anchor link derived from an H2 heading."""

    anchor: str
    label: str


@dataclass(frozen=True)
class RenderedDocument:
    """Compiled Markdown document ready for template rendering and indexing."""

    slug: str
    source_path: Path
    relative_url: str
    metadata: DocumentMetadata
    body_html: str
    plain_text: str
    search_blob: str
    section_links: tuple[SectionLink, ...] = ()
    map_links: tuple[MapCategoryLink, ...] = ()
    map_all_href: str = ""


@dataclass(frozen=True)
class BuildConfig:
    """Paths and display metadata controlling a single site build."""

    source_dir: Path
    output_dir: Path
    mode: SiteMode
    site_title: str
    site_subtitle: str
    drawer_groups: tuple[DrawerGroup, ...]
    drawer_numbers: tuple[HeaderNumber, ...]
    templates_dir: Path
    static_dir: Path
    valid_map_categories: frozenset[str] = frozenset()
    map_base_href: str = "/maps/"
    card_numbers: tuple[tuple[str, tuple[EmergencyContact, ...]], ...] = ()


@dataclass(frozen=True)
class BuildResult:
    """Summary of artefacts written by a completed build."""

    document_count: int
    asset_count: int
    output_dir: Path
    slugs: tuple[str, ...]
