"""Compile Markdown Action Cards or Obsidian Runbook notes into a static HTML site."""
from __future__ import annotations

from datetime import date, datetime, timezone
import hashlib
import html
import json
from pathlib import Path
import re
import shutil

from jinja2 import Environment, FileSystemLoader, StrictUndefined
import markdown
import yaml

from offline_kit_builder.models import (
    BuildConfig,
    BuildResult,
    DocumentMetadata,
    DrawerGroup,
    EmergencyContact,
    FrontmatterError,
    HeaderNumber,
    MapCategoryLink,
    NavTile,
    REQUIRED_CARD_FIELDS,
    RenderedDocument,
    STATIC_ASSET_EXTENSIONS,
    SectionLink,
    SiteConfigError,
    SiteMode,
    Urgency,
)
from offline_kit_builder.obsidian import preprocess_obsidian_markdown, slugify_name

_FRONTMATTER_PATTERN = re.compile(r"\A---\s*\n(.*?)\n---\s*(?:\n|\Z)", re.DOTALL)
_MAP_CATEGORY_SLUG_PATTERN = re.compile(r"^[a-z0-9_]+$")
_HTML_TAG_PATTERN = re.compile(r"<[^>]+>")
_WHITESPACE_PATTERN = re.compile(r"\s+")
_LEADING_PHONE_PATTERN = re.compile(
    r"^((?:0\d{2,4}[\s\d]{4,10})|(?:\d{3}\s+\d{3})|(?:\d{5})|(?:\d{3}))(.*)$"
)
_BOLD_UK_PHONE_PATTERN = re.compile(
    r"(?<!\[)\*\*(999|112|111|105|101|85258|116 123|0800 1111|0\d{3,4}\s+\d{3,4}\s+\d{3,4}|0\d{3}\s+\d{2}\s+\d{2}\s+\d{2})\*\*(?!\]\()"
)


_CRITICAL_DIAL_NUMBERS: frozenset[str] = frozenset({"999", "112", "0800111999"})
_HIGH_DIAL_NUMBERS: frozenset[str] = frozenset({"111", "03459881188", "03002000100"})
_SMS_SHORT_CODES: frozenset[str] = frozenset({"85258"})


def _classify_dial_urgency(dial_digits: str) -> Urgency:
    """Map a dialable emergency number to its visual urgency tier."""
    if dial_digits in _CRITICAL_DIAL_NUMBERS:
        return Urgency.CRITICAL
    if dial_digits in _HIGH_DIAL_NUMBERS:
        return Urgency.HIGH
    return Urgency.STANDARD


_PAREN_SUFFIX_PATTERN = re.compile(r"\s*\(([^)]*)\)\s*$")


def _split_service_and_when(text: str) -> tuple[str, str]:
    """Split a trailing parenthetical condition off a service title."""
    match = _PAREN_SUFFIX_PATTERN.search(text)
    if match is None:
        return text.strip(), ""
    service = text[: match.start()].strip()
    when = match.group(1).strip()
    return service, when


def parse_emergency_contact(raw_entry: object, source_name: str = "") -> EmergencyContact:
    """Extract a dialable phone number, service name, and when-to-call guidance."""
    if isinstance(raw_entry, dict):
        raw_number = str(raw_entry.get("number") or "").strip()
        service = str(raw_entry.get("service") or "").strip()
        when = str(raw_entry.get("when") or "").strip()
        if not service:
            raise FrontmatterError(
                f"{source_name}: emergency_numbers mapping requires a non-empty 'service'."
            )
        dial_digits = re.sub(r"\D+", "", raw_number)
        if not dial_digits:
            return EmergencyContact(
                dial="",
                display=raw_number or service,
                service=service,
                when=when,
            )
        raw_scheme = str(raw_entry.get("scheme") or "").strip().lower()
        scheme = raw_scheme or ("sms" if dial_digits in _SMS_SHORT_CODES else "tel")
        replaces_service = str(raw_entry.get("replaces_service") or "").strip()
        return EmergencyContact(
            dial=dial_digits,
            display=raw_number,
            service=service,
            when=when,
            urgency=_classify_dial_urgency(dial_digits=dial_digits),
            scheme=scheme,
            replaces_service=replaces_service,
        )

    entry_text = str(raw_entry).strip()
    if "—" in entry_text:
        left, right = entry_text.split("—", 1)
    elif " - " in entry_text:
        left, right = entry_text.split(" - ", 1)
    else:
        left, right = entry_text, ""

    left = left.strip()
    right = right.strip()
    match = _LEADING_PHONE_PATTERN.match(left)
    if match is None:
        service, when = _split_service_and_when(text=right)
        return EmergencyContact(
            dial="",
            display=left,
            service=service or left,
            when=when or (right if not service else ""),
        )

    number_text = match.group(1).strip()
    remainder = match.group(2).strip()
    dial_digits = re.sub(r"\D+", "", number_text)
    combined = f"{remainder} — {right}".strip(" —") if remainder else right
    service, when = _split_service_and_when(text=combined)
    return EmergencyContact(
        dial=dial_digits,
        display=number_text,
        service=service,
        when=when,
        urgency=_classify_dial_urgency(dial_digits=dial_digits),
        scheme="sms" if dial_digits in _SMS_SHORT_CODES else "tel",
    )


def _parse_emergency_numbers(
    raw_value: object,
    source_name: str,
) -> tuple[tuple[str, ...], tuple[EmergencyContact, ...]]:
    """Parse structured or string emergency_numbers into search text and contacts."""
    if raw_value is None:
        return (), ()
    if isinstance(raw_value, str):
        items: list[object] = [raw_value] if raw_value.strip() else []
    elif isinstance(raw_value, list):
        items = raw_value
    else:
        raise FrontmatterError(
            f"{source_name}: frontmatter field 'emergency_numbers' must be a list."
        )

    contacts: list[EmergencyContact] = []
    search_strings: list[str] = []
    for entry in items:
        if isinstance(entry, str) and not entry.strip():
            continue
        contact = parse_emergency_contact(raw_entry=entry, source_name=source_name)
        contacts.append(contact)
        parts = [p for p in (contact.display, contact.service, contact.when) if p]
        search_strings.append(" — ".join(parts))
    return tuple(search_strings), tuple(contacts)


def _replace_bold_phone_match(match: re.Match[str]) -> str:
    """Wrap a bolded phone or SMS short code in a clickable tel: or sms: link."""
    display_number = match.group(1)
    dial_digits = re.sub(r"\D+", "", display_number)
    scheme = "sms" if dial_digits in _SMS_SHORT_CODES else "tel"
    return f"[**{display_number}**]({scheme}:{dial_digits})"


def linkify_phone_numbers(markdown_text: str) -> str:
    """Convert bolded emergency phone numbers in Markdown into clickable tel: links."""
    return _BOLD_UK_PHONE_PATTERN.sub(_replace_bold_phone_match, markdown_text)


def load_site_yaml(config_path: Path) -> dict[str, object]:
    """Load and validate a site YAML configuration file."""
    if not config_path.is_file():
        raise FileNotFoundError(f"Site config file does not exist: {config_path}")
    parsed = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    if parsed is None:
        return {}
    if not isinstance(parsed, dict):
        raise SiteConfigError(f"{config_path.name}: top-level YAML must be a mapping.")
    return parsed


_MAP_CATEGORY_LABELS: dict[str, str] = {
    "aed": "Defibrillators (AED)",
    "atm": "Cash Machines (ATMs)",
    "community_hub": "Community Hubs & Warm Spaces",
    "drinking_water": "Drinking Water Taps",
    "fire_station": "Fire Stations",
    "fuel": "Petrol Stations",
    "gp": "GP Surgeries",
    "hardware_diy": "Hardware & DIY Shops",
    "hospital": "Hospitals & A&E",
    "pharmacy": "Pharmacies",
    "place_of_worship": "Places of Worship",
    "police": "Police Stations",
    "post_office": "Post Offices",
    "shelter": "Shelters & Rest Centres",
    "supermarket": "Supermarkets",
    "toilets": "Public Toilets",
    "train_station": "Train Stations",
    "vet": "Vets",
    "water_source": "Water Sources",
}


def build_map_links(
    categories: tuple[str, ...],
    map_base_href: str,
) -> tuple[tuple[MapCategoryLink, ...], str]:
    """Build per-category and combined filtered Offline Map links from map_categories."""
    if not categories:
        return (), ""
    links = tuple(
        MapCategoryLink(
            slug=slug,
            label=_MAP_CATEGORY_LABELS.get(slug, slug.replace("_", " ").title()),
            href=f"{map_base_href}?categories={slug}",
        )
        for slug in categories
    )
    all_href = f"{map_base_href}?categories={','.join(categories)}"
    return links, all_href


def parse_drawer_groups(raw_items: object) -> tuple[DrawerGroup, ...]:
    """Parse navigation entries and nested link groups for the global drawer from site YAML."""
    if raw_items is None:
        return ()
    if not isinstance(raw_items, list):
        raise SiteConfigError("drawer_groups must be a list of mappings.")
    groups: list[DrawerGroup] = []
    for item in raw_items:
        if not isinstance(item, dict) or "title" not in item:
            raise SiteConfigError("Each drawer_groups entry requires 'title'.")
        href = str(item.get("href") or "").strip()
        raw_links = item.get("links")
        links = parse_nav_tiles(raw_items=raw_links) if raw_links is not None else ()
        if not href and not links:
            raise SiteConfigError("Each drawer_groups entry requires 'href' or 'links'.")
        groups.append(
            DrawerGroup(
                title=str(item["title"]).strip(),
                href=href,
                description=str(item.get("description") or "").strip(),
                links=links,
                probe_url=str(item.get("probe_url") or "").strip(),
            )
        )
    return tuple(groups)


def parse_nav_tiles(raw_items: object) -> tuple[NavTile, ...]:
    """Parse header navigation link definitions from site YAML."""
    if raw_items is None:
        return ()
    if not isinstance(raw_items, list):
        raise SiteConfigError("nav_tiles must be a list of mappings.")
    tiles: list[NavTile] = []
    for item in raw_items:
        if not isinstance(item, dict) or "title" not in item or "href" not in item:
            raise SiteConfigError("Each nav_tiles entry requires 'title' and 'href'.")
        tiles.append(
            NavTile(
                title=str(item["title"]).strip(),
                description=str(item.get("description") or "").strip(),
                href=str(item["href"]).strip(),
                variant=str(item.get("variant") or "library").strip(),
                external=bool(item.get("external", False)),
            )
        )
    return tuple(tiles)


def parse_header_numbers(raw_items: object, field_name: str) -> tuple[HeaderNumber, ...]:
    """Parse header quick-dial number pills from site YAML."""
    if raw_items is None:
        return ()
    if not isinstance(raw_items, list):
        raise SiteConfigError(f"{field_name} must be a list of mappings.")
    numbers: list[HeaderNumber] = []
    for item in raw_items:
        if not isinstance(item, dict) or "label" not in item or "dial" not in item:
            raise SiteConfigError(f"Each {field_name} entry requires 'label' and 'dial'.")
        raw_urgency = str(item.get("urgency") or Urgency.STANDARD.value).strip().lower()
        try:
            urgency = Urgency(raw_urgency)
        except ValueError as exc:
            raise SiteConfigError(f"Invalid urgency '{raw_urgency}' in {field_name}.") from exc
        raw_label = str(item["label"]).strip()
        if " — " in raw_label:
            display_part, description_part = raw_label.split(" — ", 1)
        elif " - " in raw_label:
            display_part, description_part = raw_label.split(" - ", 1)
        else:
            display_part, description_part = raw_label, ""
        numbers.append(
            HeaderNumber(
                label=raw_label,
                dial=re.sub(r"\D+", "", str(item["dial"])),
                urgency=urgency,
                display=display_part.strip(),
                description=description_part.strip(),
            )
        )
    return tuple(numbers)


def parse_card_numbers(
    raw_items: object,
) -> tuple[tuple[str, tuple[EmergencyContact, ...]], ...]:
    """Parse per-card build-time emergency number overrides/additions from site YAML."""
    if raw_items is None:
        return ()
    if not isinstance(raw_items, dict):
        raise SiteConfigError("card_numbers must be a mapping of card slug to contact list.")
    result: list[tuple[str, tuple[EmergencyContact, ...]]] = []
    for raw_slug, raw_entries in raw_items.items():
        slug = str(raw_slug).strip()
        if not slug:
            raise SiteConfigError("card_numbers keys must be non-empty card slugs.")
        _, contacts = _parse_emergency_numbers(
            raw_value=raw_entries,
            source_name=f"card_numbers.{slug}",
        )
        if contacts:
            result.append((slug, contacts))
    return tuple(result)


def _merge_card_contacts(
    base_contacts: tuple[EmergencyContact, ...],
    extra_contacts: tuple[EmergencyContact, ...],
) -> tuple[tuple[str, ...], tuple[EmergencyContact, ...]]:
    """Merge build-time site.yaml contacts into a card, replacing matching placeholders."""
    merged = list(base_contacts)
    for extra in extra_contacts:
        replaced = False
        if extra.replaces_service:
            target_lower = extra.replaces_service.lower()
            for idx, existing in enumerate(merged):
                if existing.service.lower() == target_lower:
                    merged[idx] = extra
                    replaced = True
                    break
        if not replaced:
            merged.append(extra)
    search_strings = tuple(
        " — ".join(p for p in (c.display, c.service, c.when) if p)
        for c in merged
    )
    return search_strings, tuple(merged)


def parse_valid_map_categories(raw_items: object) -> frozenset[str]:
    """Parse the allow-list of canonical map category slugs from site YAML."""
    if raw_items is None:
        return frozenset()
    if not isinstance(raw_items, list):
        raise SiteConfigError("valid_map_categories must be a list of category slugs.")
    categories: set[str] = set()
    for item in raw_items:
        if not isinstance(item, str):
            raise SiteConfigError(
                f"valid_map_categories entries must be strings (got {item!r})."
            )
        slug = item.strip()
        if not _MAP_CATEGORY_SLUG_PATTERN.match(slug):
            raise SiteConfigError(
                f"Invalid map category slug '{slug}' in valid_map_categories."
            )
        categories.add(slug)
    return frozenset(categories)


def _parse_map_categories(
    raw_value: object,
    source_path: Path,
    valid_categories: frozenset[str],
) -> tuple[str, ...]:
    """Validate optional map_categories frontmatter slugs against the site allow-list."""
    if raw_value is None:
        return ()
    if not isinstance(raw_value, list):
        raise FrontmatterError(
            f"{source_path.name}: map_categories must be a list of category slugs."
        )
    parsed: list[str] = []
    seen: set[str] = set()
    for entry in raw_value:
        if not isinstance(entry, str) or not entry.strip():
            raise FrontmatterError(
                f"{source_path.name}: map_categories entries must be non-empty strings (got {entry!r})."
            )
        slug = entry.strip()
        if not _MAP_CATEGORY_SLUG_PATTERN.match(slug):
            raise FrontmatterError(
                f"{source_path.name}: invalid map_categories slug '{slug}'."
            )
        if slug in seen:
            raise FrontmatterError(
                f"{source_path.name}: duplicate map_categories entry '{slug}'."
            )
        if valid_categories and slug not in valid_categories:
            allowed = ", ".join(sorted(valid_categories))
            raise FrontmatterError(
                f"{source_path.name}: unknown map_categories entry '{slug}' (expected one of: {allowed})"
            )
        seen.add(slug)
        parsed.append(slug)
    return tuple(parsed)


def split_frontmatter(raw_text: str) -> tuple[dict[str, object], str]:
    """Extract optional YAML frontmatter and return it alongside the Markdown body."""
    match = _FRONTMATTER_PATTERN.match(raw_text)
    if match is None:
        return {}, raw_text

    parsed = yaml.safe_load(match.group(1))
    if parsed is None:
        return {}, raw_text[match.end() :]
    if not isinstance(parsed, dict):
        raise FrontmatterError("Frontmatter must be a YAML mapping.")
    return parsed, raw_text[match.end() :]


def _coerce_string_tuple(raw_value: object, field_name: str) -> tuple[str, ...]:
    """Normalise a scalar or list frontmatter field into a tuple of non-empty strings."""
    if raw_value is None:
        return ()
    if isinstance(raw_value, str):
        cleaned = raw_value.strip()
        return (cleaned,) if cleaned else ()
    if isinstance(raw_value, list):
        items: list[str] = []
        for entry in raw_value:
            text = str(entry).strip()
            if text:
                items.append(text)
        return tuple(items)
    raise FrontmatterError(f"Frontmatter field '{field_name}' must be a string or list.")


def _coerce_date_string(raw_value: object) -> str:
    """Convert YAML date or string values into an ISO date string."""
    if isinstance(raw_value, datetime):
        return raw_value.date().isoformat()
    if isinstance(raw_value, date):
        return raw_value.isoformat()
    return str(raw_value).strip()


def parse_document_metadata(
    frontmatter: dict[str, object],
    source_path: Path,
    mode: SiteMode,
    valid_map_categories: frozenset[str] = frozenset(),
) -> DocumentMetadata:
    """Validate and coerce raw YAML frontmatter according to the active build mode."""
    if mode is SiteMode.CARDS:
        missing = [
            field
            for field in REQUIRED_CARD_FIELDS
            if field not in frontmatter or frontmatter[field] is None
        ]
        if missing:
            missing_list = ", ".join(missing)
            raise FrontmatterError(
                f"{source_path.name}: missing required frontmatter fields: {missing_list}"
            )

    raw_title = str(frontmatter.get("title") or source_path.stem.replace("-", " ").title()).strip()
    if not raw_title:
        raise FrontmatterError(f"{source_path.name}: title must not be empty.")

    raw_category = str(frontmatter.get("category") or "General").strip()
    raw_urgency = str(frontmatter.get("urgency") or Urgency.STANDARD.value).strip().lower()
    try:
        urgency = Urgency(raw_urgency)
    except ValueError as exc:
        valid = ", ".join(level.value for level in Urgency)
        raise FrontmatterError(
            f"{source_path.name}: invalid urgency '{raw_urgency}' (expected one of: {valid})"
        ) from exc

    raw_priority = frontmatter.get("priority", 100)
    try:
        priority = int(raw_priority)
    except (TypeError, ValueError) as exc:
        raise FrontmatterError(
            f"{source_path.name}: priority must be an integer (got {raw_priority!r})"
        ) from exc

    source_name = str(frontmatter.get("source_name") or "").strip()
    source_url = str(frontmatter.get("source_url") or "").strip()
    raw_verified = frontmatter.get("last_verified")
    last_verified = _coerce_date_string(raw_value=raw_verified) if raw_verified is not None else ""
    emergency_numbers, emergency_contacts = _parse_emergency_numbers(
        raw_value=frontmatter.get("emergency_numbers"),
        source_name=source_path.name,
    )
    summary = str(frontmatter.get("summary") or "").strip()
    keywords = _coerce_string_tuple(
        raw_value=frontmatter.get("keywords"),
        field_name="keywords",
    )
    map_categories = _parse_map_categories(
        raw_value=frontmatter.get("map_categories"),
        source_path=source_path,
        valid_categories=valid_map_categories,
    )

    return DocumentMetadata(
        title=raw_title,
        category=raw_category,
        urgency=urgency,
        priority=priority,
        source_name=source_name,
        source_url=source_url,
        last_verified=last_verified,
        emergency_numbers=emergency_numbers,
        emergency_contacts=emergency_contacts,
        summary=summary,
        keywords=keywords,
        map_categories=map_categories,
    )


def _is_ignored_path(relative_parts: tuple[str, ...]) -> bool:
    """Return True for hidden or underscore-prefixed paths (e.g. .obsidian, _templates)."""
    return any(part.startswith((".", "_")) for part in relative_parts)


def _discover_markdown_files(source_dir: Path) -> list[Path]:
    """Return sorted Markdown files under source_dir, ignoring hidden and underscore paths."""
    files: list[Path] = []
    for path in sorted(source_dir.rglob("*.md")):
        relative_parts = path.relative_to(source_dir).parts
        if _is_ignored_path(relative_parts=relative_parts):
            continue
        files.append(path)
    return files


def _copy_content_assets(source_dir: Path, output_dir: Path) -> dict[str, str]:
    """Copy images and PDF attachments from source_dir into output_dir/assets/."""
    asset_lookup: dict[str, str] = {}
    assets_root = output_dir / "assets"

    for path in sorted(source_dir.rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(source_dir)
        if _is_ignored_path(relative_parts=relative.parts):
            continue
        if path.suffix.lower() not in STATIC_ASSET_EXTENSIONS:
            continue

        destination = assets_root / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, destination)

        href = f"../assets/{relative.as_posix()}"
        asset_lookup[relative.as_posix().lower()] = href
        asset_lookup.setdefault(path.name.lower(), href)

    return asset_lookup


def _build_page_lookup(
    markdown_files: list[Path],
    source_dir: Path,
) -> tuple[dict[Path, str], dict[str, str]]:
    """Assign unique slugs to every Markdown file and build a wikilink lookup index."""
    slug_by_path: dict[Path, str] = {}
    page_lookup: dict[str, str] = {}
    used_slugs: set[str] = set()

    for path in markdown_files:
        relative = path.relative_to(source_dir)
        base_slug = slugify_name(raw_name=path.stem)
        slug = base_slug
        suffix_counter = 2
        while slug in used_slugs:
            slug = f"{base_slug}-{suffix_counter}"
            suffix_counter += 1
        used_slugs.add(slug)
        slug_by_path[path] = slug

        href = f"{slug}.html"
        relative_no_ext = relative.with_suffix("").as_posix().lower()
        page_lookup[relative_no_ext] = href
        page_lookup.setdefault(path.stem.lower(), href)
        page_lookup.setdefault(slug, href)

    return slug_by_path, page_lookup


def _extract_plain_text(html_fragment: str) -> str:
    """Strip HTML tags, unescape entities, and collapse whitespace for search indexing."""
    without_tags = _HTML_TAG_PATTERN.sub(" ", html_fragment)
    return _WHITESPACE_PATTERN.sub(" ", html.unescape(without_tags)).strip()


def _create_jinja_environment(templates_dir: Path) -> Environment:
    """Configure a strict auto-escaping Jinja2 environment."""
    return Environment(
        loader=FileSystemLoader(str(templates_dir)),
        autoescape=True,
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )


def _toc_slugify(value: str, _separator: str) -> str:
    """Normalise Markdown heading text into a consistent anchor slug."""
    return slugify_name(raw_name=value)


_LEADING_STEP_NUMBER_PATTERN = re.compile(r"^\d+\.\s+")


def _extract_h2_section_links(toc_tokens: list[dict[str, object]]) -> tuple[SectionLink, ...]:
    """Extract clean H2 jump-link entries from Python-Markdown TOC tokens."""
    links: list[SectionLink] = []
    for token in toc_tokens:
        if token.get("level") != 2:
            continue
        anchor = str(token.get("id") or "").strip()
        raw_name = str(token.get("name") or "").strip()
        label = _LEADING_STEP_NUMBER_PATTERN.sub("", raw_name)
        if anchor and label:
            links.append(SectionLink(anchor=anchor, label=label))
    return tuple(links)


def _create_markdown_renderer() -> markdown.Markdown:
    """Instantiate a Markdown parser with tables, fenced code, admonitions, and anchors."""
    return markdown.Markdown(
        extensions=[
            "tables",
            "fenced_code",
            "admonition",
            "attr_list",
            "toc",
        ],
        extension_configs={
            "toc": {"slugify": _toc_slugify},
        },
        output_format="html",
        tab_length=2,
    )


def _prepare_output_directory(output_dir: Path) -> None:
    """Ensure clean cards/, static/, and assets/ subdirectories exist in output_dir."""
    output_dir.mkdir(parents=True, exist_ok=True)
    for managed_dir in ("cards", "static", "assets"):
        target = output_dir / managed_dir
        if target.exists():
            shutil.rmtree(target)
        target.mkdir(parents=True, exist_ok=True)


def _compute_tree_version(root_dir: Path, exclude_names: frozenset[str] = frozenset()) -> str:
    """Compute a short deterministic content hash across all files under root_dir."""
    digest = hashlib.sha256()
    for path in sorted(root_dir.rglob("*")):
        if not path.is_file():
            continue
        if path.name in exclude_names:
            continue
        digest.update(path.relative_to(root_dir).as_posix().encode("utf-8"))
        digest.update(path.read_bytes())
    return digest.hexdigest()[:10]


def _write_pwa_files(
    output_dir: Path,
    site_title: str,
    site_subtitle: str,
    asset_version: str,
    cache_version: str,
    document_urls: list[str],
    asset_urls: list[str],
) -> None:
    """Write standalone Web App Manifest and offline Service Worker."""
    short_name = "Emergency" if "emergency" in site_title.lower() else site_title[:12].strip()
    manifest = {
        "name": site_title,
        "short_name": short_name,
        "description": site_subtitle,
        "start_url": "./index.html",
        "scope": "./",
        "display": "standalone",
        "background_color": "#e5ebf2",
        "theme_color": "#0b2545",
        "icons": [
            {
                "src": "static/icon-192.png",
                "sizes": "192x192",
                "type": "image/png",
                "purpose": "any",
            },
            {
                "src": "static/icon-512.png",
                "sizes": "512x512",
                "type": "image/png",
                "purpose": "any",
            },
            {
                "src": "static/icon-512.png",
                "sizes": "512x512",
                "type": "image/png",
                "purpose": "maskable",
            },
        ],
    }
    (output_dir / "manifest.webmanifest").write_text(
        json.dumps(manifest, indent=2) + "\n",
        encoding="utf-8",
    )

    precache_urls = [
        "./",
        "./index.html",
        f"./manifest.webmanifest?v={asset_version}",
        f"./static/style.css?v={asset_version}",
        f"./static/ui.js?v={asset_version}",
        f"./static/portal.js?v={asset_version}",
        "./static/icon-192.png",
        "./static/icon-512.png",
        *[f"./{url}" for url in document_urls],
        *sorted(asset_urls),
    ]
    sw_source = f"""const CACHE_NAME = "offline-kit-{cache_version}";
const PRECACHE_URLS = {json.dumps(precache_urls, indent=2)};

self.addEventListener("install", (event) => {{
  event.waitUntil(
    caches
      .open(CACHE_NAME)
      .then((cache) => cache.addAll(PRECACHE_URLS))
      .then(() => self.skipWaiting())
  );
}});

self.addEventListener("activate", (event) => {{
  event.waitUntil(
    caches
      .keys()
      .then((keys) =>
        Promise.all(
          keys
            .filter((key) => key.startsWith("offline-kit-") && key !== CACHE_NAME)
            .map((key) => caches.delete(key))
        )
      )
      .then(() => self.clients.claim())
  );
}});

self.addEventListener("fetch", (event) => {{
  const request = event.request;
  if (request.method !== "GET") {{
    return;
  }}
  const url = new URL(request.url);
  if (url.origin !== self.location.origin || url.pathname.startsWith("/maps/")) {{
    return;
  }}
  event.respondWith(
    caches.match(request).then((cached) => {{
      const networkFetch = fetch(request)
        .then((response) => {{
          if (response.ok) {{
            const copy = response.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(request, copy));
            return response;
          }}
          if (cached) {{
            return cached;
          }}
          return response;
        }})
        .catch(() => {{
          if (cached) {{
            return cached;
          }}
          if (request.mode === "navigate") {{
            return caches.match("./index.html");
          }}
          return new Response("", {{ status: 503, statusText: "Offline" }});
        }});
      return cached || networkFetch;
    }})
  );
}});
"""
    (output_dir / "sw.js").write_text(sw_source, encoding="utf-8")


def build_site(config: BuildConfig) -> BuildResult:
    """Compile all Markdown files and assets in config.source_dir into config.output_dir."""
    if not config.source_dir.is_dir():
        raise FileNotFoundError(f"Source directory does not exist: {config.source_dir}")

    _prepare_output_directory(output_dir=config.output_dir)
    shutil.copytree(config.static_dir, config.output_dir / "static", dirs_exist_ok=True)

    markdown_files = _discover_markdown_files(source_dir=config.source_dir)
    asset_lookup = _copy_content_assets(
        source_dir=config.source_dir,
        output_dir=config.output_dir,
    )
    slug_by_path, page_lookup = _build_page_lookup(
        markdown_files=markdown_files,
        source_dir=config.source_dir,
    )

    renderer = _create_markdown_renderer()
    card_numbers_by_slug = dict(config.card_numbers)
    documents: list[RenderedDocument] = []

    for path in markdown_files:
        raw_text = path.read_text(encoding="utf-8")
        frontmatter, body_markdown = split_frontmatter(raw_text=raw_text)
        metadata = parse_document_metadata(
            frontmatter=frontmatter,
            source_path=path,
            mode=config.mode,
            valid_map_categories=config.valid_map_categories,
        )
        slug = slug_by_path[path]
        if slug in card_numbers_by_slug:
            merged_strings, merged_contacts = _merge_card_contacts(
                base_contacts=metadata.emergency_contacts,
                extra_contacts=card_numbers_by_slug[slug],
            )
            metadata = DocumentMetadata(
                title=metadata.title,
                category=metadata.category,
                urgency=metadata.urgency,
                priority=metadata.priority,
                source_name=metadata.source_name,
                source_url=metadata.source_url,
                last_verified=metadata.last_verified,
                emergency_numbers=merged_strings,
                emergency_contacts=merged_contacts,
                summary=metadata.summary,
                keywords=metadata.keywords,
                map_categories=metadata.map_categories,
            )
        preprocessed = preprocess_obsidian_markdown(
            markdown_text=body_markdown,
            page_lookup=page_lookup,
            asset_lookup=asset_lookup,
        )
        linked_markdown = linkify_phone_numbers(markdown_text=preprocessed)
        renderer.reset()
        body_html = renderer.convert(linked_markdown)
        toc_tokens = getattr(renderer, "toc_tokens", [])
        section_links = _extract_h2_section_links(toc_tokens=toc_tokens)
        map_links, map_all_href = build_map_links(
            categories=metadata.map_categories,
            map_base_href=config.map_base_href,
        )
        plain_text = _extract_plain_text(html_fragment=body_html)
        slug = slug_by_path[path]
        search_parts = [
            metadata.title,
            metadata.category,
            metadata.urgency.value,
            metadata.urgency.label,
            metadata.summary,
            " ".join(metadata.keywords),
            " ".join(metadata.emergency_numbers),
            plain_text,
        ]
        search_blob = _WHITESPACE_PATTERN.sub(" ", " ".join(search_parts)).strip().lower()

        documents.append(
            RenderedDocument(
                slug=slug,
                source_path=path,
                relative_url=f"cards/{slug}.html",
                metadata=metadata,
                body_html=body_html,
                plain_text=plain_text,
                search_blob=search_blob,
                section_links=section_links,
                map_links=map_links,
                map_all_href=map_all_href,
            )
        )

    documents.sort(
        key=lambda doc: (
            doc.metadata.priority,
            doc.metadata.urgency.sort_rank,
            doc.metadata.title.lower(),
        )
    )

    built_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    asset_version = _compute_tree_version(root_dir=config.static_dir)
    jinja_env = _create_jinja_environment(templates_dir=config.templates_dir)

    card_template = jinja_env.get_template("card.html")
    for doc in documents:
        card_html = card_template.render(
            site_title=config.site_title,
            site_subtitle=config.site_subtitle,
            mode=config.mode.value,
            is_portal=False,
            document=doc,
            drawer_groups=config.drawer_groups,
            drawer_numbers=config.drawer_numbers,
            built_at=built_at,
            asset_prefix="../static",
            root_prefix="../",
            asset_version=asset_version,
            home_href="../index.html",
        )
        (config.output_dir / doc.relative_url).write_text(card_html, encoding="utf-8")

    portal_template = jinja_env.get_template("portal.html")
    portal_html = portal_template.render(
        site_title=config.site_title,
        site_subtitle=config.site_subtitle,
        mode=config.mode.value,
        is_portal=True,
        documents=documents,
        drawer_groups=config.drawer_groups,
        drawer_numbers=config.drawer_numbers,
        built_at=built_at,
        asset_prefix="static",
        root_prefix="",
        asset_version=asset_version,
        home_href="index.html",
    )
    (config.output_dir / "index.html").write_text(portal_html, encoding="utf-8")

    cache_version = _compute_tree_version(
        root_dir=config.output_dir,
        exclude_names=frozenset({"sw.js", "manifest.webmanifest"}),
    )
    unique_asset_urls = [
        href.replace("../", "./", 1) for href in sorted(set(asset_lookup.values()))
    ]
    _write_pwa_files(
        output_dir=config.output_dir,
        site_title=config.site_title,
        site_subtitle=config.site_subtitle,
        asset_version=asset_version,
        cache_version=cache_version,
        document_urls=[doc.relative_url for doc in documents],
        asset_urls=unique_asset_urls,
    )

    unique_assets = len(set(asset_lookup.values()))
    return BuildResult(
        document_count=len(documents),
        asset_count=unique_assets,
        output_dir=config.output_dir,
        slugs=tuple(doc.slug for doc in documents),
    )
