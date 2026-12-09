"""Dated public-source snapshots and marketer-entered competitor observations."""
from datetime import date
from urllib.parse import urlsplit
import uuid
import pandas as pd
import streamlit as st

PUBLIC_BASELINE = [
    dict(competitor='Intrepid Travel',channel='Email signup',observed='2026-11-02',
         observation='US signup page combines travel inspiration with a $100 incentive, subject to terms.',
         url='https://www.intrepidtravel.com/us/subscribe',
         response='Test a clear value proposition for existing subscribers. Use only your own approved offers; do not copy this incentive.'),
    dict(competitor='G Adventures',channel='Email signup',observed='2026-11-02',
         observation='Newsletter signup promises promotions, travel stories and practical tips.',
         url='https://www.gadventures.com/subscriptions/newsletters/',
         response='Balance conversion emails with useful destination stories for subscribers whose interests match the product.'),
    dict(competitor='G Adventures',channel='Website promotion',observed='2026-11-02',
         observation='Deals page organizes offers by region and highlights seasonal promotions.',
         url='https://www.gadventures.com/travel-deals/',
         response='Make your own eligible destinations and terms easy to scan. Compare product value before proposing a discount.'),
]

ACTIVITY_CHANNELS=['Email','Website promotion','Paid media','Social media']
SOCIAL_CHANNELS=['Instagram','Facebook','TikTok','LinkedIn','X (Twitter)','YouTube','Pinterest','Social media']


def activity_channel(row):
    if row.get('activity_category') in ACTIVITY_CHANNELS: return row['activity_category']
    if row['channel'] in ('Email','Email signup'): return 'Email'
    if row['channel'] in SOCIAL_CHANNELS: return 'Social media'
    if row['channel'] in ('Paid media','Paid social','Paid search','Display'): return 'Paid media'
    return 'Website promotion'


def suggested_competitors(store,demo=False):
    industry=store.get('profile',{}).get('industry','').lower()
    if demo or any(word in industry for word in ['travel','tourism','tour operator']):
        return [dict(name='G Adventures',website='https://www.gadventures.com',reason='Small-group adventure travel overlaps with this travel workspace.'),
                dict(name='Intrepid Travel',website='https://www.intrepidtravel.com',reason='Small-group, experience-led travel overlaps with this travel workspace.')]
    return []


def competitor_list(store,demo=False):
    saved=store.get('competitor_watchlist')
    if saved is not None:
        names={c['name'].casefold() for c in saved}
        additions=[dict(item,id='WATCH-'+uuid.uuid4().hex[:10],suggested=True,active=True) for item in suggested_competitors(store,demo) if item['name'].casefold() not in names]
        if additions:
            saved+=additions
            store.put('competitor_watchlist',saved)
        return saved
    saved=[dict(item,id='WATCH-'+uuid.uuid4().hex[:10],suggested=True,active=True) for item in suggested_competitors(store,demo)]
    names={c['name'].casefold() for c in saved}
    for row in store.get('competitor_observations',[]):
        if row['competitor'].casefold() not in names:
            saved.append(dict(id='WATCH-'+uuid.uuid4().hex[:10],name=row['competitor'],website='',reason='Added from your saved observations.',suggested=False,active=True))
            names.add(row['competitor'].casefold())
    store.put('competitor_watchlist',saved)
    return saved


def add_competitor(store,name,website=''):
    name=' '.join(name.split())
    if not name: raise ValueError('Enter a competitor name.')
    if website and not valid_url(website): raise ValueError('Use a full website address starting with https:// or http://.')
    items=store.get('competitor_watchlist',[])
    existing=next((c for c in items if c['name'].casefold()==name.casefold()),None)
    if existing:
        existing['active']=True
        if website: existing['website']=website
    else:
        items.append(dict(id='WATCH-'+uuid.uuid4().hex[:10],name=name,website=website,reason='Added by you.',suggested=False,active=True))
    store.put('competitor_watchlist',items)


def set_competitor_active(store,cid,active):
    items=store.get('competitor_watchlist',[])
    for item in items:
        if item['id']==cid: item['active']=active
    store.put('competitor_watchlist',items)


def manage_competitors(store,demo):
    items=competitor_list(store,demo)
    st.markdown('#### Competitors')
    st.caption('Suggested matches use your industry. Keep the relevant ones or add your own.')
    for competitor in [c for c in items if c['active']]:
        with st.container(border=True):
            info,action=st.columns([5,1],vertical_alignment='center')
            info.markdown('**'+competitor['name']+'**')
            info.caption(('Suggested by engine · ' if competitor['suggested'] else '')+competitor['reason'])
            if action.button('Remove',key='remove_'+competitor['id'],help='Hide this competitor and keep its saved observations.'):
                set_competitor_active(store,competitor['id'],False)
                st.rerun()
    with st.popover('Add competitor',icon=':material/add:'):
        with st.form('add_competitor'):
            name=st.text_input('Competitor name')
            website=st.text_input('Website (optional)',placeholder='https://…')
            if st.form_submit_button('Add competitor'):
                try:
                    add_competitor(store,name,website.strip());st.rerun()
                except ValueError as exc: st.error(str(exc))
    removed=[c for c in items if not c['active']]
    if removed:
        with st.expander('Removed competitors'):
            for c in removed:
                if st.button('Restore '+c['name'],key='restore_'+c['id']):
                    set_competitor_active(store,c['id'],True);st.rerun()
    return [c['name'] for c in items if c['active']]


def valid_url(value):
    try:
        parsed=urlsplit(value)
        return parsed.scheme in ('http','https') and bool(parsed.hostname) and not parsed.username and not parsed.password
    except ValueError:
        return False


def render_competitors(store, products, demo=False):
    st.subheader(':material/travel_explore: Competitor activity')
    st.caption('Observed activity → What it means → A possible response for your plan')
    baseline=PUBLIC_BASELINE if demo else []
    observations=store.get('competitor_observations',[])
    names=manage_competitors(store,demo)
    st.markdown('#### Activity channels')
    saved_channels=store.get('competitor_channel_filters',ACTIVITY_CHANNELS)
    selected_channels=[]
    for col,channel in zip(st.columns(4),ACTIVITY_CHANNELS):
        if col.toggle(channel,value=channel in saved_channels,key='activity_'+channel): selected_channels.append(channel)
    if selected_channels!=saved_channels: store.put('competitor_channel_filters',selected_channels)
    view=st.segmented_control('Competitor report',['Report','Log activity'],default='Report',key='competitor_view')
    if view=='Report':
        st.caption(('Demo public pages checked 2 November 2026. Signup pages describe email positioning, not actual sends. ' if demo else '')+'Logged emails, ads and social posts are marketer-entered observations. No automatic monitoring is connected.')
        if not names:
            st.info('Add or restore a competitor to start your report.')
            return
        chosen={name.casefold() for name in names}
        shown=[r for r in observations+baseline if r['competitor'].casefold() in chosen and activity_channel(r) in selected_channels]
        if not selected_channels:
            st.info('Turn on an activity channel to view observations.')
        elif not shown:
            st.info('No observations yet for these competitors and channels. Use Log activity to add an email, promotion, ad or social post.')
        st.caption(f'{len(shown)} source observations · {sum(r["channel"]=="Email" for r in shown)} delivered-email samples · {sum(activity_channel(r)=="Paid media" for r in shown)} paid-media samples · {sum(activity_channel(r)=="Social media" for r in shown)} social-post samples. Counts describe this collection, not competitor frequency or performance.')
        for row in shown:
            with st.container(border=True):
                st.markdown('**'+row['competitor']+' · '+row['channel']+'**')
                st.caption('Observed '+row['observed']+' · '+('Marketer-entered; not independently verified' if row.get('id') else 'Official public page snapshot'))
                st.write('**Observed:** '+row['observation'])
                st.write('**Suggested response:** '+row['response'])
                if row.get('product_ids'):
                    st.caption('Your product fit: '+', '.join(p.get('trip_name',p.get('name','')) for p in products if p['product_id'] in row['product_ids']))
                st.link_button('View source',row['url'])
        if shown:
            st.download_button('Download competitor report',pd.DataFrame(shown).to_csv(index=False),'competitor-report.csv','text/csv')
    else:
        if not names:
            st.info('Add or restore a competitor above before logging activity.')
            return
        st.caption('Log the email you received or the exact social post you reviewed. Use a public campaign/archive URL or post link and a short factual summary.')
        with st.form('log_competitor'):
            competitor=st.selectbox('Competitor',names)
            cols=st.columns(2)
            channel=cols[0].selectbox('Channel',ACTIVITY_CHANNELS)
            observed=cols[1].date_input('Observed date',date(2026,11,2))
            platform=st.text_input('Platform or network (optional)',placeholder='Instagram, Google Ads, Meta Ads…')
            url=st.text_input('Evidence link',placeholder='https://…')
            observation=st.text_area('What did they communicate?',placeholder='Subject or topic, offer and terms, audience cues, creative format and call to action. Record only what you observed.')
            pids=st.multiselect('Relevant products in your plan',[p['product_id'] for p in products],format_func=lambda pid:next(p.get('trip_name',p.get('name','')) for p in products if p['product_id']==pid))
            response=st.text_area('Recommended response',placeholder='Explain the fit with your audience and product facts. A competitor post alone does not prove demand or performance.')
            if st.form_submit_button('Save observation'):
                if not competitor.strip() or not observation.strip() or not response.strip() or not valid_url(url):
                    st.error('Add a competitor, factual observation, recommended response and valid public evidence link.')
                else:
                    observations.append(dict(id='COMP-'+uuid.uuid4().hex[:10],competitor=competitor.strip(),channel=platform.strip() if channel=='Social media' and platform.strip() else channel,activity_category=channel,platform=platform.strip(),observed=observed.isoformat(),url=url,observation=observation.strip(),response=response.strip(),product_ids=pids))
                    store.put('competitor_observations',observations)
                    st.success('Observation saved. It is available in your competitor report; your calendar has not been changed.')
