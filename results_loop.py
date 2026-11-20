"""Learn: link campaign results to proposal versions and turn them into next questions.

Results are imported from a CSV (for example an export from an email or social
platform) with one row per proposal and metric. Each result is pinned to the
proposal version that was live when it was recorded. Learnings compare groups
against a baseline. They describe observed performance; they do not prove
the content caused it.
"""
from collections import defaultdict
from datetime import datetime
import hashlib
import math

from ai_engine import FAST_MODEL, complete, parse_json

METRICS = {'open_rate': 'Open rate', 'click_rate': 'Click rate', 'conversion_rate': 'Conversion rate',
           'conversions': 'Conversions', 'engagement_rate': 'Engagement rate', 'reach': 'Reach', 'revenue': 'Revenue'}
RATE_METRICS = {'open_rate', 'click_rate', 'conversion_rate', 'engagement_rate'}
TEMPLATE_COLUMNS = ['entry_id', 'date', 'channel', 'topic', 'metric', 'value', 'baseline', 'observed_from', 'observed_to', 'notes']


def _number(value, field, row):
    try:
        number = float(str(value).replace(',', '').rstrip('%'))
    except ValueError:
        raise ValueError(f'Row {row}: {field} must be a number.') from None
    if not math.isfinite(number) or number < 0:
        raise ValueError(f'Row {row}: {field} must be a finite, nonnegative number.')
    return number


def template_rows(entries):
    return [dict(entry_id=e['id'], date=e['date'], channel=e['channel'], topic=e['topic'], metric='click_rate' if e['channel'] == 'Email' else 'engagement_rate',
                 value='', baseline='', observed_from=e['date'], observed_to='', notes='') for e in entries if e.get('status') != 'Rejected']


def validate_results(rows, entries, fictional=False):
    """Check imported rows and pin each one to the current proposal version."""
    by_id = {e['id']: e for e in entries}
    out, errors = [], []
    for i, row in enumerate(rows, 2):  # Row 1 is the CSV header.
        entry_id = str(row.get('entry_id', '')).strip()
        value = str(row.get('value', '')).strip()
        if not entry_id and not value:
            continue  # Blank template row.
        try:
            entry = by_id.get(entry_id)
            if not entry:
                raise ValueError(f'Row {i}: unknown entry_id {entry_id!r}.')
            metric = str(row.get('metric', '')).strip().lower().replace(' ', '_')
            if metric not in METRICS:
                raise ValueError(f'Row {i}: metric must be one of {", ".join(METRICS)}.')
            number = _number(value, 'value', i)
            baseline = str(row.get('baseline', '')).strip()
            base = _number(baseline, 'baseline', i) if baseline else None
            if metric in RATE_METRICS and (number > 100 or (base or 0) > 100):
                raise ValueError(f'Row {i}: rates are percentages between 0 and 100.')
            window = f"{row.get('observed_from', '') or entry['date']}..{row.get('observed_to', '') or ''}"
            out.append(dict(id='RES-' + hashlib.sha256(f'{entry_id}|{metric}|{window}'.encode()).hexdigest()[:10],
                            entry_id=entry_id, entry_version=entry['version'], date=entry['date'], channel=entry['channel'],
                            topic=entry['topic'], product_ids=entry.get('product_ids', []), angle=entry.get('selection_category', ''),
                            prediction=(entry.get('ai') or {}).get('prediction', ''), metric=metric, value=number, baseline=base,
                            window=window, notes=str(row.get('notes', '')).strip(), fictional=bool(fictional or str(row.get('fictional', '')).lower() in ('true', '1', 'yes')),
                            recorded_at=datetime.now().isoformat(timespec='seconds')))
        except ValueError as exc:
            errors.append(str(exc))
    if errors:
        raise ValueError('\n'.join(errors))
    return out


def save_results(store, results):
    merged = {r['id']: r for r in store.get('results', [])}
    merged.update({r['id']: r for r in results})
    store.put('results', list(merged.values()))
    store.put('learnings', learnings(list(merged.values())))
    return len(results)


def learnings(results, min_count=1):
    """Group results by channel, product and planning angle and compare with baselines."""
    groups = defaultdict(list)
    for r in results:
        groups[('channel', r['channel'], r['metric'])].append(r)
        for pid in r.get('product_ids', []):
            groups[('product', pid, r['metric'])].append(r)
        if r.get('angle'):
            groups[('angle', r['angle'], r['metric'])].append(r)
    out = []
    for (kind, name, metric), rows in groups.items():
        if len(rows) < min_count:
            continue
        mean = sum(r['value'] for r in rows) / len(rows)
        bases = [r['baseline'] for r in rows if r.get('baseline') is not None]
        base = sum(bases) / len(bases) if bases else None
        lift = (mean - base) / base * 100 if base else None
        fictional = all(r.get('fictional') for r in rows)
        label = METRICS[metric]
        text = f'{kind.title()} {name}: {label} averaged {mean:.2f} across {len(rows)} result(s)'
        text += f' vs baseline {base:.2f} ({lift:+.0f}%).' if lift is not None else '; no baseline supplied.'
        if len(rows) < 3:
            text += ' Small sample; treat as a lead, not a conclusion.'
        if fictional:
            text += ' (Fictional demo results.)'
        out.append(dict(id='LRN-' + hashlib.sha256(f'{kind}|{name}|{metric}'.encode()).hexdigest()[:8], kind=kind, name=name,
                        metric=metric, count=len(rows), mean=round(mean, 3), baseline=None if base is None else round(base, 3),
                        lift=None if lift is None else round(lift, 1), fictional=fictional, text=text))
    return sorted(out, key=lambda x: -(abs(x['lift']) if x['lift'] is not None else -1))


def prediction_check(result):
    if not result.get('prediction'):
        return ''
    if result.get('baseline') is None:
        return 'No baseline to check the prediction against.'
    return 'Beat baseline' if result['value'] > result['baseline'] else 'Did not beat baseline'


def next_questions(learned, complete_fn=None):
    """Turn learnings into listening prompts. Uses AI when supplied, rules otherwise."""
    if not learned:
        return []
    if complete_fn:
        lines = '\n'.join(f"[{l['id']}] {l['text']}" for l in learned[:10])
        raw = complete_fn('You turn marketing results into curious, specific research questions. Do not claim causation. JSON only.',
                          f'RESULTS:\n{lines}\n\nReturn {{"questions": ["3 to 5 questions to investigate by listening to customers, '
                          'reviews, forums or competitors, each naming the result ID it comes from"]}}')
        return [str(q) for q in parse_json(raw).get('questions', [])][:5]
    out = []
    for l in learned[:5]:
        if l['lift'] is None:
            continue
        direction = 'outperformed' if l['lift'] > 0 else 'underperformed'
        out.append(f"Why might {l['name']} have {direction} on {METRICS[l['metric']].lower()}? "
                   f"What are customers saying about it in reviews, enquiries or forums? [{l['id']}]")
    return out


def ai_questions(learned):
    return next_questions(learned, complete_fn=lambda s, p: complete(s, p, model=FAST_MODEL, max_tokens=600))


def demo_results(entries):
    """Deterministic, clearly fictional results so the loop can be shown in a demo."""
    rows = []
    for e in entries:
        if e.get('status') == 'Rejected':
            continue
        seed = int(hashlib.sha256(e['id'].encode()).hexdigest()[:8], 16)
        if e['channel'] == 'Email':
            rows.append(dict(entry_id=e['id'], metric='open_rate', value=round(32 + seed % 180 / 10, 1), baseline=38.0))
            rows.append(dict(entry_id=e['id'], metric='click_rate', value=round(1.8 + seed % 40 / 10, 1), baseline=3.0))
        elif e['channel'] not in ('SMS',):
            boost = 1.0 if e.get('selection_category') == 'signals' else 0.0
            rows.append(dict(entry_id=e['id'], metric='engagement_rate', value=round(2.0 + boost + seed % 30 / 10, 1), baseline=3.0))
    return rows
