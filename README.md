# offline-kit-builder

Zero-login, mobile-first static site generator that compiles Markdown Action Cards or Obsidian vaults into offline HTML with instant client-side search, print-friendly CSS, and zero-JS document pages.

## Features

- **Two build modes**:
  - `cards`: Strict YAML frontmatter validation (`title`, `category`, `urgency`, `source_name`, `source_url`, `last_verified`, `emergency_numbers`, optional `priority`, `summary`, `keywords`).
  - `runbook`: Loose Obsidian-compatible Markdown mode (no frontmatter required).
- **Obsidian syntax support**: `[[wikilinks]]`, `[[Page|Alias]]`, `[[Page#Heading]]`, `![[image.jpg]]`, `![[manual.pdf]]`, and `> [!WARNING]` / `> [!CAUTION]` / `> [!TIP]` / `> [!NOTE]` callouts.
- **Tap-to-dial phone links**: Frontmatter `emergency_numbers` and bolded emergency phone numbers in Markdown prose compile into clickable `tel:` links.
- **Zero-JS document pages**: Only the portal `index.html` loads `portal.js` for instant client-side search; individual cards and runbook notes contain zero JavaScript.
- **Site configuration (`site.yaml`)**: Configure `site_title`, `site_subtitle`, header `nav_tiles`, `primary_numbers`, and collapsible `extra_numbers` without editing templates.

## Dependencies (Debian / Ubuntu)

```bash
sudo apt-get install python3-jinja2 python3-markdown python3-yaml
```

## Usage

```bash
./build_site.py \
  --source /path/to/cards \
  --output /var/www/ready \
  --mode cards \
  --config /path/to/site.yaml
```

### Example `site.yaml`

```yaml
site_title: "Three-Day Emergency Kit"
site_subtitle: "Offline emergency action cards."
nav_tiles:
  - title: "Library"
    description: "Offline Wikipedia & health guides"
    href: "https://reference.example.org"
    variant: "library"
    external: true
  - title: "Maps"
    description: "Offline local maps"
    href: "/maps/"
    variant: "maps"
primary_numbers:
  - label: "999 Emergency"
    dial: "999"
    urgency: "critical"
  - label: "111 NHS"
    dial: "111"
    urgency: "high"
  - label: "105 Power"
    dial: "105"
    urgency: "standard"
extra_numbers:
  - label: "0800 111 999 Gas"
    dial: "0800111999"
    urgency: "critical"
  - label: "101 Police"
    dial: "101"
    urgency: "standard"
```

## Tests

```bash
/usr/bin/python3 -m pytest -v
```
