# freebie-scraper

Global freebie deal aggregator that scrapes **15+ deal sites worldwide** and generates a self-contained, searchable HTML dashboard.

Scrapes digital freebies — promo codes, free trials, software deals, online courses, and giveaways — from sites across the US, UK, Germany, France, Netherlands, Austria, Australia, New Zealand, Canada, and India.

## Features

- Scrapes 15+ deal sources (hotukdeals, mydealz, nl.pepper, ozbargain, dealabs, and more)
- Bypasses anti-bot protections using  with browser TLS impersonation
- Fetches Reddit freebie threads via  HTML parsing
- Generates both JSON and **self-contained HTML dashboard** on every run
- Dashboard features search, category filter, country filter, and deal count stats
- Filters out physical/shopping deals — digital-only (codes, subscriptions, trials)
-  mode skips Reddit for faster runs
-  flag converts old JSON files to HTML

## Installation

```bash
git clone https://github.com/ShantanuRauthan/freebie-scraper.git
cd freebie-scraper
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Usage

```bash
# Full scan (all sources + Reddit)
python3 freebie_scraper.py

# Quick scan (skip Reddit)
python3 freebie_scraper.py --quick

# List available sources
python3 freebie_scraper.py --list

# Convert old JSON to HTML
python3 freebie_scraper.py --dashboard output.json
``"

Output files are saved as `freebies_<timestamp>.json` and `freebies_<timestamp>.html`.

## Technologies

- Python 3
- curl_cffi (TLS fingerprint bypass)
- BeautifulSoup4 + lxml
- HTML/CSS/JS (self-contained dashboard)

