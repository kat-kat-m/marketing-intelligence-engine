"""Optional AI layer: evidence-grounded proposal analysis and draft copy.

The engine works without AI. When an Anthropic API key is configured, a
proposal can be analysed and drafted by a model that may only use the
evidence records gathered for that proposal. Every citation is checked
against those records, and numbers in the draft that do not appear in the
evidence are flagged for the reviewer. AI output is saved as a new proposal
version, so it always clears approval and needs human review.
"""
from datetime import datetime
import json
import os
import re

DEFAULT_MODEL = os.environ.get('MIE_MODEL', 'claude-sonnet-5-5')
FAST_MODEL = os.environ.get('MIE_FAST_MODEL', 'claude-haiku-5-5')
EVIDENCE_LIMIT = 40


class AIUnavailable(RuntimeError):
    """Raised when no API key is configured or the provider call fails."""


def api_key():
    key = os.environ.get('ANTHROPIC_API_KEY', '').strip()
    if key:
        return key
    try:
        import streamlit as st
        return str(st.secrets.get('ANTHROPIC_API_KEY', '')).strip()
    except Exception:  # No secrets file, or running outside Streamlit.
        return ''


def available():
    return bool(api_key())


def complete(system, prompt, model=None, max_tokens=1500):
    """Send one request to the configured model and return its text."""
    key = api_key()
    if not key:
        raise AIUnavailable('Add ANTHROPIC_API_KEY to enable AI drafting.')
    try:
        import anthropic
    except ImportError as exc:
        raise AIUnavailable('Install the anthropic package (pip install -r requirements.txt).') from exc
    try:
        client = anthropic.Anthropic(api_key=key)
        message = client.messages.create(model=model or DEFAULT_MODEL, max_tokens=max_tokens, system=system,
                                         messages=[{'role': 'user', 'content': prompt}])
    except Exception as exc:  # Network, auth, rate limit or model errors.
        raise AIUnavailable(f'The AI provider returned an error: {exc}') from exc
    return ''.join(getattr(block, 'text', '') for block in message.content)


def parse_json(text):
    """Return the first JSON object in a model response."""
    match = re.search(r'\{.*\}', text or '', re.S)
    if not match:
        raise ValueError('The AI response did not contain JSON.')
    return json.loads(match.group(0))


# ---------------------------------------------------------------- evidence

def _fmt(record, fields):
    return '; '.join(f'{f}: {record[f]}' for f in fields if record.get(f) not in (None, ''))


def evidence_index(store, entry):
    """Collect every record the model may cite for this proposal as {id: text}."""
    index = {}
    pids = set(entry.get('product_ids', []))
    data = store.get('inputs') if entry.get('synthetic') else None
    if data:  # Travel demo workbook.
        for p in data['Products']:
            if p['product_id'] in pids:
                index[p['product_id']] = 'Product. ' + _fmt(p, ['trip_name', 'destination', 'days', 'price_usd', 'audience', 'status',
                                                                 'launch_date', 'departure_date', 'available_seats', 'selling_point'])
        for c in data['Campaigns']:
            if c['campaign_id'] == entry.get('campaign_id') or pids & set(str(c['product_ids']).split(';')):
                index[c['campaign_id']] = 'Campaign. ' + _fmt(c, ['name', 'start_date', 'end_date', 'offer', 'audience', 'terms'])
        for s in data['Signals']:
            if pids & set(str(s['product_ids']).split(';')):
                index[s['signal_id']] = 'Signal (synthetic, unverified). ' + _fmt(s, ['observed_date', 'theme', 'summary'])
        for row in data['Sales']:
            if row['sales_id'] in entry.get('source_ids', []):
                index[row['sales_id']] = 'Sales record. ' + _fmt(row, ['booking_month', 'product_id', 'booked_travellers', 'gross_booking_value_usd'])
    for p in store.get('catalog', []):  # Company workspace catalogue.
        if p['product_id'] in pids:
            index[p['product_id']] = 'Product. ' + _fmt(p, ['name', 'audience', 'description', 'inventory_count'])
    for i, s in enumerate(store.get('sources', []), 1):
        if s.get('summary') and (s.get('product_id') in pids):
            index[f'SRC{i}'] = f"Research note entered by the marketer ({s['url']}): {s['summary']}"
    for o in store.get('observations', []):
        if o.get('status') != 'Dismissed' and (pids & set(o.get('product_ids', [])) or not o.get('product_ids')):
            text = o.get('summary') or ''
            if o.get('quote'):
                text += f' Audience words: "{o["quote"]}"'
            index[o['id']] = f"Observation ({o.get('observed_date', '')}, {o.get('link') or o.get('source_url', '')}): {text}"
    for b in store.get('campaign_briefs', []):
        if b['id'] in entry.get('alignment_ids', []):
            index[b['id']] = 'Campaign brief. ' + _fmt(b, ['name', 'start', 'end', 'audience', 'message', 'restrictions'])
    for i, f in enumerate(store.get('feedback_' + entry['id'], []), 1):
        index[f'FB{i}'] = f"Reviewer feedback on version {f.get('version')}: {f.get('note')}"
    for learning in store.get('learnings', [])[:5]:
        index[learning['id']] = 'Past result (observed, not proof of cause). ' + learning['text']
    return dict(list(index.items())[:EVIDENCE_LIMIT])


def brand_voice(store, entry, root=None):
    if entry.get('synthetic') and root is not None:
        path = root / 'docs' / 'BRAND-AND-PRODUCT-UPDATES.md'
        if path.exists():
            text = path.read_text(encoding='utf-8')
            return text.split('## Planning defaults')[0].strip()
    return (store.get('controls', {}) or {}).get('voice') or (store.get('profile', {}) or {}).get('brand_voice', '')


# ---------------------------------------------------------------- checks

NUMBER = re.compile(r'(?<![\w.])\d[\d,]*(?:\.\d+)?%?')


def unsupported_numbers(text, evidence_text):
    """Numbers in the draft that never appear in the evidence."""
    def norm(raw):
        value = raw.replace(',', '').rstrip('%')
        value = value.rstrip('0').rstrip('.') if '.' in value else value
        return value + ('%' if raw.endswith('%') else '')
    known = {norm(n) for n in NUMBER.findall(evidence_text or '')}
    known |= {k.rstrip('%') for k in known}  # A plain number may restate a percentage.
    flagged = []
    for raw in NUMBER.findall(text or ''):
        if norm(raw) not in known and raw not in flagged:
            flagged.append(raw)
    return flagged


SYSTEM = """You are the planning analyst inside a marketing calendar tool used by a human marketer.
Work only from the numbered EVIDENCE records. Never invent prices, dates, inventory, statistics,
testimonials, awards or superlatives. Repeat campaign offers and terms exactly as given.
Cite evidence IDs in square brackets, e.g. [P03] [S01]. If the evidence is thin, say so plainly in
"uncertainties" instead of filling gaps. Respect the brand voice. Respond with JSON only."""

FORMAT = """Return this JSON object:
{"rationale": "2-4 sentences: why this proposal, for this audience, now. Cite IDs.",
 "headline": "customer-facing headline or email subject, under 70 characters",
 "preview_text": "email preview text or social first line, under 110 characters",
 "body": "customer-facing copy suited to the channel, using only evidenced facts",
 "cta": "short call to action",
 "prediction": "a testable prediction, e.g. 'Food-led framing will beat the channel's click-rate baseline'",
 "metric": "one of open_rate, click_rate, conversion_rate, conversions, engagement_rate, reach",
 "citations": ["IDs you relied on"],
 "uncertainties": "what the marketer should verify or what evidence is missing"}"""


def proposal_prompt(entry, evidence, voice, company):
    lines = '\n'.join(f'[{k}] {v}' for k, v in evidence.items()) or '(no evidence records)'
    brief = {k: entry.get(k) for k in ['date', 'channel', 'audience', 'objective', 'topic', 'offer', 'terms', 'market']}
    return (f'COMPANY: {company}\nBRAND VOICE:\n{voice or "(not provided)"}\n\nPROPOSAL:\n{json.dumps(brief)}\n\n'
            f'EVIDENCE:\n{lines}\n\nIf reviewer feedback (FB records) exists, address it.\n\n{FORMAT}')


def enrich_proposal(store, entry, root=None, complete_fn=None):
    """Return an AI analysis dict for an entry. Raises AIUnavailable or ValueError."""
    evidence = evidence_index(store, entry)
    company = (store.get('profile', {}) or {}).get('name') or ('Field & Compass Travel (fictional)' if entry.get('synthetic') else 'Your company')
    prompt = proposal_prompt(entry, evidence, brand_voice(store, entry, root), company)
    raw = (complete_fn or complete)(SYSTEM, prompt)
    result = parse_json(raw)
    draft = {k: str(result.get(k, '')).strip() for k in ['rationale', 'headline', 'preview_text', 'body', 'cta', 'prediction', 'metric', 'uncertainties']}
    cited = [c for c in result.get('citations', []) if isinstance(c, str)]
    cited += [c for c in re.findall(r'\[([A-Za-z0-9_-]+)\]', draft['rationale']) if c not in cited]
    warnings = [f'Cited record {c} is not in the evidence for this proposal.' for c in cited if c not in evidence]
    numbers = unsupported_numbers(' '.join([draft['headline'], draft['preview_text'], draft['body']]), ' '.join(evidence.values()))
    if numbers:
        warnings.append('Check these numbers against your facts; they do not appear in the evidence: ' + ', '.join(numbers))
    if entry.get('terms') and entry['terms'] not in draft['body']:
        warnings.append('Campaign terms are not repeated in the copy. Add them before approval if the channel requires it.')
    if not draft['body'] or not draft['headline']:
        raise ValueError('The AI response was missing copy.')
    return dict(draft, citations=[c for c in cited if c in evidence], evidence={k: evidence[k] for k in cited if k in evidence},
                warnings=warnings, model=DEFAULT_MODEL, generated_at=datetime.now().isoformat(timespec='seconds'),
                proposal_version=entry.get('version', 0))


def apply_enrichment(store, entry, ai):
    """Save the AI analysis as a new version. Approval is cleared by Store.save."""
    return store.save(dict(entry, ai=ai))
