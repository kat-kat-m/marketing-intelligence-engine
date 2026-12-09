"""Deterministic calendar rules and durable SQLite storage."""
import hashlib
import json
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import pandas as pd
from proposal_context import EMAIL_OBJECTIVES, SEND_TIME, SEND_ZONE, demo_context
from plan_window import data_window, window_label

ROOT = Path(__file__).parent
DEFAULT_PRIORITIES=['sale','launch','opportunities','signals']
AD_CHANNELS=['Paid social','Paid search','Display advertising']
REQUIRED = {
    'Settings': ['setting', 'value'],
    'Products': ['product_id','trip_name','price_usd','available_seats','capacity_seats','launch_date','departure_date','audience','status'],
    'Sales': ['sales_id','booking_month','product_id','booked_travellers','gross_booking_value_usd'],
    'Campaigns': ['campaign_id','name','start_date','end_date','priority','product_ids','offer','audience','terms'],
    'Signals': ['signal_id','observed_date','theme','summary','product_ids','source_ref','verified'],
}

def validate(sheets):
    errors = []
    data = {}
    for name, cols in REQUIRED.items():
        if name not in sheets:
            errors.append(f'{name}: missing sheet.'); continue
        df = sheets[name].copy().fillna('')
        if df.empty:
            errors.append(f'{name}: include at least one data row.')
        missing = set(cols) - set(df.columns)
        if missing:
            errors.append(f'{name}: missing columns {", ".join(sorted(missing))}.'); continue
        key = cols[0]
        if df[key].astype(str).str.strip().eq('').any() or df[key].duplicated().any():
            errors.append(f'{name}: {key} must be nonempty and unique.')
        for col in cols:
            if df[col].astype(str).str.strip().eq('').any():
                errors.append(f'{name}: {col} contains empty values.')
        numeric = {'Products':['price_usd','available_seats','capacity_seats'], 'Sales':['booked_travellers','gross_booking_value_usd'], 'Campaigns':['priority']}.get(name, [])
        numeric += [c for c in {'Products':['days'], 'Sales':['cancelled_travellers']}.get(name,[]) if c in df.columns]
        for col in numeric:
            values = pd.to_numeric(df[col], errors='coerce')
            if values.isna().any() or (~values.map(lambda x: pd.notna(x) and float('-inf') < x < float('inf'))).any() or (values < 0).any():
                errors.append(f'{name}: {col} must contain finite nonnegative numbers.')
            elif col not in ['price_usd','gross_booking_value_usd'] and (values % 1 != 0).any():
                errors.append(f'{name}: {col} must contain whole numbers.')
            df[col] = values
        for col in {'Products':['launch_date','departure_date'],'Sales':['booking_month'],'Campaigns':['start_date','end_date'],'Signals':['observed_date']}.get(name, []):
            values = pd.to_datetime(df[col], errors='coerce')
            if values.isna().any(): errors.append(f'{name}: invalid {col}; use YYYY-MM-DD.')
            df[col] = values.dt.strftime('%Y-%m-%d')
        data[name] = df.to_dict('records')
    if errors: raise ValueError('\n'.join(errors))
    pids = {p['product_id'] for p in data['Products']}
    for name in ['Sales','Campaigns','Signals']:
        field = 'product_id' if name == 'Sales' else 'product_ids'
        for row in data[name]:
            unknown = set(str(row[field]).split(';')) - pids
            if unknown: errors.append(f'{name} {row[REQUIRED[name][0]]}: unknown products {sorted(unknown)}.')
    for p in data['Products']:
        if p['available_seats'] > p['capacity_seats']: errors.append(f"{p['product_id']}: available seats exceed capacity.")
        if p['departure_date'] < p['launch_date']: errors.append(f"{p['product_id']}: departure precedes launch.")
    for c in data['Campaigns']:
        if c['end_date'] < c['start_date']: errors.append(f"{c['campaign_id']}: end date precedes start date.")
    if errors: raise ValueError('\n'.join(errors))
    return data

class Store:
    def __init__(self, path=ROOT / 'planner.sqlite'):
        self.db = sqlite3.connect(path)
        self.db.execute('CREATE TABLE IF NOT EXISTS state (key TEXT PRIMARY KEY, value TEXT)')
        self.db.execute('CREATE TABLE IF NOT EXISTS entries (id TEXT PRIMARY KEY, value TEXT)')
        self.db.execute('CREATE TABLE IF NOT EXISTS versions (id TEXT, version INTEGER, changed_at TEXT, value TEXT)')
        self.db.commit()

    def get(self, key, default=None):
        row = self.db.execute('SELECT value FROM state WHERE key=?', (key,)).fetchone()
        return json.loads(row[0]) if row else default

    def put(self, key, value):
        self.db.execute('INSERT OR REPLACE INTO state VALUES (?,?)', (key,json.dumps(value)))
        self.db.commit()

    def entries(self):
        return sorted([json.loads(r[0]) for r in self.db.execute('SELECT value FROM entries')], key=lambda e:(e['date'],e['channel'],e['id']))

    def save(self, entry, approve_by=None, review_status=None):
        if review_status not in (None, 'Rejected'):
            raise ValueError('Unsupported review status.')
        old = next((e for e in self.entries() if e['id']==entry['id']), None)
        e = dict(entry)
        e['version'] = (old or {}).get('version',0)+1
        e['status'] = review_status or ('Approved' if approve_by else 'Draft')
        e['approved_by'] = approve_by or ''
        e['approved_at'] = datetime.now().isoformat(timespec='seconds') if approve_by else ''
        e['content_approval_valid'] = False
        with self.db:
            self.db.execute('INSERT OR REPLACE INTO entries VALUES (?,?)',(e['id'],json.dumps(e)))
            self.db.execute('INSERT INTO versions VALUES (?,?,?,?)',(e['id'],e['version'],datetime.now().isoformat(),json.dumps(e)))
        return e

    def delete(self, eid):
        e = next(e for e in self.entries() if e['id']==eid)
        e['status']='Deleted'
        with self.db:
            self.db.execute('INSERT INTO versions VALUES (?,?,?,?)',(eid,e['version']+1,datetime.now().isoformat(),json.dumps(e)))
            self.db.execute('DELETE FROM entries WHERE id=?',(eid,))

    def import_data(self, data):
        old = self.get('inputs')
        if old == data: return
        # A conservative invalidation protects against changed sales rankings and priorities too.
        with self.db:
            self.db.execute('INSERT OR REPLACE INTO state VALUES (?,?)',('inputs',json.dumps(data)))
            for e in self.entries():
                e['stale'] = True
                self.save(e)

def eligible(p, day):
    return p['available_seats'] > 0 and p['launch_date'] <= day <= p['departure_date'] and p['status'].lower() != 'sold out'

def constraints(e, data):
    errors=[]
    if e.get('channel')=='Email' and e.get('objective') not in EMAIL_OBJECTIVES:
        errors.append('Email objective must be Reengagement, Branding or Conversion. Save the updated proposal before approving.')
    if e.get('send_time'):
        try: datetime.strptime(e['send_time'],'%H:%M')
        except ValueError: errors.append('Use a send time in HH:MM format.')
    if e.get('send_timezone'):
        try: ZoneInfo(e['send_timezone'])
        except (ZoneInfoNotFoundError,ValueError): errors.append('Choose a valid send time zone.')
    ps={p['product_id']:p for p in data['Products']}
    try: date.fromisoformat(e['date'])
    except ValueError: return ['Choose a valid scheduled date.']
    start, end = data_window(data)
    if not start.isoformat() <= e['date'] <= end.isoformat(): errors.append(f'Choose a date in {window_label(start)}.')
    for field in ['channel','audience','objective','topic','rationale']:
        if not (e.get(field) or '').strip(): errors.append(f'{field.title()} is required.')
    if not e['product_ids']: errors.append('Select at least one product.')
    if not e.get('source_ids'): errors.append('Select supporting sources.')
    for pid in e['product_ids']:
        if pid not in ps: errors.append(f'Unknown product {pid}.'); continue
        if not eligible(ps[pid],e['date']): errors.append(f'{pid}: unavailable, before launch, or after departure.')
        if ps[pid]['available_seats'] <= 3 and e['objective']=='Acquisition': errors.append(f'{pid}: limited inventory; use a targeted retention objective.')
    if e.get('campaign_id'):
        c=next((c for c in data['Campaigns'] if c['campaign_id']==e['campaign_id']),None)
        if not c: errors.append('Unknown campaign.')
        else:
            if not c['start_date'] <= e['date'] <= c['end_date']: errors.append('Date falls outside campaign dates.')
            if not set(e['product_ids']) <= set(c['product_ids'].split(';')): errors.append('Products are not eligible for this campaign.')
            if e.get('terms') != c['terms'] or e.get('offer') != c['offer']: errors.append('Campaign offer and terms must match current inputs.')
    valid_sources={str(row[REQUIRED[name][0]]) for name in REQUIRED for row in data[name]}
    valid_sources.update(['U01','U02'])
    if set(e.get('source_ids',[]))-valid_sources: errors.append('Unknown source references; review the entry.')
    return errors

def opportunities(data):
    df=pd.DataFrame(data['Sales'])
    months=sorted(df['booking_month'].unique())
    result=[]
    for p in data['Products']:
        rows=df[df.product_id==p['product_id']]
        first=float(rows[rows.booking_month==months[0]].booked_travellers.sum()) if months else 0
        last=float(rows[rows.booking_month==months[-1]].booked_travellers.sum()) if months else 0
        change=(last-first)/first*100 if first else None
        result.append((p,change,f"Synthetic booked travellers before cancellations: {first:g} ({months[0]}) → {last:g} ({months[-1]}), {change:+.1f}%. No cause inferred." if change is not None else 'Synthetic history has no nonzero starting volume; no percentage inferred.',rows.sales_id.tolist()))
    return sorted(result,key=lambda x:-(abs(x[1]) if x[1] is not None else 0))

def generate(data, social=3, email=1, sale_email=2, channels=None, sms=0, priority_order=None, ads=0):
    priority_order=list(DEFAULT_PRIORITIES if priority_order is None else priority_order)
    if not all(isinstance(item,str) for item in priority_order) or len(priority_order)!=4 or set(priority_order)!=set(DEFAULT_PRIORITIES):
        raise ValueError('Rank each of the four planning priorities exactly once.')
    rank={item:i for i,item in enumerate(priority_order)}
    selected_channels = channels if channels is not None else ['Instagram','Facebook','Email']
    social_channels = [c for c in selected_channels if c not in ['Email','SMS']+AD_CHANNELS]
    advertising_channels=[c for c in selected_channels if c in AD_CHANNELS]
    products={p['product_id']:p for p in data['Products']}
    ranked=opportunities(data)
    out=[]
    month_first,month_last=data_window(data)
    span=(month_last-month_first).days+1
    for start in [month_first+timedelta(days=i) for i in range(span) if i==0 or (month_first+timedelta(days=i)).weekday()==0]:
        end=min(month_last,start+timedelta(days=6-start.weekday()))
        days=[start+timedelta(days=i) for i in range((end-start).days+1)]
        sale=any(c['priority']==1 and c['start_date']<=end.isoformat() and c['end_date']>=start.isoformat() for c in data['Campaigns'])
        for channel,count in [('Social',social if social_channels else 0),('Email',(max(email,sale_email) if sale else email) if 'Email' in selected_channels else 0),('SMS',sms if 'SMS' in selected_channels else 0),('Ads',ads if advertising_channels else 0)]:
            for i in range(min(count,len(days))):
                day=days[min(len(days)-1, int(i*len(days)/max(count,1)))].isoformat()
                campaigns=sorted([c for c in data['Campaigns'] if c['start_date']<=day<=c['end_date']],key=lambda c:c['priority'])
                c=next((c for c in campaigns if any(eligible(products[p],day) and products[p]['available_seats']>3 for p in c['product_ids'].split(';'))),None)
                choices=[r for r in ranked if eligible(r[0],day) and r[0]['available_seats']>3]
                signal_options=[(r,s) for r in choices for s in data['Signals'] if r[0]['product_id'] in s['product_ids'].split(';') and s['observed_date']<=day]
                reserved=bool(c) and i==0
                campaign_category=('sale' if c['priority']==1 else 'launch') if c else None
                options=([campaign_category] if c else [])+(['opportunities'] if choices else [])
                if signal_options and (i>=2 or rank['signals']<rank['opportunities']): options.append('signals')
                # After two product stories, signals can fill a remaining non-campaign gap.
                if not c and i>=2 and signal_options and 'opportunities' in options: options.remove('opportunities')
                if not options: continue
                category=campaign_category if reserved else min(options,key=lambda kind:rank[kind])
                if category not in ('sale','launch'): c=None
                offer=terms=''; cid=''
                if c:
                    pids=[p for p in c['product_ids'].split(';') if eligible(products[p],day) and products[p]['available_seats']>3]
                    cid=c['campaign_id']; topic=c['name']; audience=c['audience']; offer=c['offer']; terms=c['terms']; sources=[cid]+pids
                    rationale=f"Synthetic campaign {cid}, priority {c['priority']}; dates and listed-departure eligibility checked."
                else:
                    choices=[r for r in ranked if eligible(r[0],day) and r[0]['available_seats']>3]
                    if not choices: continue
                    p,change,rationale,sources=choices[(len(out)//2)%len(choices)]
                    pids=[p['product_id']]; sources=sources+pids; topic=p['trip_name']; audience=p['audience']
                    if category=='signals':
                        (p,change,rationale,source_rows),signal=signal_options[(len(out)//2)%len(signal_options)]
                        pids=[p['product_id']];sources=source_rows+pids+[signal['signal_id']]
                        audience=p['audience'];topic=signal['theme']+' — '+p['trip_name']
                for actual in (social_channels if channel=='Social' else advertising_channels if channel=='Ads' else [channel]):
                    identity=f'{day}|{actual}'
                    entry=dict(id='CAL-'+hashlib.sha256(identity.encode()).hexdigest()[:12],date=day,channel=actual,audience=audience,objective='Acquisition',topic=topic,product_ids=pids,campaign_id=cid,source_ids=sources,rationale=rationale,offer=offer,terms=terms,synthetic=True,stale=False,selection_category=category,reserved_campaign_slot=reserved,priority_order=priority_order)
                    context=demo_context(entry,data)
                    entry.update(rationale=context['why'],send_time=SEND_TIME,send_timezone=SEND_ZONE)
                    if actual=='Email':
                        entry.update(objective=context['objective'],topic=context['topic'],audience=context['audience'])
                    out.append(entry)
    return out
