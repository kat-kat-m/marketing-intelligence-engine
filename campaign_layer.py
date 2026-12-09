"""Campaign briefs, content alignment and optional calendar overlays."""
from datetime import date
from html import escape
import uuid
import streamlit as st
from audience_regions import matches_market, normalize_region

MEDIA=['Outdoor','Paid social','Display','Search','TV / video','Radio','Partnerships']
CONTENT=['Email','Instagram','Facebook','TikTok','X (Twitter)','LinkedIn','SMS','Paid social','Paid search','Display advertising']


def phase(brief, day):
    if day < brief['launch']: return 'Teaser'
    if day == brief['launch']: return 'Launch'
    if day >= brief['followup']: return 'Follow-up'
    return 'Support'


def fits(brief, entry):
    return (brief.get('active',True) and brief['start']<=entry['date']<=brief['end']
            and matches_market(brief['markets'],entry.get('market','US'))
            and entry['channel'] in brief['channels']
            and (not brief.get('product_ids') or set(entry['product_ids'])<=set(brief['product_ids'])))


def align(entry, briefs, market='US'):
    e=dict(entry,market=market)
    e['alignment_ids']=[b['id'] for b in briefs if fits(b,e) and e['date']>=b.get('embargo',b['start'])]
    return e


def alignment_issues(entry, briefs):
    by_id={b['id']:b for b in briefs}
    issues=[]
    for bid in entry.get('alignment_ids',[]):
        b=by_id.get(bid)
        if b is None: issues.append('A linked campaign is no longer available. Review the links.'); continue
        if not fits(b,entry): issues.append(b['name']+': date, market, channel or products no longer match the brief.')
        if entry['date']<b.get('embargo',b['start']): issues.append(b['name']+': entry is before its content embargo.')
        if set(b.get('conflicts',[])) & set(entry.get('alignment_ids',[])):
            issues.append(b['name']+': conflicting campaign messages are linked to the same entry.')
    return list(dict.fromkeys(issues))


def save_brief(store, brief):
    if not brief['name'].strip() or not brief['message'].strip() or not brief['audience'].strip():
        raise ValueError('Add a campaign name, message and audience.')
    if not brief['start']<=brief['launch']<=brief['followup']<=brief['end']:
        raise ValueError('Use start ≤ launch ≤ follow-up ≤ end.')
    if not brief['start']<=brief['embargo']<=brief['end']:
        raise ValueError('The content embargo must be within the campaign period.')
    if not brief['markets'] or not brief['channels']:
        raise ValueError('Choose at least one market and supporting content channel.')
    briefs=store.get('campaign_briefs',[])
    old=next((b for b in briefs if b['id']==brief['id']),None)
    if old and all(old.get(k)==v for k,v in brief.items() if k!='version'): return
    saved=dict(brief,version=(old or {}).get('version',0)+1)
    store.put('campaign_briefs',[b for b in briefs if b['id']!=saved['id']]+[saved])
    history=store.get('campaign_history_'+saved['id'],[])
    store.put('campaign_history_'+saved['id'],history+[saved])
    for e in store.entries():
        # Also flag unlinked items newly covered by a changed campaign.
        if saved['id'] in e.get('alignment_ids',[]) or fits(saved,e) or (old and fits(old,e)):
            store.save(dict(e,stale=True))


def render_briefs(store, products):
    section=st.segmented_control('Manage planning context',['Campaign briefs','Business events'],default='Campaign briefs')
    if section=='Business events':
        render_events(store,products)
        return
    st.subheader(':material/campaign: Wider marketing campaigns')
    st.caption('Record the message, markets, media schedule and content support your calendar needs to align with.')
    briefs=store.get('campaign_briefs',[])
    chosen=st.selectbox('Campaign brief',['New campaign']+[b['id'] for b in briefs],format_func=lambda x:next((b['name'] for b in briefs if b['id']==x),x))
    b=next((b for b in briefs if b['id']==chosen),{})
    with st.form('campaign_brief'):
        name=st.text_input('Campaign name',b.get('name',''),placeholder='Black Friday Sale or Travel deeper')
        cols=st.columns(2)
        kind=cols[0].selectbox('Campaign type',['Brand','Sale','Launch','Other'],index=['Brand','Sale','Launch','Other'].index(b.get('kind','Brand')))
        scope=cols[1].selectbox('Scope',['Global','Regional','Local'],index=['Global','Regional','Local'].index(b.get('scope','Global')))
        markets=st.text_input('Markets (separate with semicolons)', ';'.join(b.get('markets',['Global'])),help='Global applies everywhere. Otherwise use the same market names as your content entries, such as US or UK.')
        audience=st.text_input('Intended audience',b.get('audience',''))
        message=st.text_area('Core message',b.get('message',''))
        cols=st.columns(2)
        start=cols[0].date_input('Starts',date.fromisoformat(b.get('start','2026-11-01')))
        end=cols[1].date_input('Ends',date.fromisoformat(b.get('end','2026-11-30')))
        cols=st.columns(3)
        launch=cols[0].date_input('Launch date',date.fromisoformat(b.get('launch','2026-11-01')))
        followup=cols[1].date_input('Follow-up starts',date.fromisoformat(b.get('followup','2026-11-30')))
        embargo=cols[2].date_input('Content permitted from',date.fromisoformat(b.get('embargo','2026-11-01')))
        media=st.multiselect('Media running alongside content',MEDIA,default=b.get('media',[]))
        channels=st.multiselect('Supporting content channels',CONTENT,default=b.get('channels',['Email','Instagram','Facebook']))
        counts={}
        for channel in channels:
            counts[channel]=st.number_input('Required '+channel+' entries across campaign',0,100,int(b.get('required',{}).get(channel,0)),key='required_'+channel)
        pids=st.multiselect('Eligible products (blank means all)',[p['product_id'] for p in products],default=b.get('product_ids',[]),format_func=lambda pid:next(p.get('trip_name',p.get('name',pid)) for p in products if p['product_id']==pid))
        restrictions=st.text_area('Approved claims, offer terms and restrictions',b.get('restrictions',''))
        creative=st.text_input('Creative brief link (optional)',b.get('creative',''))
        conflicts=st.multiselect('Must not appear in the same entry as',[c['id'] for c in briefs if c['id']!=b.get('id')],default=b.get('conflicts',[]),format_func=lambda x:next(c['name'] for c in briefs if c['id']==x))
        active=st.checkbox('Campaign is active',b.get('active',True))
        if st.form_submit_button('Save campaign brief',type='primary'):
            try:
                save_brief(store,dict(id=b.get('id','BRIEF-'+uuid.uuid4().hex[:10]),name=name.strip(),kind=kind,scope=scope,markets=[m.strip() for m in markets.split(';') if m.strip()],audience=audience.strip(),message=message.strip(),start=start.isoformat(),end=end.isoformat(),launch=launch.isoformat(),followup=followup.isoformat(),embargo=embargo.isoformat(),media=media,channels=channels,required=counts,product_ids=pids,restrictions=restrictions.strip(),creative=creative.strip(),conflicts=conflicts,active=active))
                st.success('Campaign saved. Related entries are flagged for review; existing edits remain intact.')
                st.rerun()
            except ValueError as exc: st.error(str(exc))
    if b:
        with st.expander('Campaign brief history'):
            st.json(store.get('campaign_history_'+b['id'],[]))


def render_alignment(store, entry):
    briefs=store.get('campaign_briefs',[])
    selected=entry.get('alignment_ids',[])
    for b in briefs:
        if b['id'] in selected:
            st.info('Supports '+b['name']+' · '+phase(b,entry['date'])+'\n\n'+b['message'],icon=':material/campaign:')
            with st.expander(b['name']+' · brief and restrictions'):
                st.write('Audience: '+b['audience'])
                st.write('Media: '+(', '.join(b['media']) or 'Not specified'))
                st.write(b['restrictions'] or 'No additional restrictions recorded.')
                if b.get('creative','').startswith(('https://','http://')): st.link_button('Creative brief',b['creative'])
    return alignment_issues(entry,briefs)


def alignment_inputs(store, entry):
    briefs=store.get('campaign_briefs',[])
    market=st.text_input('Content market',entry.get('market','US'))
    ids=[b['id'] for b in briefs]
    linked=st.multiselect('Supports wider campaigns',ids,default=[bid for bid in entry.get('alignment_ids',[]) if bid in ids],format_func=lambda bid:next(b['name'] for b in briefs if b['id']==bid))
    if linked:
        st.caption('Confirm the audience, core message, claims and creative fit before saving and approving.')
    return market.strip(),linked


def overlay_controls(store, workbook=None):
    show_sales=st.sidebar.toggle('Sales periods overlay',value=True,key='show_sales_overlay')
    show_campaigns=st.sidebar.toggle('Wider campaigns overlay',value=True,key='show_wider_overlay')
    show_events=st.sidebar.toggle('Business events overlay',value=True,key='show_events_overlay')
    scopes=st.sidebar.multiselect('Campaign scope',['Global','Regional','Local'],default=['Global','Regional','Local'])
    market=st.sidebar.text_input('Campaign market',value=store.get('planning_market','US'),key='overlay_market')
    result=[]
    for b in store.get('campaign_briefs',[]):
        if b.get('active',True) and b['scope'] in scopes and matches_market(b['markets'],market) and (show_sales if b['kind']=='Sale' else show_campaigns):
            result.append(b)
    for event in store.get('business_events',[]):
        if show_events and event.get('active',True) and event['scope'] in scopes and matches_market(event['markets'],market):
            result.append(event)
    for c in (workbook or {}).get('Campaigns',[]):
        kind='Sale' if c['priority']==1 else 'Launch'
        if 'Local' in scopes and normalize_region(market)=='US' and (show_sales if kind=='Sale' else show_events):
            result.append(dict(id='WORKBOOK-'+c['campaign_id'],name=c['name'],start=c['start_date'],end=c['start_date'] if kind=='Launch' else c['end_date'],kind=kind,message=c['offer'],scope='Local · US',media=[],restrictions=c['terms'],workbook=True))
    st.sidebar.caption('Overlays change the view only. They do not add, remove or reschedule content.')
    return result


def campaign_bars(briefs, start, end, key):
    markup=ribbon_html(briefs,start,end)
    if markup: st.html(markup)


def ribbon_html(briefs,start,end):
    """Use one grid track per date so a ribbon truly spans its day cells."""
    rows=[]
    days=(end-start).days+1
    for b in briefs:
        left=max(date.fromisoformat(b['start']),start)
        right=min(date.fromisoformat(b['end']),end)
        if left>right: continue
        first=(left-start).days+1;span=(right-left).days+1
        colour,text=('#f1c775','#5b3500') if b['kind']=='Sale' else ('#bce6d5','#164c3c') if b['kind'] in ('Business event','Launch') else ('#c9dff6','#234766')
        left_radius='0' if b['start']<start.isoformat() else '8px'
        right_radius='0' if b['end']>end.isoformat() else '8px'
        radii=f'{left_radius} {right_radius} {right_radius} {left_radius}'
        label=('‹ ' if b['start']<start.isoformat() else '')+b['name']+(' ›' if b['end']>end.isoformat() else '')
        details=escape(b['start']+' – '+b['end']+' · '+b.get('scope','Global'))
        description=escape(b.get('message',''))
        media=escape(', '.join(b.get('media',[])))
        restrictions=escape(b.get('restrictions',''))
        title=escape(b['name']+' · '+b['start']+' to '+b['end'],quote=True)
        rows.append(f'''<div class="campaign-ribbon-row" style="grid-template-columns:repeat({days},minmax(0,1fr))">
<details class="campaign-ribbon" style="grid-column:{first}/span {span};--ribbon-bg:{colour};--ribbon-text:{text};border-radius:{radii}">
<summary title="{title}">{escape(label)}</summary><div class="campaign-ribbon-detail"><strong>{escape(b['name'])}</strong><p>{details}</p><p>{description}</p>{'<p>Media: '+media+'</p>' if media else ''}{'<p>'+restrictions+'</p>' if restrictions else ''}</div></details></div>''')
    if not rows: return ''
    return '''<style>
.campaign-ribbon-row{display:grid;gap:.5rem;margin:0 0 6px;width:100%;align-items:start}
.campaign-ribbon{background:var(--ribbon-bg);color:var(--ribbon-text);min-width:0;box-shadow:inset 0 -2px 0 #0000000d}
.campaign-ribbon summary{font-size:13px;font-weight:700;line-height:20px;padding:7px 12px;cursor:pointer;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;list-style:none}
.campaign-ribbon summary::-webkit-details-marker{display:none}
.campaign-ribbon summary:focus-visible{outline:3px solid #701f3e;outline-offset:2px}
.campaign-ribbon-detail{padding:8px 12px 12px;font-size:13px;overflow-wrap:anywhere}
.campaign-ribbon-detail p{margin:6px 0}
</style>'''+''.join(rows)


def save_event(store,event):
    if not event['name'].strip() or not event['message'].strip() or not event['markets']:
        raise ValueError('Add an event name, description and at least one market.')
    if event['end']<event['start']:
        raise ValueError('Event end must be on or after its start.')
    events=store.get('business_events',[])
    old=next((e for e in events if e['id']==event['id']),None)
    saved=dict(event,version=(old or {}).get('version',0)+1)
    store.put('business_events',[e for e in events if e['id']!=saved['id']]+[saved])
    history=store.get('event_history_'+saved['id'],[])
    store.put('event_history_'+saved['id'],history+[saved])
    for entry in store.entries():
        if set(entry['product_ids']) & set(saved.get('product_ids',[])):
            if saved['start']<=entry['date']<=saved['end'] or (old and old['start']<=entry['date']<=old['end']):
                store.save(dict(entry,stale=True))


def render_events(store,products):
    st.subheader(':material/event: Business events')
    st.caption('Add product launches, announcements, trade shows or other milestones. Events add context; they never override product availability or launch restrictions.')
    events=store.get('business_events',[])
    selected=st.selectbox('Business event',['New event']+[e['id'] for e in events],format_func=lambda eid:next((e['name'] for e in events if e['id']==eid),eid))
    current=next((e for e in events if e['id']==selected),{})
    with st.form('business_event'):
        name=st.text_input('Event name',current.get('name',''),placeholder='Sri Lanka product launch')
        kinds=['Product launch','Brand announcement','Trade show','Business milestone','Other']
        kind=st.selectbox('Event type',kinds,index=kinds.index(current.get('event_type','Product launch')))
        one_day=st.checkbox('One-day event',current.get('start')==current.get('end'))
        start=st.date_input('Event starts',date.fromisoformat(current.get('start','2026-11-09')))
        end=st.date_input('Event ends',date.fromisoformat(current.get('end','2026-11-09')))
        st.caption('For a one-day event, only the start date is used.')
        scope=st.selectbox('Event scope',['Global','Regional','Local'],index=['Global','Regional','Local'].index(current.get('scope','Global')))
        markets=st.text_input('Event markets', ';'.join(current.get('markets',['Global'])))
        pids=st.multiselect('Related products',[p['product_id'] for p in products],default=current.get('product_ids',[]),format_func=lambda pid:next(p.get('trip_name',p.get('name',pid)) for p in products if p['product_id']==pid))
        message=st.text_area('Why this matters for the content plan',current.get('message',''))
        owner=st.text_input('Event owner (optional)',current.get('owner',''))
        active=st.checkbox('Show this event',current.get('active',True))
        if st.form_submit_button('Save business event',type='primary'):
            try:
                event=dict(id=current.get('id','EVENT-'+uuid.uuid4().hex[:10]),name=name.strip(),kind='Business event',event_type=kind,start=start.isoformat(),end=(start if one_day else end).isoformat(),scope=scope,markets=[m.strip() for m in markets.split(';') if m.strip()],product_ids=pids,message=message.strip(),owner=owner.strip(),active=active)
                save_event(store,event)
                st.success('Business event saved. Related product content in its date range is marked for review.')
                st.rerun()
            except ValueError as exc: st.error(str(exc))
    if current:
        for p in products:
            if p['product_id'] in current.get('product_ids',[]) and p.get('launch_date') and kind=='Product launch' and current['start']!=p['launch_date']:
                st.warning(p.get('trip_name',p['product_id'])+' has a different launch date in product data: '+p['launch_date']+'. Reconcile the dates before promotion.')
        with st.expander('Event history'): st.json(store.get('event_history_'+current['id'],[]))


def campaign_audit(store):
    briefs=store.get('campaign_briefs',[])
    entries=store.entries()
    messages=[]
    for b in briefs:
        if not b.get('active',True): continue
        for channel,count in b.get('required',{}).items():
            planned=sum(b['id'] in e.get('alignment_ids',[]) and e['channel']==channel and e['status']!='Rejected' and not alignment_issues(e,briefs) for e in entries)
            if planned<count: messages.append(f"{b['name']}: {channel} needs {count-planned} more supporting entries ({planned}/{count} planned).")
    seen={}
    for e in entries:
        if e['status']=='Rejected': continue
        k=(e['date'],e['channel'],e.get('market','US'),e['audience'].strip().lower())
        seen.setdefault(k,[]).append(e)
        messages.extend(alignment_issues(e,briefs))
    for group in seen.values():
        if len(group)>1: messages.append(group[0]['date']+' · '+group[0]['channel']+': overlapping entries target the same audience and market.')
    return list(dict.fromkeys(messages))
