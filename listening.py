"""Listening: read saved sources and turn them into dated, linked observations.

Sources are fetched with the same safety checks as the website scan (public
HTTPS addresses only, size limits, TLS verification). RSS/Atom feeds become
one observation per item; ordinary pages become one observation. With AI
turned on, items are summarised and linked to products, and any quoted
audience language must appear word for word in the fetched text. Without
AI, a plain extract and keyword product matching are used.

Observations can also be imported from a file or from an HTTPS JSON
endpoint, such as an n8n webhook (see integrations/n8n/).
"""
from datetime import date
from email.utils import parsedate_to_datetime
import hashlib
import html
import json
import re
import xml.etree.ElementTree as ET

from ai_engine import FAST_MODEL, AIUnavailable, available, complete, parse_json
from website_profile import Page, request

MAX_ITEMS = 8
STATUSES = ['New', 'Useful', 'Dismissed']
ATOM = '{http://www.w3.org/2005/Atom}'


def _text(value):
    value = re.sub(r'<[^>]+>', ' ', value or '')
    return ' '.join(html.unescape(value).split())


def _iso(value):
    if not value:
        return ''
    try:
        return parsedate_to_datetime(value).date().isoformat()
    except (TypeError, ValueError):
        match = re.match(r'\d{4}-\d{2}-\d{2}', value.strip())
        return match.group(0) if match else ''


def fetch(url, fetcher=request, hops=3):
    """GET a public HTTPS URL, following a few redirects through the same checks."""
    for _ in range(hops):
        status, headers, body = fetcher(url)
        headers = {k.lower(): v for k, v in headers.items()}
        if status in (301, 302, 303, 307, 308) and headers.get('location'):
            from urllib.parse import urljoin
            url = urljoin(url, headers['location'])
            continue
        if status != 200:
            raise ValueError(f'The source returned HTTP {status}.')
        return url, body
    raise ValueError('Too many redirects.')


def parse_items(url, body, limit=MAX_ITEMS):
    """Return [{title, link, published, text}] from a feed or a page."""
    head = body.lstrip()[:600].lower()
    if head.startswith('<?xml') or '<rss' in head or '<feed' in head:
        root = ET.fromstring(body.encode('utf-8'))
        items = []
        for node in root.iter():
            if node.tag in ('item', ATOM + 'entry'):
                get = lambda *names: next((c.text or '' for n in names for c in [node.find(n)] if c is not None), '')
                link = get('link')
                if not link:
                    atom_link = node.find(ATOM + 'link')
                    link = atom_link.get('href', '') if atom_link is not None else ''
                items.append(dict(title=_text(get('title', ATOM + 'title')), link=link.strip() or url,
                                  published=_iso(get('pubDate', ATOM + 'published', ATOM + 'updated')),
                                  text=_text(get('description', ATOM + 'summary', ATOM + 'content'))[:2000]))
            if len(items) >= limit:
                break
        return items
    page = Page()
    page.feed(body)
    title = next((v for t, v in page.blocks if t in ('title', 'h1')), url)
    text = ' '.join(v for t, v in page.blocks if t == 'p')[:3000]
    return [dict(title=title, link=url, published='', text=text)] if text else []


def _keywords(product):
    words = ' '.join(str(product.get(k, '')) for k in ('name', 'trip_name', 'destination'))
    return {w for w in re.findall(r'[a-z]{4,}', words.lower())}


def match_products(text, products):
    lower = (text or '').lower()
    return [p['product_id'] for p in products if any(w in lower for w in _keywords(p))]


SUMMARY_SYSTEM = """You turn articles and posts into short, factual marketing observations.
Use only the supplied text. Quotes must be copied word for word from the item text.
Link an item to a product only when the text is clearly relevant to it. Respond with JSON only."""


def summarise(items, products, complete_fn=None):
    """Ask the model for one observation per item. Returns a list aligned with items."""
    catalogue = '\n'.join(f"{p['product_id']}: {p.get('name') or p.get('trip_name')} — {p.get('description') or p.get('selling_point', '')}"
                          for p in products)
    numbered = '\n\n'.join(f"ITEM {i}\nTITLE: {it['title']}\nTEXT: {it['text'][:1500]}" for i, it in enumerate(items))
    prompt = (f'PRODUCTS:\n{catalogue}\n\n{numbered}\n\nReturn {{"items": [{{"index": 0, "summary": "one or two sentences", '
              '"quote": "up to 25 words copied exactly from the text that show how the audience talks, or empty", '
              '"themes": ["short theme"], "product_ids": ["IDs from PRODUCTS"], "relevance": 0}}]}} with relevance 0-3.')
    raw = (complete_fn or (lambda s, p: complete(s, p, model=FAST_MODEL)))(SUMMARY_SYSTEM, prompt)
    rows = parse_json(raw).get('items', [])
    by_index = {r.get('index'): r for r in rows if isinstance(r, dict)}
    known = {p['product_id'] for p in products}
    out = []
    for i, item in enumerate(items):
        r = by_index.get(i, {})
        quote = str(r.get('quote', '')).strip().strip('"')
        out.append(dict(summary=str(r.get('summary', '')).strip(),
                        quote=quote if quote and quote in item['text'] else '',
                        themes=[str(t) for t in r.get('themes', [])][:4],
                        product_ids=[p for p in r.get('product_ids', []) if p in known],
                        relevance=int(r.get('relevance', 0)) if str(r.get('relevance', '')).isdigit() else 0))
    return out


def observation_id(link, title):
    return 'OBS-' + hashlib.sha256(f'{link}|{title}'.encode()).hexdigest()[:10]


def to_observations(source_url, items, products, use_ai=None, complete_fn=None):
    use_ai = available() if use_ai is None else use_ai
    summaries = None
    if use_ai and items:
        summaries = summarise(items, products, complete_fn)
    today = date.today().isoformat()
    out = []
    for i, item in enumerate(items):
        s = summaries[i] if summaries else dict(summary=item['text'][:280] + ('…' if len(item['text']) > 280 else ''),
                                                quote='', themes=[], product_ids=match_products(item['title'] + ' ' + item['text'], products), relevance=0)
        out.append(dict(id=observation_id(item['link'], item['title']), observed_date=item['published'] or today,
                        source_url=source_url, link=item['link'], title=item['title'], summary=s['summary'], quote=s['quote'],
                        themes=s['themes'], product_ids=s['product_ids'], relevance=s['relevance'],
                        method='Fetched + AI summary' if summaries else 'Fetched', verified=False, status='New'))
    return out


def merge(store, observations):
    """Add new observations and keep the marketer's status on existing ones."""
    existing = {o['id']: o for o in store.get('observations', [])}
    added = 0
    for o in observations:
        if o['id'] in existing:
            o = dict(o, status=existing[o['id']].get('status', 'New'))
        else:
            added += 1
        existing[o['id']] = o
    store.put('observations', sorted(existing.values(), key=lambda o: o.get('observed_date', ''), reverse=True))
    return added


def read_source(url, products, fetcher=request, use_ai=None, complete_fn=None):
    final_url, body = fetch(url, fetcher)
    return to_observations(final_url, parse_items(final_url, body), products, use_ai, complete_fn)


def normalise_rows(rows, products):
    """Validate imported rows (file or n8n) into observations."""
    if isinstance(rows, dict):
        rows = rows.get('observations') or rows.get('items') or []
    if not isinstance(rows, list):
        raise ValueError('Expected a list of observations, or an object with an "observations" list.')
    known = {p['product_id'] for p in products}
    out = []
    for i, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            raise ValueError(f'Row {i} is not an object.')
        title = str(row.get('title', '')).strip()
        summary = str(row.get('summary') or row.get('text') or row.get('description') or '').strip()
        link = str(row.get('link') or row.get('url') or '').strip()
        if not (title or summary):
            raise ValueError(f'Row {i} needs a title or summary.')
        pids = row.get('product_ids', [])
        if isinstance(pids, str):
            pids = [p.strip() for p in re.split('[;,]', pids) if p.strip()]
        themes = row.get('themes', [])
        if isinstance(themes, str):
            themes = [t.strip() for t in re.split('[;,]', themes) if t.strip()]
        out.append(dict(id=str(row.get('id') or observation_id(link, title)), observed_date=_iso(str(row.get('observed_date') or row.get('published') or '')) or date.today().isoformat(),
                        source_url=str(row.get('source') or link), link=link, title=title or summary[:80], summary=_text(summary)[:1000],
                        quote=str(row.get('quote', '')).strip(), themes=themes[:4], product_ids=[p for p in pids if p in known],
                        relevance=0, method='Imported', verified=False, status='New'))
    return out


def import_url(url, products, fetcher=request):
    _, body = fetch(url, fetcher)
    try:
        return normalise_rows(json.loads(body), products)
    except json.JSONDecodeError as exc:
        raise ValueError('The endpoint did not return JSON.') from exc


__all__ = ['AIUnavailable', 'STATUSES', 'fetch', 'parse_items', 'read_source', 'to_observations', 'merge', 'normalise_rows', 'import_url']
