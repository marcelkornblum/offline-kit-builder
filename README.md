# offline-kit-builder

Zero-login, mobile-first static site generator that compiles Markdown emergency guides or Obsidian vaults into offline HTML with instant client-side search, a global navigation drawer, sticky scroll context, tap-to-call/nearby-map overlays, and print-friendly CSS.

## Features

- **Two build modes**:
  - `cards`: Strict YAML frontmatter validation (`title`, `category`, `urgency`, `source_name`, `source_url`, `last_verified`, `emergency_numbers`, optional `priority`, `summary`, `keywords`, `map_categories`).
  - `runbook`: Loose Obsidian-compatible Markdown mode (no frontmatter required).
- **Obsidian syntax support**: `[[wikilinks]]`, `[[Page|Alias]]`, `[[Page#Heading]]`, `![[image.jpg]]`, `![[manual.pdf]]`, and `> [!WARNING]` / `> [!CAUTION]` / `> [!TIP]` / `> [!NOTE]` callouts.
- **Tap-to-dial phone links**: Frontmatter `emergency_numbers` and bolded emergency phone numbers in Markdown prose compile into clickable `tel:` / `sms:` links.
- **Mobile-first navigation & overlays**: Slide-over global drawer (`Offline Map`, Reference Library links, one-per-line tap-to-call numbers), two-level sticky scroll context bar, and matching top + floating segmented `Call` / `Nearby` action pills.
- **Site configuration (`site.yaml`)**: Configure `site_title`, `site_subtitle`, `map_base_href`, `drawer_groups`, `drawer_numbers`, and `valid_map_categories` without editing templates.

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
site_title: "Emergency Guidance"
site_subtitle: "Offline emergency guidance."
map_base_href: "/maps/"
drawer_groups:
  - title: "Offline Map"
    links:
      - title: "Offline Map"
        description: "Maps and local services without signal"
        href: "/maps/"
        variant: "maps"
  - title: "Reference Library"
    links:
      - title: "Wikipedia"
        description: "Offline encyclopaedia"
        href: "https://reference.example.org/wikipedia"
        variant: "library"
        external: true
drawer_numbers:
  - label: "999 Emergency"
    dial: "999"
    urgency: "critical"
  - label: "111 NHS"
    dial: "111"
    urgency: "high"
  - label: "105 Power"
    dial: "105"
    urgency: "standard"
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
