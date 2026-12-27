"""Preprocess Obsidian-flavoured Markdown syntax into standard Markdown."""
from __future__ import annotations

from functools import partial
from pathlib import PurePosixPath
import re

from offline_kit_builder.models import ATTACHMENT_EXTENSIONS, IMAGE_EXTENSIONS

_EMBED_PATTERN = re.compile(r"!\[\[([^\]]+)\]\]")
_WIKILINK_PATTERN = re.compile(r"(?<!!)\[\[([^\]]+)\]\]")
_CALLOUT_HEADER_PATTERN = re.compile(r"^>\s*\[!([A-Za-z0-9_-]+)\][+-]?\s*(.*)$")

_CALLOUT_TYPE_MAP: dict[str, str] = {
    "warning": "warning",
    "caution": "danger",
    "danger": "danger",
    "important": "important",
    "tip": "tip",
    "note": "note",
    "info": "note",
}


def slugify_name(raw_name: str) -> str:
    """Normalise a note title or filename stem into a URL-safe slug."""
    cleaned = raw_name.strip().lower()
    cleaned = re.sub(r"[^a-z0-9]+", "-", cleaned)
    return cleaned.strip("-") or "note"


def _split_target_and_alias(inner: str) -> tuple[str, str]:
    """Split an Obsidian link body into its raw target and optional alias."""
    if "|" in inner:
        target, alias = inner.split("|", 1)
        return target.strip(), alias.strip()
    return inner.strip(), ""


def _split_target_and_heading(target: str) -> tuple[str, str]:
    """Split a link target into its page/file part and optional heading anchor."""
    if "#" in target:
        page, heading = target.split("#", 1)
        return page.strip(), heading.strip()
    return target.strip(), ""


def _resolve_asset_href(
    target: str,
    asset_lookup: dict[str, str],
) -> str | None:
    """Resolve an embedded filename against the copied static asset index."""
    normalised = target.replace("\\", "/").lstrip("./")
    lower_full = normalised.lower()
    if lower_full in asset_lookup:
        return asset_lookup[lower_full]
    basename = PurePosixPath(normalised).name.lower()
    return asset_lookup.get(basename)


def _resolve_page_href(
    target: str,
    page_lookup: dict[str, str],
) -> str | None:
    """Resolve an Obsidian page reference to a relative HTML path."""
    cleaned = target.replace("\\", "/").strip()
    if cleaned.lower().endswith(".md"):
        cleaned = cleaned[:-3]
    stem = PurePosixPath(cleaned).name
    for candidate in (cleaned.lower(), stem.lower(), slugify_name(raw_name=stem)):
        if candidate in page_lookup:
            return page_lookup[candidate]
    return None


def _replace_embed_match(
    match: re.Match[str],
    page_lookup: dict[str, str],
    asset_lookup: dict[str, str],
) -> str:
    """Replace a single Obsidian ![[embed]] match with standard Markdown."""
    raw_target, alias = _split_target_and_alias(inner=match.group(1))
    target_name, _heading = _split_target_and_heading(target=raw_target)
    suffix = PurePosixPath(target_name).suffix.lower()

    if suffix in IMAGE_EXTENSIONS:
        asset_href = _resolve_asset_href(
            target=target_name,
            asset_lookup=asset_lookup,
        )
        alt_text = alias or PurePosixPath(target_name).stem.replace("-", " ").replace("_", " ")
        if asset_href is None:
            return f"[{alt_text} (missing image)]"
        return f"![{alt_text}]({asset_href})"

    if suffix in ATTACHMENT_EXTENSIONS:
        asset_href = _resolve_asset_href(
            target=target_name,
            asset_lookup=asset_lookup,
        )
        label = alias or PurePosixPath(target_name).name
        if asset_href is None:
            return f"[{label} (missing attachment)]"
        return f"[{label}]({asset_href}){{: .attachment-link }}"

    resolved_page = _resolve_page_href(
        target=target_name,
        page_lookup=page_lookup,
    )
    label = alias or target_name
    if resolved_page is None:
        return f"*{label}*"
    return f"[{label}]({resolved_page})"


def _replace_wikilink_match(
    match: re.Match[str],
    page_lookup: dict[str, str],
    asset_lookup: dict[str, str],
) -> str:
    """Replace a single Obsidian [[wikilink]] match with a standard Markdown link."""
    raw_target, alias = _split_target_and_alias(inner=match.group(1))
    target_name, heading = _split_target_and_heading(target=raw_target)
    label = alias or (heading if not target_name else PurePosixPath(target_name).name)

    if not target_name and heading:
        anchor = slugify_name(raw_name=heading)
        return f"[{label}](#{anchor})"

    suffix = PurePosixPath(target_name).suffix.lower()
    if suffix in IMAGE_EXTENSIONS or suffix in ATTACHMENT_EXTENSIONS:
        asset_href = _resolve_asset_href(
            target=target_name,
            asset_lookup=asset_lookup,
        )
        if asset_href is None:
            return f"*{label}*"
        return f"[{label}]({asset_href})"

    resolved_page = _resolve_page_href(
        target=target_name,
        page_lookup=page_lookup,
    )
    if resolved_page is None:
        return f"*{label}*"

    anchor_suffix = f"#{slugify_name(raw_name=heading)}" if heading else ""
    return f"[{label}]({resolved_page}{anchor_suffix})"


def _convert_callouts(markdown_text: str) -> str:
    """Transform Obsidian blockquote callouts into Python-Markdown admonitions."""
    lines = markdown_text.splitlines()
    output: list[str] = []
    index = 0

    while index < len(lines):
        header_match = _CALLOUT_HEADER_PATTERN.match(lines[index])
        if header_match is None:
            output.append(lines[index])
            index += 1
            continue

        raw_kind = header_match.group(1).lower()
        admonition_kind = _CALLOUT_TYPE_MAP.get(raw_kind, "note")
        custom_title = header_match.group(2).strip()
        title_text = custom_title or raw_kind.capitalize()
        escaped_title = title_text.replace('"', "'")

        output.append(f'!!! {admonition_kind} "{escaped_title}"')
        index += 1

        while index < len(lines) and lines[index].startswith(">"):
            body_line = lines[index][1:]
            if body_line.startswith(" "):
                body_line = body_line[1:]
            output.append(f"    {body_line}" if body_line else "")
            index += 1

        output.append("")

    return "\n".join(output)


def preprocess_obsidian_markdown(
    markdown_text: str,
    page_lookup: dict[str, str],
    asset_lookup: dict[str, str],
) -> str:
    """Convert Obsidian callouts, embeds, and wikilinks into standard Markdown."""
    with_callouts = _convert_callouts(markdown_text=markdown_text)
    with_embeds = _EMBED_PATTERN.sub(
        partial(_replace_embed_match, page_lookup=page_lookup, asset_lookup=asset_lookup),
        with_callouts,
    )
    return _WIKILINK_PATTERN.sub(
        partial(_replace_wikilink_match, page_lookup=page_lookup, asset_lookup=asset_lookup),
        with_embeds,
    )
