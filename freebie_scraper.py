#!/usr/bin/env python3
"""
Global Freebie Scooper — India Centric v2.0
Fetches 100% FREE digital deals, codes, vouchers, subscriptions & tutorials
from deal sites worldwide. Filters out physical/shopping offers that are
region-restricted for Indian users.

Uses curl_cffi for browser TLS impersonation to bypass anti-bot blocks.

Usage:
  python3 freebie_scraper.py              # Full scan
  python3 freebie_scraper.py --quick      # Reddit + top sites only
  python3 freebie_scraper.py --list       # Show all tracked sources
"""

import os, re, sys, json, html, time, hashlib
from datetime import datetime
from typing import Dict, List, Optional, Tuple
from collections import defaultdict
from urllib.parse import urljoin

try:
    from curl_cffi import requests as curl_req
except ImportError:
    print("Install curl_cffi: pip install curl_cffi")
    sys.exit(1)

try:
    from bs4 import BeautifulSoup
except ImportError:
    print("Install beautifulsoup4: pip install beautifulsoup4")
    sys.exit(1)

C = {
    'reset': '\033[0m', 'bold': '\033[1m', 'dim': '\033[2m',
    'red': '\033[91m', 'green': '\033[92m', 'yellow': '\033[93m',
    'blue': '\033[94m', 'magenta': '\033[95m', 'cyan': '\033[96m',
    'white': '\033[97m', 'grey': '\033[90m'
}

SEEN_HASHES: set = set()
ALL_DEALS: List[Dict] = []

# ─── HTTP CLIENT ───────────────────────────────────────────────────────────────
def fetch(url: str, impersonate: str = 'chrome124', retries: int = 2) -> Optional[str]:
    for attempt in range(retries + 1):
        try:
            resp = curl_req.get(url, impersonate=impersonate, timeout=25)
            if resp.status_code == 200:
                return resp.text
            if resp.status_code in (429, 503):
                time.sleep(5 * (attempt + 1))
                continue
        except Exception:
            time.sleep(3)
    return None

# ─── SITE CONFIG ───────────────────────────────────────────────────────────────
SITES = [
    # (key, url, country, impersonate, parser)
    ('hotukdeals', 'https://www.hotukdeals.com/tag/freebies', 'UK', 'chrome124', 'hotukdeals'),
    ('mydealz', 'https://www.mydealz.de/gruppe/freebies', 'Germany', 'chrome124', 'pepper'),
    ('nl_pepper', 'https://nl.pepper.com/groep/gratis', 'Netherlands', 'chrome124', 'pepper'),
    ('preisjaeger', 'https://www.preisjaeger.at/gruppe/freebies-kostenlos', 'Austria', 'chrome124', 'pepper'),
    ('dealabs', 'https://www.dealabs.com/groupe/gratuit', 'France', 'chrome124', 'pepper'),
    ('cheapies_nz', 'https://www.cheapies.nz/freebies', 'New Zealand', 'chrome124', 'pepper'),
    ('ozbargain', 'https://www.ozbargain.com.au/freebies', 'Australia', 'chrome110', 'ozbargain'),
    ('freekaamaal', 'https://freekaamaal.com/freebie', 'India', 'chrome124', 'generic'),
    ('allfreebies', 'https://allfreebies.com/', 'Global', 'chrome124', 'generic'),
    ('freestuff_world', 'https://freestuff.world/', 'Global', 'chrome124', 'freestuff'),
    ('latestfreestuff_uk', 'https://www.latestfreestuff.co.uk/', 'UK', 'chrome124', 'generic'),
    ('magicfreebies_uk', 'https://www.magicfreebiesuk.co.uk/', 'UK', 'chrome124', 'generic'),
    ('freebies_co_uk', 'https://www.freebies.co.uk/category/view-all-freebies/', 'UK', 'chrome124', 'generic'),
    ('free_stuff_uk', 'https://www.free-stuff.co.uk/', 'UK', 'chrome124', 'generic'),
]

# Reddit (fetched separately via old.reddit.com HTML with safari impersonation)
REDDIT_SUBS = [
    'FreeCodes', 'FreeGameFindings', 'udemyfreebies', 'FreeEBOOKS',
    'FreebiesIndia', 'FreeTrialsOnline', 'FreeMovieFindings',
    'FreeMusicFindings', 'LearnForFree', 'AppHookup', 'couponcodes',
    'efreebies',
]

# ─── FILTERS ──────────────────────────────────────────────────────────────────
SKIP_KEYWORDS = [
    'free shipping', 'bogo', 'buy one get', 'free with purchase',
    'in-store', 'store pickup', 'click and collect',
    'free product', 'free sample pack',
    'shampoo', 'conditioner', 'soap', 'detergent', 'cleaner',
    'snack', 'food', 'drink', 'beverage', 'coffee', 'tea',
    't-shirt', 'shirt', 'shoes', 'clothing', 'apparel', 'dress', 'jeans',
    'electronics deal', 'laptop deal', 'furniture', 'kitchen',
    'pet', 'dog', 'cat', 'baby', 'diaper', 'toy', 'tool',
    'mail', 'postal', 'shipped', 'delivery',
    'free cosmetic', 'skincare', 'makeup', 'moisturizer',
    'could someone', 'please dm', 'can anyone', 'anyone have', 'looking for',
    'i need', 'would be appreciated', 'im broke', 'can somebody',
    'does anyone', 'anyone got', 'i want', 'i would like',
    'request', 'looking to get', 'need a code', 'want a free',
    r'\bfree\s+(shirt|hat|bag|mug|pen|sticker|poster|tote|hoodie|patch|pin|lanyard)\b',
]

DIGITAL_KEYWORDS = [
    'subscription', 'free trial', 'vpn', 'streaming', 'netflix', 'prime',
    'disney', 'hotstar', 'code', 'voucher', 'coupon', 'promo',
    'gift card', 'giftcard', 'free course', 'udemy', 'coursera',
    'ebook', 'kindle', 'audiobook', 'free game', 'steam', 'epic',
    'gog', 'origin', 'software', 'license', 'key', 'activation',
    'premium', 'cloud', 'google drive', 'dropbox', 'spotify',
    'apple music', 'youtube', 'free mobile', 'free data',
    'free talktime', 'paytm', 'freecharge', 'amazon pay', 'google play',
    'play store', 'template', 'font', 'icon pack', 'stock photo',
    'plugin', 'free movie', 'free tv', 'livetv', 'iptv',
    'free domain', 'free hosting', 'ssl', 'tutorial', 'guide',
    'how to', 'free call', 'free sms', 'free recharge',
    'certificate', 'free api', 'developer', 'free app',
    'antivirus', 'password manager', 'canva', 'notion',
    'cashback', 'signup bonus', 'referral', 'free cash',
    'free crypto', 'free music', 'free .app',
    'free audio', 'soundcloud', 'free fonts', 'free photos',
    'free vector', 'free mockup', 'free theme', 'free plugin',
    'pro version', 'premium unlock', 'unlock premium',
    'free online course', 'coupon code', 'discount code',
    'free tools', 'free software', 'open source',
    'free email', 'free website', 'free domain',
    'free api key', 'developer tools',
    'free magazine', 'free pdf', 'free download',
    'free video', 'free webinar', 'free event',
    'free access', 'free month', 'free week',
    'free membership', 'free account',
]

def should_skip(title: str, desc: str = '') -> bool:
    text = (title + ' ' + desc).lower()
    if any(re.search(kw, text) for kw in SKIP_KEYWORDS if '\\b' in kw):
        return True
    for kw in SKIP_KEYWORDS:
        if '\\b' not in kw and kw in text:
            return True
    return False

def is_digital(title: str, desc: str = '') -> bool:
    if should_skip(title, desc):
        return False
    text = (title + ' ' + desc).lower()
    score = sum(1 for kw in DIGITAL_KEYWORDS if kw in text)
    return score >= 1

def dedup_key(title: str, desc: str = '') -> str:
    raw = (title + ' ' + desc[:80]).lower().strip()
    raw = re.sub(r'[^a-z0-9]', '', raw)
    return hashlib.md5(raw.encode()).hexdigest()[:16]

def is_duplicate(title: str, desc: str = '') -> bool:
    key = dedup_key(title, desc)
    if key in SEEN_HASHES:
        return True
    SEEN_HASHES.add(key)
    return False

def detect_country(text: str) -> str:
    tl = text.lower()
    if any(kw in tl for kw in ['india', 'indian', 'inr', '₹', 'paytm', 'freecharge', 'jio', 'airtel']):
        return 'India'
    if any(kw in tl for kw in ['uk/', '.uk', 'british', 'pound', 'gbp']):
        return 'UK'
    if any(kw in tl for kw in ['canada', 'canadian', 'c$', 'cad']):
        return 'Canada'
    if any(kw in tl for kw in ['australia', 'australian', 'aud', 'ozbargain']):
        return 'Australia'
    if any(kw in tl for kw in ['germany', 'german', 'deutsch']):
        return 'Germany'
    return 'Global'

def categorize(title: str, desc: str = '') -> str:
    text = (title + ' ' + desc).lower()
    cats = [
        ('🎬 Streaming / TV', r'\b(streaming|netflix|prime\s?video|disney\+|hotstar|hbo|hulu|peacock|iptv|live\s?tv|free\s?movie|fandango|paramount)\b'),
        ('🎮 Games', r'\b(steam|epic\s?games|gog|origin|ubisoft|xbox|playstation|nintendo|free\s?game|game\s?key|roblox|fortnite|minecraft|eshop|psn|gaming)\b'),
        ('📚 Ebooks / Audiobooks', r'\b(ebook|kindle|audiobook|free\s?book|free\s?reading|epub|pdf|nook|kobo|reading|novel)\b'),
        ('🎓 Courses / Learning', r'\b(udemy|coursera|edx|free\s?course|online\s?course|learn|tutorial|training|certificate|diploma|skillshare|class|workshop|masterclass)\b'),
        ('💻 Software / Tools', r'\b(software|license|pro\s?version|premium|antivirus|vpn|password\s?manager|adobe|canva|notion|cloud\s?storage|bitwarden|1password|developer\s?tool)\b'),
        ('🎵 Music', r'\b(spotify|apple\s?music|youtube\s?music|tidal|deezer|soundcloud|free\s?music|mp3|pandora|amazon\s?music)\b'),
        ('📱 Mobile / Recharge', r'\b(free\s?recharge|free\s?data|free\s?talktime|paytm|freecharge|airtel|jio|vi|bsnl|mobile\s?recharge|google\s?play|play\s?store)\b'),
        ('🎨 Design / Assets', r'\b(template|font|icon\s?pack|stock\s?photo|preset|plugin|design|mockup|theme|wordpress|vector|graphic)\b'),
        ('🔑 Codes / Vouchers', r'\b(code|voucher|coupon|promo\s?code|discount\s?code|gift\s?card|giftcard|reward\s?code|promo|pin|referral)\b'),
        ('☁️ Cloud / Hosting', r'\b(free\s?domain|free\s?hosting|ssl|cloud|vps|server|website|hosting|aws|azure|gcp|heroku|netlify|vercel)\b'),
        ('💰 Cashback / Rewards', r'\b(cashback|cash\s?back|free\s?cash|signup\s?bonus|referral\s?bonus|reward\s?point|free\s?amazon|free\s?paytm|free\s?google\s?pay)\b'),
    ]
    for cat, pat in cats:
        if re.search(pat, text):
            return cat
    return '📦 Other Digital'

# ─── PARSERS ──────────────────────────────────────────────────────────────────
def soup_text(el) -> str:
    return html.unescape(re.sub(r'\s+', ' ', el.get_text(strip=True)))

def parse_pepper(html_text: str, source_key: str, country: str) -> List[Dict]:
    deals = []
    soup = BeautifulSoup(html_text, 'lxml')
    for article in soup.select('article.thread, article.teaser, div.thread, div.teaser'):
        link = article.select_one('a.thread-title, a.cept-thread-title, a[href*="/aanbieding/"], a[href*="/deal/"]')
        if not link:
            continue
        title = soup_text(link)
        href = link.get('href', '')
        url = href if href.startswith('http') else urljoin('https://www.mydealz.de', href)
        if title and len(title) > 10:
            deals.append({
                'title': title[:200], 'url': url, 'source': source_key,
                'country': country, 'desc': title,
                'steps': 'Check the deal page for claim instructions.'
            })
    return deals

def parse_hotukdeals(html_text: str, source_key: str, country: str) -> List[Dict]:
    deals = []
    soup = BeautifulSoup(html_text, 'lxml')
    for article in soup.select('article.thread, div.item, div[data-tom-title]'):
        link = article.select_one('a.thread-link, a.item-title, a[data-tom-title]')
        if not link:
            title_attr = article.get('data-tom-title', '')
            if title_attr:
                title = html.unescape(title_attr).strip()
                url = article.select_one('a[href*="/deal/"]')
                url = urljoin('https://www.hotukdeals.com', url.get('href', '')) if url else 'https://www.hotukdeals.com/tag/freebies'
                if title and len(title) > 10:
                    deals.append({
                        'title': title[:200], 'url': url, 'source': source_key,
                        'country': country, 'desc': title,
                        'steps': 'Click "Get deal" on hotukdeals.'
                    })
            continue
        title = soup_text(link)
        href = link.get('href', '')
        url = href if href.startswith('http') else urljoin('https://www.hotukdeals.com', href)
        if title and len(title) > 10:
            deals.append({
                'title': title[:200], 'url': url, 'source': source_key,
                'country': country, 'desc': title,
                'steps': 'Click "Get deal" on hotukdeals.'
            })
    return deals

def parse_ozbargain(html_text: str, source_key: str, country: str) -> List[Dict]:
    deals = []
    soup = BeautifulSoup(html_text, 'lxml')
    for article in soup.select('article.node, div.node, div.post'):
        link = article.select_one('a.title, h2 a, a[href*="/node/"]')
        if not link:
            continue
        title = soup_text(link)
        href = link.get('href', '')
        url = href if href.startswith('http') else urljoin('https://www.ozbargain.com.au', href)
        if title and len(title) > 10:
            deals.append({
                'title': title[:200], 'url': url, 'source': source_key,
                'country': country, 'desc': title,
                'steps': 'Read comments on Ozbargain for claim details.'
            })
    return deals

def parse_generic(html_text: str, source_key: str, country: str) -> List[Dict]:
    deals = []
    soup = BeautifulSoup(html_text, 'lxml')
    seen_links = set()
    for a in soup.select('a[href]'):
        title = soup_text(a)
        if not title or len(title) < 15 or len(title) > 300:
            continue
        if 'free' not in title.lower() and 'gratis' not in title.lower():
            continue
        href = a.get('href', '')
        if href.startswith('#') or href.startswith('javascript:'):
            continue
        if title in seen_links:
            continue
        seen_links.add(title)
        url = href if href.startswith('http') else urljoin(source_key if source_key.startswith('http') else '', href)
        deals.append({
            'title': title[:200], 'url': url, 'source': source_key,
            'country': country, 'desc': title[:300],
            'steps': 'Look for the "Claim" or "Get it free" button on the page.'
        })
    return deals

def parse_freestuff(html_text: str, source_key: str, country: str) -> List[Dict]:
    deals = []
    soup = BeautifulSoup(html_text, 'lxml')
    for item in soup.select('.offer, .freebie, .deal, article, .item, .post'):
        link = item.select_one('a[href]')
        if not link:
            continue
        title = soup_text(link)
        if not title or len(title) < 15:
            continue
        href = link.get('href', '')
        url = href if href.startswith('http') else urljoin('https://freestuff.world', href)
        deals.append({
            'title': title[:200], 'url': url, 'source': source_key,
            'country': country, 'desc': title[:300],
            'steps': 'Visit the page and follow the claim instructions.'
        })
    return deals

PARSERS = {
    'pepper': parse_pepper, 'hotukdeals': parse_hotukdeals,
    'ozbargain': parse_ozbargain, 'generic': parse_generic,
    'freestuff': parse_freestuff,
}

# ─── REDDIT FETCHER ────────────────────────────────────────────────────────────
def fetch_reddit(subreddit: str) -> List[Dict]:
    url = f'https://old.reddit.com/r/{subreddit}/'
    html_text = fetch(url, impersonate='safari15_5', retries=3)
    if not html_text:
        return []
    soup = BeautifulSoup(html_text, 'lxml')
    deals = []
    seen = set()
    for post in soup.select('div.thing'):
        link = post.select_one('a.search-title, a.title')
        if not link:
            continue
        title = soup_text(link)
        if not title or len(title) < 8 or title in seen:
            continue
        seen.add(title)
        if not is_digital(title, ''):
            continue
        if is_duplicate(title, ''):
            continue
        href = link.get('href', '')
        url = href if href.startswith('http') else 'https://old.reddit.com' + href
        deals.append({
            'title': title[:200], 'url': url,
            'source': f'r/{subreddit}',
            'country': detect_country(title),
            'desc': '',
            'steps': 'Read Reddit comments to confirm the deal is still active.'
        })
    return deals

# ─── MAIN PIPELINE ─────────────────────────────────────────────────────────────
def fetch_site(site: Tuple) -> List[Dict]:
    key, url, country, imp, parser_name = site
    html_text = fetch(url, impersonate=imp)
    if not html_text:
        return []
    parser = PARSERS.get(parser_name, parse_generic)
    return parser(html_text, key, country)

def fetch_all(quick: bool = False) -> List[Dict]:
    all_deals = []

    print(f"\n{C['bold']}{C['cyan']}  Scanning deal sites...{C['reset']}")
    for site in SITES:
        if quick and site[0] not in ('hotukdeals', 'mydealz', 'ozbargain', 'freekaamaal', 'allfreebies'):
            continue
        key, url, country, imp, _ = site
        print(f"  {C['dim']}→ {country:15s} | {key:<20s}{C['reset']}", end=' ')
        sys.stdout.flush()
        deals = fetch_site(site)
        for d in deals:
            if not is_digital(d['title'], d.get('desc', '')):
                continue
            if is_duplicate(d['title'], d.get('desc', '')):
                continue
            d['category'] = categorize(d['title'], d.get('desc', ''))
            all_deals.append(d)
        print(f"{C['green']}{len(deals)} raw → {len([x for x in deals if is_digital(x['title'], x.get('desc',''))])} digital{C['reset']}")
        time.sleep(3)

    print(f"\n{C['bold']}{C['yellow']}  Scanning Reddit ({len(REDDIT_SUBS)} subs)...{C['reset']}")
    print(f"  {C['dim']}  Using old.reddit.com (Safari impersonation){C['reset']}")
    for sub in REDDIT_SUBS:
        if quick and sub not in ('FreeCodes', 'FreeGameFindings', 'udemyfreebies', 'FreebiesIndia'):
            continue
        print(f"  {C['dim']}→ r/{sub:<20s}{C['reset']}", end=' ')
        sys.stdout.flush()
        deals = fetch_reddit(sub)
        for d in deals:
            d['category'] = categorize(d['title'], d.get('desc', ''))
            all_deals.append(d)
        print(f"{C['green']}{len(deals)} deals{C['reset']}")
        time.sleep(5)

    return all_deals

# ─── OUTPUT ────────────────────────────────────────────────────────────────────
def print_header(text: str):
    print(f"\n{C['bold']}{C['magenta']}{'═'*70}{C['reset']}")
    print(f"{C['bold']}{C['yellow']}  {text}{C['reset']}")
    print(f"{C['bold']}{C['magenta']}{'═'*70}{C['reset']}")

def print_category(cat: str, deals: List[Dict]):
    if not deals:
        return
    print(f"\n{C['bold']}{C['green']}  {cat} ({len(deals)} offers){C['reset']}")
    print(f"  {C['dim']}{'─'*66}{C['reset']}")
    for d in deals[:15]:
        print(f"{C['white']}  📌 {d['title'][:100]}{C['reset']}")
        print(f"     {C['dim']}🌍 {d['country']:12s} | 📰 {d['source']:<20s}{C['reset']}")
        print(f"     {C['cyan']}📋 {d['steps'][:100]}{C['reset']}")
        print(f"     {C['blue']}🔗 {d['url'][:100]}{C['reset']}\n")
    if len(deals) > 15:
        print(f"     {C['dim']}... and {len(deals)-15} more{C['reset']}\n")

def main():
    quick = '--quick' in sys.argv
    print(f"\n{C['bold']}{C['cyan']}{'█'*70}")
    print(f"{C['bold']}{C['cyan']}  GLOBAL FREEBIE SCOOPER v2  🎯  curl_cffi TLS Bypass")
    print(f"{C['bold']}{C['cyan']}{'█'*70}{C['reset']}")
    print(f"{C['dim']}  Sources: {len(SITES)} web + {len(REDDIT_SUBS)} Reddit subs")
    print(f"  {'Quick mode' if quick else 'Full scan'}{C['reset']}\n")

    all_deals = fetch_all(quick=quick)

    if not all_deals:
        print(f"\n{C['red']}  ⚠ No digital freebies found.{C['reset']}")
        sys.exit(1)

    by_cat: Dict[str, List] = defaultdict(list)
    country_cnt: Dict[str, int] = defaultdict(int)
    for d in all_deals:
        by_cat[d['category']].append(d)
        country_cnt[d['country']] += 1

    print_header(f"🎉 FOUND {len(all_deals)} DIGITAL FREEBIES")
    print(f"\n  {C['white']}{'Country':20s} | Count{C['reset']}")
    print(f"  {C['dim']}{'─'*30}{C['reset']}")
    for c, n in sorted(country_cnt.items(), key=lambda x: -x[1]):
        print(f"  {C['white']}{c:20s} │ {n}{C['reset']}")

    print_header("📂 CATEGORIES")
    for cat, deals in sorted(by_cat.items(), key=lambda x: -len(x[1])):
        print(f"  {C['white']}{cat:30s}: {len(deals)} offers{C['reset']}")

    for cat, deals in sorted(by_cat.items(), key=lambda x: -len(x[1])):
        print_category(cat, deals)

    print_header("💡 INDIA QUICK START")
    print(f"""
  {C['green']}Best sources for Indian users:{C['reset']}
  {C['white']}1. r/FreebiesIndia       — India-specific digital deals{C['reset']}
  {C['white']}2. r/FreeCodes           — Promo codes for services{C['reset']}
  {C['white']}3. r/udemyfreebies       — Free courses with certs{C['reset']}
  {C['white']}4. r/FreeGameFindings    — Free Steam/Epic/GOG games{C['reset']}
  {C['white']}5. freekaamaal.com       — Indian freebies & recharges{C['reset']}
  {C['white']}6. r/FreeEBOOKS          — Free Kindle books{C['reset']}
  {C['white']}7. r/FreeTrialsOnline    — Free subscription trials{C['reset']}

  {C['yellow']}Tips:{C['reset']}
  • Digital freebies (codes, courses, subs) are usually global-access
  • Always read Reddit comments before spending time on a claim
  • Use temp-mail.org for spam-free signups
  • Run daily: python3 freebie_scraper.py --quick
""")

    ts = datetime.now().strftime('%Y%m%d_%H%M%S')
    base = f'freebies_{ts}'

    data = {
        'fetched': datetime.now().isoformat(),
        'total': len(all_deals),
        'source_count': len(SITES) + len(REDDIT_SUBS),
        'country_counts': dict(sorted(country_cnt.items(), key=lambda x: -x[1])),
        'category_counts': {c: len(d) for c, d in sorted(by_cat.items(), key=lambda x: -len(x[1]))},
        'deals': all_deals,
    }

    with open(f'{base}.json', 'w') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"{C['dim']}  📄 JSON: {base}.json{C['reset']}")

    with open(f'{base}.html', 'w') as f:
        f.write(generate_dashboard(data))
    print(f"{C['dim']}  🖥️  Dashboard: {base}.html (open in browser){C['reset']}")

# ─── HTML DASHBOARD ────────────────────────────────────────────────────────────
def ensure_deals_have_category(data: Dict):
    """Backfill category/country for older JSON files that only have raw deals."""
    deals = data.get('deals', [])
    for d in deals:
        if 'category' not in d or not d['category']:
            d['category'] = categorize(d.get('title', ''), d.get('desc', ''))
        if 'country' not in d or not d['country']:
            d['country'] = detect_country(d.get('title', '') + ' ' + d.get('desc', ''))
        if 'steps' not in d:
            d['steps'] = 'Check the link for details'
    by_cat: Dict[str, int] = {}
    by_country: Dict[str, int] = {}
    for d in deals:
        by_cat[d['category']] = by_cat.get(d['category'], 0) + 1
        by_country[d['country']] = by_country.get(d['country'], 0) + 1
    data['total'] = len(deals)
    data['source_count'] = data.get('source_count', len(SITES) + len(REDDIT_SUBS))
    data['country_counts'] = dict(sorted(by_country.items(), key=lambda x: -x[1]))
    data['category_counts'] = {c: by_cat[c] for c in sorted(by_cat, key=lambda c: -by_cat[c])}
def generate_dashboard(data: Dict) -> str:
    deals = data['deals']
    by_cat = data['category_counts']
    by_country = data['country_counts']

    cat_options = ''.join(f'<option value="{c}">{c} ({n})</option>' for c, n in by_cat.items())
    country_options = ''.join(f'<option value="{c}">{c} ({n})</option>' for c, n in by_country.items())
    country_chips = ''.join(
        f'<span class="chip chip-{c.lower().replace("/","").replace(" ","")}" onclick="filterCountry(\'{c}\')">{c} ({n})</span>'
        for c, n in by_country.items()
    )
    category_chips = ''.join(
        f'<span class="chip chip-{c[:2].lower()}" onclick="filterCategory(\'{c}\')">{c} ({n})</span>'
        for c, n in by_cat.items()
    )
    cat_countries = {}
    for c in by_cat:
        cat_countries[c] = {}
    for d in deals:
        cat = d['category']
        cnt = d['country']
        cat_countries[cat][cnt] = cat_countries[cat].get(cnt, 0) + 1

    deals_json = json.dumps(deals, ensure_ascii=False)

    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>Freebie Dashboard — {data['total']} Digital Deals</title>
<style>
*,*::before,*::after{{box-sizing:border-box;margin:0;padding:0}}
:root{{--bg:#0d1117;--card:#161b22;--border:#30363d;--text:#c9d1d9;--text2:#8b949e;--accent:#58a6ff;--green:#3fb950;--orange:#d29922;--pink:#f778ba;--purple:#bc8cff;--red:#f85149;--yellow:#d29922;--cyan:#39d2c0}}
body{{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif;background:var(--bg);color:var(--text);min-height:100vh}}
.wrap{{max-width:1400px;margin:0 auto;padding:16px}}
header{{text-align:center;padding:32px 16px 24px;border-bottom:1px solid var(--border);margin-bottom:24px}}
header h1{{font-size:28px;font-weight:700;background:linear-gradient(135deg,var(--accent),var(--pink));-webkit-background-clip:text;-webkit-text-fill-color:transparent;background-clip:text}}
header p{{color:var(--text2);margin-top:8px;font-size:14px}}
.stats{{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:12px;margin:24px 0}}
.stat-card{{background:var(--card);border:1px solid var(--border);border-radius:8px;padding:16px;text-align:center}}
.stat-card .num{{font-size:28px;font-weight:700;color:var(--accent)}}
.stat-card .lbl{{font-size:12px;color:var(--text2);margin-top:4px}}
.controls{{display:flex;flex-wrap:wrap;gap:12px;margin:20px 0;align-items:center}}
.controls input,.controls select{{background:var(--card);border:1px solid var(--border);border-radius:6px;padding:8px 12px;color:var(--text);font-size:13px;outline:none}}
.controls input:focus,.controls select:focus{{border-color:var(--accent)}}
.controls input{{flex:1;min-width:200px}}
.controls select{{cursor:pointer}}
.chips{{display:flex;flex-wrap:wrap;gap:6px;margin:12px 0}}
.chip{{display:inline-block;padding:4px 12px;border-radius:20px;font-size:12px;cursor:pointer;border:1px solid var(--border);background:var(--card);color:var(--text2);transition:all .15s}}
.chip:hover{{border-color:var(--accent);color:var(--accent)}}
.chip.active{{background:var(--accent);color:#fff;border-color:var(--accent)}}
.section{{margin:32px 0}}
.section h2{{font-size:18px;font-weight:600;margin-bottom:16px;padding-bottom:8px;border-bottom:1px solid var(--border);display:flex;align-items:center;gap:8px}}
.section h2 span{{color:var(--text2);font-size:14px;font-weight:400}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(340px,1fr));gap:12px}}
.card{{background:var(--card);border:1px solid var(--border);border-radius:8px;padding:16px;transition:border-color .15s}}
.card:hover{{border-color:var(--accent)}}
.card .cat-tag{{display:inline-block;padding:2px 8px;border-radius:4px;font-size:11px;font-weight:600;margin-bottom:8px}}
.card h3{{font-size:14px;font-weight:600;line-height:1.4;margin-bottom:8px}}
.card h3 a{{color:var(--accent);text-decoration:none}}
.card h3 a:hover{{text-decoration:underline}}
.card .meta{{display:flex;flex-wrap:wrap;gap:8px;font-size:12px;color:var(--text2);margin-bottom:8px}}
.card .meta span{{display:flex;align-items:center;gap:4px}}
.card .steps{{font-size:12px;color:var(--text2);padding:8px 10px;background:rgba(255,255,255,.03);border-radius:6px;line-height:1.5}}
.empty{{text-align:center;padding:40px;color:var(--text2);grid-column:1/-1}}
.tag-streaming{{background:#1f3a3a;color:#39d2c0}}
.tag-games{{background:#2d1f3a;color:#bc8cff}}
.tag-ebooks{{background:#1f2d3a;color:#58a6ff}}
.tag-courses{{background:#1f3a2d;color:#3fb950}}
.tag-software{{background:#3a2d1f;color:#d29922}}
.tag-music{{background:#3a1f2d;color:#f778ba}}
.tag-mobile{{background:#2d1f1f;color:#f85149}}
.tag-design{{background:#1f2d2d;color:#39d2c0}}
.tag-codes{{background:#2d2d1f;color:#d29922}}
.tag-cloud{{background:#1f1f3a;color:#58a6ff}}
.tag-cashback{{background:#1f3a1f;color:#3fb950}}
.tag-other{{background:#222;color:var(--text2)}}
footer{{text-align:center;padding:24px;color:var(--text2);font-size:12px;border-top:1px solid var(--border);margin-top:32px}}
.hidden{{display:none!important}}
@media(max-width:640px){{.grid{{grid-template-columns:1fr}}}}
</style>
</head>
<body>
<div class="wrap">
<header>
<h1>🎯 Global Freebie Dashboard</h1>
<p>Scraped {data['fetched'][:19]} • {data['total']} digital deals from {data['source_count']} sources • India-centric</p>
</header>
<div class="stats">
<div class="stat-card"><div class="num">{data['total']}</div><div class="lbl">Total Deals</div></div>
<div class="stat-card"><div class="num">{len(by_cat)}</div><div class="lbl">Categories</div></div>
<div class="stat-card"><div class="num">{len(by_country)}</div><div class="lbl">Countries</div></div>
<div class="stat-card"><div class="num">{data['source_count']}</div><div class="lbl">Sources</div></div>
</div>
<div class="controls">
<input type="text" id="search" placeholder="Search deals..." oninput="applyFilters()">
<select id="catFilter" onchange="applyFilters()"><option value="">All Categories</option>{cat_options}</select>
<select id="countryFilter" onchange="applyFilters()"><option value="">All Countries</option>{country_options}</select>
</div>
<div class="chips" id="countryChips">{country_chips}</div>
<div class="chips" id="catChips">{category_chips}</div>
<div id="dashboardContent"></div>
<footer>Generated by Global Freebie Scooper • <a href="#" onclick="scrollTo(0,0);return!1" style="color:var(--accent)">Back to top</a></footer>
</div>
<script>
const DEALS = {deals_json};
function esc(t){{return t.replace(/[<>&]/g,c=>({{'<':'&lt;','>':'&gt;','&':'&amp;'}})[c])}}
function catClass(cat){{
  const m={{'streaming':'tag-streaming','game':'tag-games','ebook':'tag-ebooks','course':'tag-courses','software':'tag-software','music':'tag-music','mobile':'tag-mobile','design':'tag-design','code':'tag-codes','cloud':'tag-cloud','cashback':'tag-cashback'}};
  for(const[k,v]of Object.entries(m))if(cat.toLowerCase().includes(k))return v;
  return 'tag-other';
}}
let activeCountry='',activeCategory='';
function filterCountry(c){{activeCountry=activeCountry===c?'':c;applyFilters()}}
function filterCategory(c){{activeCategory=activeCategory===c?'':c;applyFilters()}}
function applyFilters(){{
  const s=document.getElementById('search').value.toLowerCase();
  const cf=document.getElementById('catFilter').value;
  const cof=document.getElementById('countryFilter').value;
  const cat=activeCategory||cf;
  const cnt=activeCountry||cof;
  const chips=document.querySelectorAll('.chip');
  chips.forEach(c=>c.classList.toggle('active',c.textContent.startsWith(activeCountry)||c.textContent.startsWith(activeCategory)));
  const filtered=DEALS.filter(d=>{{
    if(s&&!d.title.toLowerCase().includes(s)&&!d.source.toLowerCase().includes(s))return false;
    if(cat&&d.category!==cat)return false;
    if(cnt&&d.country!==cnt)return false;
    return true;
  }});
  const groups={{}};
  filtered.forEach(d=>{{if(!groups[d.category])groups[d.category]=[];groups[d.category].push(d)}});
  const sorted=Object.entries(groups).sort((a,b)=>b[1].length-a[1].length);
  let html='';
  if(!sorted.length){{html='<div class="empty">No deals match your filters</div>'}}
  else for(const[cat,items]of sorted){{
    html+='<div class="section"><h2>'+esc(cat)+' <span>('+items.length+')</span></h2><div class="grid">';
    items.forEach(d=>{{
      const cc=catClass(cat);
      const icon=d.category.match(/^(.{1,2})/)?.[1]||'📦';
      html+='<div class="card"><span class="cat-tag '+cc+'">'+icon+' '+esc(d.category)+'</span>';
      html+='<h3><a href="'+esc(d.url)+'" target="_blank" rel="noopener">'+esc(d.title.slice(0,120))+'</a></h3>';
      html+='<div class="meta"><span>🌍 '+esc(d.country)+'</span><span>📰 '+esc(d.source)+'</span></div>';
      html+='<div class="steps">📋 '+esc(d.steps||'Check the link for details')+'</div></div>';
    }});
    html+='</div></div>';
  }}
  document.getElementById('dashboardContent').innerHTML=html;
}}
applyFilters();
</script>
</body>
</html>'''

def show_sites():
    print(f"\n{C['bold']}{C['cyan']}🌍 COMPREHENSIVE FREEBIE SOURCE LIST{C['reset']}")
    print(f"{C['dim']}{'═'*70}{C['reset']}\n")

    groups = [
        ("🇺🇸 USA / GLOBAL (curl_cffi)", [
            "slickdeals.net/deals/freebies/ (blocked - needs browser)",
            "allfreebies.com ✓", "thefreebieguy.com (blocked)",
            "hunt4freebies.com (blocked)",
        ]),
        ("🇬🇧 UK (curl_cffi - all working)", [
            "hotukdeals.com/tag/freebies ✓", "magicfreebiesuk.co.uk ✓",
            "latestfreestuff.co.uk ✓", "freebies.co.uk ✓",
            "free-stuff.co.uk ✓",
        ]),
        ("🇳🇱 Netherlands (curl_cffi - working)", ["nl.pepper.com/groep/gratis ✓"]),
        ("🇩🇪 Germany / Austria (curl_cffi - working)", [
            "mydealz.de/gruppe/freebies ✓",
            "preisjaeger.at/gruppe/freebies-kostenlos ✓",
        ]),
        ("🇫🇷 France (curl_cffi - working)", ["dealabs.com/groupe/gratuit ✓"]),
        ("🇦🇺 Australia / NZ (curl_cffi - working)", [
            "ozbargain.com.au/freebies ✓", "cheapies.nz/freebies ✓",
        ]),
        ("🇨🇦 Canada (blocked)", ["forums.redflagdeals.com/freebies/ (blocked)"]),
        ("🇮🇳 India (curl_cffi - working)", [
            "freekaamaal.com/freebie ✓", "indiafreestuff.in",
            "maalfreekaa.in", "promocodeclub.com", "desidime.com",
        ]),
        ("🌍 International (curl_cffi - working)", [
            "freestuff.world ✓", "allfreebies.com ✓",
            "wowfreebies.com",
        ]),
        ("🔴 Reddit (old.reddit.com - Safari impersonation)", [
            "r/FreeCodes ✓", "r/FreeGameFindings", "r/udemyfreebies",
            "r/FreeEBOOKS", "r/FreebiesIndia", "r/FreeTrialsOnline",
            "r/FreeMovieFindings", "r/FreeMusicFindings",
            "r/efreebies", "r/AppHookup", "r/LearnForFree",
            "r/couponcodes",
        ]),
    ]
    for name, sites in groups:
        print(f"{C['bold']}{C['yellow']}  {name}{C['reset']}")
        for s in sites:
            print(f"    {C['white']}• {s}{C['reset']}")
        print()
    print(f"{C['dim']}{'═'*70}{C['reset']}")
    print(f"{C['cyan']}  ✓ = verified working with curl_cffi TLS impersonation{C['reset']}")
    print(f"{C['cyan']}  Install: pip install curl_cffi beautifulsoup4 lxml{C['reset']}\n")

if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] in ('-l', '--list', 'list', 'sites'):
        show_sites()
    elif len(sys.argv) > 2 and sys.argv[1] in ('-d', '--dashboard', 'dashboard'):
        json_path = sys.argv[2]
        try:
            with open(json_path) as f:
                data = json.load(f)
        except Exception as e:
            print(f"{C['red']}Error reading {json_path}: {e}{C['reset']}")
            sys.exit(1)
        html_path = json_path.rsplit('.', 1)[0] + '.html'
        ensure_deals_have_category(data)
        with open(html_path, 'w') as f:
            f.write(generate_dashboard(data))
        print(f"{C['green']}Dashboard created: {html_path}{C['reset']}")
    else:
        main()
