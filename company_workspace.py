"""Company-neutral local workspace; travel demo remains in its original database."""
from datetime import date, timedelta, time
from urllib.parse import urlsplit
import hashlib
import json
from io import BytesIO
import pandas as pd
import streamlit as st
from planner import ROOT, Store
from review_ui import proposal_summary, CHANNELS, proposal_card, feedback_form
from workflow_ui import workflow_panel
from proposal_context import EMAIL_OBJECTIVES, SEND_TIME, SEND_ZONE, objective_for_email, normalize_saved_email
from competitor_report import render_competitors
from channel_icons import channel_heading
from campaign_layer import render_briefs, overlay_controls, campaign_bars, campaign_audit, align, alignment_issues, render_alignment
from company_channels import render_company_channels
from campaign_assets import render_assets
from proposal_controls import product_input, region_input, region_name, normalize_region, save_region, campaign_assignment
from asset_previews import render_proposal_design
from ai_ui import render_ai_panel, render_bulk_ai
from listening_ui import render_listening
from learn_ui import render_learn
from workflow_ui import step_guide
from plan_window import workspace_path, month_start, month_end, shared_storage

STEPS = ['1 · Connect data sources', '2 · Strategy & controls', '3 · Calendar output', '4 · Campaign assets', '5 · Learn']
TEMPLATE = 'product_id,name,audience,description\nP01,Example service,Small business owners,Describe the service using verified facts\n'


def validate_catalog(frame):
    required = ['product_id', 'name', 'audience', 'description']
    missing = set(required) - set(frame.columns)
    if missing:
        raise ValueError('Missing columns: ' + ', '.join(sorted(missing)))
    raw=frame.copy()
    frame = frame[required].fillna('').astype(str).map(str.strip)
    if frame.empty or frame.eq('').any().any():
        raise ValueError('Include at least one product or service and fill every required field.')
    if frame.product_id.duplicated().any():
        raise ValueError('Each product_id must be unique.')
    if 'inventory_count' in raw:
        values=pd.to_numeric(raw['inventory_count'].replace('',None),errors='coerce')
        supplied=raw['inventory_count'].notna() & raw['inventory_count'].astype(str).str.strip().ne('')
        if (supplied & (values.isna() | ~values.between(0,1e12) | (values%1!=0))).any():
            raise ValueError('inventory_count must be a nonnegative whole number or blank.')
        frame['inventory_count']=[int(v) if pd.notna(v) else None for v in values]
    return json.loads(frame.to_json(orient='records'))


def read_catalog(upload):
    if upload.name.lower().endswith('.xlsx'):
        sheets=pd.read_excel(upload,sheet_name=None)
        frame=sheets.get('Products',next(iter(sheets.values())))
    elif upload.name.lower().endswith('.json'):
        content=json.load(upload)
        rows=content.get('products') if isinstance(content,dict) else content
        if not isinstance(rows,list):
            raise ValueError('JSON must be a list of products, or an object with a products list.')
        frame=pd.DataFrame(rows)
    else:
        frame=pd.read_csv(upload)
    return validate_catalog(frame)


def save_context(store, key, value):
    """Changes to planning context require a fresh review of previous entries."""
    if store.get(key) != value:
        store.put(key, value)
        for entry in store.entries():
            store.save(dict(entry, stale=True))


def propose(profile, products, controls, sources, observations=()):
    products=[p for p in products if p.get('inventory_count') != 0]
    if not products:
        return []
    start, end = date.fromisoformat(controls['start']), date.fromisoformat(controls['end'])
    out = []
    slot = 0
    for offset in range((end-start).days+1):
        day = start + timedelta(days=offset)
        if day.weekday() not in controls['weekdays']:
            continue
        product = products[slot % len(products)]
        slot += 1
        evidence = next((s for s in sources if s.get('product_id')==product['product_id'] and s.get('summary','').strip()), None)
        heard = next((o for o in observations if product['product_id'] in o.get('product_ids',[]) and o.get('status')!='Dismissed'), None)
        for channel in controls['channels']:
            identity = day.isoformat()+'|'+channel
            out.append(dict(id='CO-'+hashlib.sha256(identity.encode()).hexdigest()[:12],
                date=day.isoformat(), channel=channel, topic=product['name'],
                audience=controls['audience'] or product['audience'], objective=objective_for_email(controls['goal']) if channel=='Email' else controls['goal'],
                send_time=SEND_TIME,send_timezone=SEND_ZONE,
                product_ids=[product['product_id']], source_ids=[product['product_id']]+([evidence['url']] if evidence else [])+([heard['id']] if heard else []),
                rationale=f"{profile['name']}: {controls['goal']}. Product information: {product['description']}"+
                    (f" Supporting research note (entered by you, not independently verified): {evidence['summary']} — {evidence['url']}" if evidence else '')+
                    (f" Recent observation ({heard['observed_date']}, unverified): {heard['summary']} [{heard['id']}]" if heard else '')+
                    ' Scheduled on your selected publishing days; products rotate evenly.',
                brand_voice=controls['voice'], synthetic=False, stale=False))
    return out


@st.dialog('Campaign proposal',width='large')
def edit_company_proposal(selected):
    store=Store(workspace_path('company',ROOT))
    try:
        entries=store.entries()
        products=store.get('catalog',[])
        current=next(e for e in entries if e['id']==selected)
        current=normalize_saved_email(current,store)
        facts=[p for p in products if p['product_id'] in current['product_ids']]
        objective=objective_for_email(current['objective']) if current['channel']=='Email' else current['objective']
        channel_heading(current['channel'],current['topic'])
        details='; '.join(p['description'] for p in facts)
        inventory='; '.join(f"{p['name']}: {p['inventory_count']:g} available" for p in facts if p.get('inventory_count') is not None)
        proposal_summary(current,current['audience'],objective,region_name(current.get('market','US')),details+('. '+inventory if inventory else '')+'. Selected by product rotation on your chosen publishing days. Confirm product and audience fit.')
        campaign_assignment(store,current)
        if current.get('stale'):
            st.warning('Inputs changed. Review and save before approving.')
        with st.expander('Edit proposal', icon=':material/edit:'):
            with st.form('company_edit_'+selected):
                goal=st.segmented_control('Objective',EMAIL_OBJECTIVES if current['channel']=='Email' else ['Acquisition','Retention / targeted interest','Awareness'],default=objective)
                topic=st.text_input('Planned topic',current['topic'])
                audience=st.text_input('Audience segment',current['audience'])
                market=region_input(store,current)
                cols=st.columns(2)
                scheduled=cols[0].date_input('Send date',date.fromisoformat(current['date']))
                send_time=cols[1].time_input('Suggested send time',time.fromisoformat(current.get('send_time',SEND_TIME)))
                timezone=st.selectbox('Time zone',[SEND_ZONE,'America/Chicago','America/Denver','America/Los_Angeles','Europe/London','UTC'],index=[SEND_ZONE,'America/Chicago','America/Denver','America/Los_Angeles','Europe/London','UTC'].index(current.get('send_timezone',SEND_ZONE)))
                pids,products_checked=product_input(current,products)
                rationale=current['rationale']
                reviewed=st.checkbox('I have checked the product and audience fit against current data',key='company_reviewed_'+selected)
                if st.form_submit_button('Save reviewed entry'):
                    controls=store.get('controls',{})
                    if not topic.strip() or not audience.strip() or not rationale.strip() or not reviewed or not pids or not goal or not normalize_region(market):
                        st.error('Complete the fields, choose products and confirm your review.')
                    elif any(p.get('inventory_count')==0 for p in products if p['product_id'] in pids):
                        st.error('A selected product has no available inventory.')
                    elif not controls['start']<=scheduled.isoformat()<=controls['end'] or current['channel'] not in controls['channels']:
                        st.error('Use a current channel and date within your planning window.')
                    else:
                        candidate=dict(current,topic=topic.strip(),audience=audience.strip(),date=scheduled.isoformat(),rationale=rationale.strip(),objective=goal,product_ids=pids,source_ids=pids+[s['url'] for s in store.get('sources',[]) if s.get('product_id') in pids]+[o['id'] for o in store.get('observations',[]) if set(o.get('product_ids',[]))&set(pids) and o.get('status')!='Dismissed'][:3],send_time=send_time.strftime('%H:%M'),send_timezone=timezone,brand_voice=controls['voice'],market=normalize_region(market),stale=False)
                        issues=alignment_issues(candidate,store.get('campaign_briefs',[]))
                        if issues: st.error('\n\n'.join(issues))
                        else:
                            save_region(store,market)
                            store.save(candidate)
                            st.rerun()
        with st.expander('Supporting evidence', icon=':material/fact_check:'):
            render_alignment(store,current)
            st.dataframe(pd.DataFrame(facts),hide_index=True,width='stretch')
            for source in store.get('sources',[]):
                if source.get('product_id') in current['product_ids']:
                    st.write(source.get('summary',''))
                    st.link_button(source.get('name') or 'View research source',source['url'])
            st.caption('Research notes are entered by you and have not been independently verified.')
            st.caption('Send time is a planning default; email engagement data is not connected.')
        render_ai_panel(store,current,'company')
        render_proposal_design(store,current,products)
        reviewer=st.text_input('Reviewer name',key='company_reviewer')
        aligned_reviewed=not current.get('alignment_ids') or st.checkbox('I have checked the linked campaign messages and restrictions',key='company_brief_review_'+current['id']+'_'+str(current['version']))
        if st.button('Approve saved entry',disabled=current['stale'] or not reviewer.strip() or not aligned_reviewed or bool(alignment_issues(current,store.get('campaign_briefs',[]))) or (current['channel']=='Email' and current['objective'] not in EMAIL_OBJECTIVES)):
            store.save(current,approve_by=reviewer.strip());st.rerun()
        if current['status']=='Approved':
            st.success('Approved by '+current['approved_by']+' · '+current['approved_at'])
        if st.button('Reject proposal',icon=':material/close:',disabled=current['status']=='Rejected'):
            store.save(current,review_status='Rejected');st.rerun()
        with st.expander('Feedback'):
            feedback_form(store,current,'company')
        st.caption('Approval applies to the saved entry. Save any form changes first. Calendar approval is not approval to publish content.')
    finally:
        store.db.close()


def render():
    store = Store(workspace_path('company', ROOT))
    try:
        _render(store)
    finally:
        store.db.close()


def _render(store):
    def go(target):
        st.session_state['company_step'] = target
    if 'company_next' in st.session_state:
        st.session_state['company_step'] = st.session_state.pop('company_next')
    profile = store.get('profile', {})
    products = store.get('catalog', [])
    sources = store.get('sources', [])
    saved_where='Saved on this computer' if shared_storage() else 'Private to you · Cleared when you leave · Do not enter confidential information'
    st.caption(('Workspace: '+profile['name'] if profile else 'Your company workspace')+' · '+saved_where+' · Nothing is published or sent')
    step = workflow_panel(STEPS,'company_step')
    if step == STEPS[0]:
        step_guide(1,'Gather evidence','The plan is built from your facts: who you are, what you sell and what your market is talking about.',
                   ['Enter your company name and website, then click **Read website & draft profile**. Check the draft and save it.',
                    'Under **Business information**, download the template, add your products or services and upload it.',
                    'Optional: add sources, listening, competitors and campaigns below. Then click **Continue**.'],
                   tip='Just exploring? Switch to the demo at the top to see a finished example first.')
        with st.container(border=True):
            st.subheader('Scan your company website', anchor='company-website')
            from website_profile import TEST_PAGE_LIMIT
            st.caption(f'Test scan · Up to {TEST_PAGE_LIMIT} pages, including the homepage. Review the findings and source pages before saving your brand profile.')
            with st.form('company_profile'):
                name = st.text_input('Company name', profile.get('name',''))
                website=st.text_input('Company website',profile.get('website',''),placeholder='https://yourcompany.com')
                scan=st.form_submit_button('Read website & draft profile',type='primary')
                manual=st.form_submit_button('Save company details')
                if scan:
                    from website_profile import analyze, WebsiteAccessError
                    st.session_state.pop('site_draft',None)
                    st.session_state.pop('site_access_notice',None)
                    if not name.strip() or not website.strip():
                        st.error('Enter the company name and website first.')
                    else:
                        try:
                            with st.spinner('Reading public company pages…'):
                                draft=analyze(website,name)
                            st.session_state['site_draft']=dict(draft,name=name.strip())
                        except WebsiteAccessError as exc:
                            st.session_state['site_access_notice']=str(exc)
                        except ValueError as exc:
                            st.error(str(exc))
                if manual:
                    if not name.strip():
                        st.error('Enter a company name.')
                    else:
                        save_context(store,'profile',dict(profile,name=name.strip(),website=website.strip()))
                        st.session_state.pop('site_draft',None)
                        st.rerun()
            if st.session_state.get('site_access_notice'):
                st.info(st.session_state['site_access_notice'])
            with st.expander('Use text from a public page instead',expanded=bool(st.session_state.get('site_access_notice'))):
                st.caption('If the site requests a browser check, open its About page in your browser. Copy its descriptive paragraphs here and include the original page address.')
                if website.strip():
                    from website_profile import clean_url
                    try:
                        st.link_button('Open company website',clean_url(website.strip()))
                    except ValueError:
                        pass
                with st.form('manual_site_extract'):
                    source_name=st.text_input('Company name for this draft',value=name)
                    source_url=st.text_input('Original page address',value=website)
                    source_text=st.text_area('Page text',height=160,max_chars=60000)
                    if st.form_submit_button('Draft profile from page text'):
                        from website_profile import Page, clean_url
                        from editorial_profile import editorial_draft
                        try:
                            if not source_name.strip() or len(source_text.strip())<40:
                                raise ValueError('Enter the company name and at least one descriptive paragraph.')
                            page_url=clean_url(source_url.strip())
                            page=Page()
                            page.blocks=[('p',line.strip()) for line in source_text.splitlines() if line.strip()]
                            brief=editorial_draft(source_name.strip(),[(page_url,page)])
                            st.session_state['site_draft']=dict(brief,name=source_name.strip(),website=page_url,style='',markets='',products={},pages=[page_url],skipped=[],source_method='Manually supplied page text')
                            st.session_state.pop('site_access_notice',None)
                        except ValueError as exc:
                            st.error(str(exc))
            draft=st.session_state.get('site_draft')
            if draft:
                st.markdown('#### Draft company brief')
                st.caption(draft.get('source_method','Website scan'))
                st.caption('Review the introduction and suggested writing rules before saving them to your company profile.')
                if 'editorial_evidence' not in draft:
                    st.info('Run the website scan again to refresh this earlier draft with the new editorial rules.')
                with st.expander('Sources and supporting passages'):
                    for section,url,excerpt in draft.get('editorial_evidence',[]):
                        st.markdown('**'+section+'**')
                        st.text(excerpt)
                        st.caption(url)
                    st.caption('Pages read: '+', '.join(draft['pages']))
                    if draft['skipped']:
                        for missed in draft['skipped']:
                            st.caption(missed+' — '+draft.get('skip_reasons',{}).get(missed,'Reason unavailable for this earlier scan.'))
                with st.form('review_editorial_brief_'+draft['website']):
                    description=st.text_area('Company introduction',draft['description'],placeholder='Add a factual introduction. The pages reviewed did not establish one.')
                    voice=st.text_area('Suggested writing guidelines',draft['voice'],placeholder='Add approved writing guidance. The pages reviewed provided too little editorial evidence.')
                    style=st.text_area('Website design details',draft['style'],help='Observed page settings. Confirm the brand palette and typography with the design owner.')
                    markets=st.text_area('Confirmed operating countries',draft['markets'],help='Check each country. Offices, destinations and delivery areas can mean different things.')
                    picks=st.multiselect('Products or services to shortlist',list(draft['products']),default=list(draft['products'])[:10])
                    st.caption('The shortlist is for catalog review. Add verified product details and inventory under Business information.')
                    if st.form_submit_button('Save reviewed brand profile',type='primary'):
                        updated=dict(profile,name=draft['name'],website=draft['website'],description=description,brand_voice=voice,visual_style=style,operating_countries=markets,product_shortlist={k:draft['products'][k] for k in picks},source_pages=draft['pages'],source_method=draft.get('source_method','Website scan'),editorial_evidence=draft.get('editorial_evidence',[]))
                        save_context(store,'profile',updated)
                        st.session_state.pop('site_draft',None)
                        st.rerun()
            if profile.get('source_pages'):
                st.markdown('#### Saved brand profile')
                for label,field in [('Company description','description'),('Brand voice','brand_voice'),('Visual style','visual_style'),('Operating countries','operating_countries')]:
                    st.write('**'+label+'**')
                    st.text(profile.get(field) or 'Awaiting confirmation')
                if profile.get('product_shortlist'):
                    st.write('**Product shortlist**')
                    for product,source in profile['product_shortlist'].items():
                        st.text(product+' · '+source)
        left, right = st.columns(2)
        with left, st.container(border=True):
            st.subheader('Business information')
            st.write('Products, services and the audiences they serve.')
            st.caption(f'{len(products)} products or services saved · Excel, CSV and JSON imports available')
            buffer=BytesIO()
            pd.DataFrame([dict(product_id='P01',name='Example service',audience='Small business owners',description='Replace this with verified product facts',inventory_count=None)]).to_excel(buffer,index=False,sheet_name='Products')
            st.download_button('Download Excel template',buffer.getvalue(),'company-products-template.xlsx','application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
            st.caption('Optional inventory_count: zero stock is excluded from new suggestions; blank means unknown or not applicable.')
            upload = st.file_uploader('Upload products or services', type=['csv','xlsx','json'], key='company_catalog')
            if st.button('Import product data', disabled=upload is None):
                try:
                    rows = read_catalog(upload)
                    save_context(store, 'catalog', rows)
                    st.rerun()
                except (ValueError, UnicodeError, OSError, pd.errors.ParserError) as exc:
                    st.error('Import rejected. Your saved data is retained. '+str(exc))
        with right, st.container(border=True):
            st.subheader('External sources')
            st.write('Build a source list relevant to your business. Travel blogs for a travel company; trade publications for a retailer.')
            st.caption(f'{len(sources)} sources saved · News, blogs, reports, data and more')
            st.caption('Start with a URL. Use Listening below to read feeds and pages into dated observations.')
        with st.expander('Listening · read sources into observations',icon=':material/hearing:'):
            render_listening(store,products,'company')
        with st.expander('Competitor activity report'):
            render_competitors(store,products)
        with st.expander('Company social and advertising accounts'):
            render_company_channels(store)
        with st.expander('Wider marketing campaigns'):
            render_briefs(store,products)
        with st.expander('Add an external source'):
            with st.form('company_source'):
                url = st.text_input('Source URL', placeholder='https://…')
                title = st.text_input('Display name (optional)', placeholder='Defaults to the website domain')
                kind = 'Unclassified'
                pid = st.selectbox('Related product or service (optional)', ['']+[p['product_id'] for p in products],format_func=lambda x:next((p['name'] for p in products if p['product_id']==x),'General source — decide relevance later'))
                summary = st.text_area('Context or insight (optional)', placeholder='Add context if useful. A note linked to a product can support its proposals; general sources are saved for later review.')
                if st.form_submit_button('Save source reference'):
                    try:
                        parsed = urlsplit(url.strip())
                        valid_url = parsed.scheme in ('http','https') and bool(parsed.hostname) and not parsed.username and not parsed.password
                    except ValueError:
                        valid_url = False
                    if not valid_url:
                        st.error('Enter a valid http or https URL without embedded credentials.')
                    else:
                        source=dict(title=title.strip() or parsed.hostname,url=url.strip(),kind=kind,product_id=pid,summary=summary.strip())
                        updated=[s for s in sources if (s['url'],s['product_id'])!=(source['url'],pid)]+[source]
                        save_context(store,'sources',updated)
                        st.rerun()
        with st.expander('Add or update a product manually'):
            with st.form('manual_product'):
                product_id=st.text_input('Product or service ID',help='Use an existing ID to update that product.')
                product_name=st.text_input('Product or service name')
                product_audience=st.text_input('Product audience')
                description=st.text_area('Verified description')
                inventory=st.text_input('Available inventory (optional)',help='Whole number. Leave blank for services or unknown stock.')
                if st.form_submit_button('Save product'):
                    try:
                        item=validate_catalog(pd.DataFrame([dict(product_id=product_id,name=product_name,audience=product_audience,description=description,inventory_count=inventory)]))[0]
                        save_context(store,'catalog',[p for p in products if p['product_id']!=item['product_id']]+[item])
                        st.rerun()
                    except ValueError as exc:
                        st.error(str(exc))
        if products:
            with st.expander('Review saved products and services'):
                st.dataframe(pd.DataFrame(products),hide_index=True,width='stretch')
        if sources:
            with st.expander('Review saved external sources'):
                st.dataframe(pd.DataFrame(sources),hide_index=True,width='stretch')
        with st.expander('More data connections'):
            st.write('**Available now:** Excel/CSV upload, exported JSON product feeds, and manual product or inventory updates.')
            st.write('**Also available:** RSS/news and page reading (Listening), observation import from n8n or files, and campaign results import (Learn).')
            st.write('**Future connections:** inventory and booking systems, ecommerce product feeds and CRM. Direct sync needs a connector for your provider.')
        st.button('Continue to strategy & controls',type='primary',on_click=go,args=(STEPS[1],),disabled=not profile or not products)
        if not profile or not products:
            st.caption('Save your company and import at least one product or service to continue. Or select Try a demo workspace above.')
    elif step == STEPS[1]:
        step_guide(2,'Set direction','Choose who to reach, what to achieve and when to show up.',
                   ['Pick an objective and audience, and paste your brand voice if you have one.',
                    'Choose channels, plan dates and publishing days.',
                    'Click **Save settings & build calendar**.'])
        if not profile or not products:
            st.info('Start by saving your company and importing products or services.')
            st.button('Connect data sources',on_click=go,args=(STEPS[0],))
            return
        old=store.get('controls',{})
        with st.form('company_controls'):
            goal=st.selectbox('Primary objective',['Awareness','Acquisition','Retention / targeted interest'],index=['Awareness','Acquisition','Retention / targeted interest'].index(old.get('goal','Awareness')))
            audience=st.text_input('Target audience',old.get('audience',''),help='Leave blank to use each product’s audience.')
            voice=st.text_area('Brand voice and writing guidance',old.get('voice',profile.get('brand_voice','')),help='Guides AI drafts when AI is turned on, and is saved with each recommendation for review.')
            channels=st.multiselect('Output channels',CHANNELS,default=old.get('channels',['Email']))
            cols=st.columns(2)
            start=cols[0].date_input('Plan starts',date.fromisoformat(old.get('start',month_start().isoformat())))
            end=cols[1].date_input('Plan ends',date.fromisoformat(old.get('end',month_end(month_start()).isoformat())))
            weekdays=st.multiselect('Publishing days',['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday'],default=[['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday'][i] for i in old.get('weekdays',[1])])
            st.caption('One suggestion per selected channel on each selected day. Products rotate evenly. Research notes support related products; links are not fetched. Existing entries are retained when you rebuild.')
            if st.form_submit_button('Save settings & build calendar',type='primary'):
                if end<start or (end-start).days>365 or not channels or not weekdays:
                    st.error('Choose an end date within 365 days of the start, at least one channel, and at least one publishing day.')
                else:
                    controls=dict(goal=goal,audience=audience.strip(),voice=voice.strip(),channels=channels,start=start.isoformat(),end=end.isoformat(),weekdays=[['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday'].index(d) for d in weekdays])
                    save_context(store,'controls',controls)
                    existing={e['id'] for e in store.entries()}
                    added=0
                    for e in propose(profile,products,controls,sources,store.get('observations',[])):
                        e=align(e,store.get('campaign_briefs',[]),store.get('planning_market','US'))
                        if e['id'] not in existing:
                            store.save(e);added+=1
                    st.session_state['company_notice']=f'Added {added} suggestions. Existing entries were kept. Changes to inputs or settings mark previous entries for review.'
                    st.session_state['company_next']=STEPS[2]
                    st.rerun()
        st.button('Back to data sources',on_click=go,args=(STEPS[0],))
    elif step == STEPS[2]:
        step_guide(3,'Review plan','Each card is a proposal with the reasons behind it. You decide what goes ahead.',
                   ['Click **View proposal** on a card to see its evidence and edit it.',
                    'Try **Draft with AI** if it is turned on. Unsupported claims are flagged.',
                    'Approve the proposals you want, then continue to step 4.'])
        if 'company_notice' in st.session_state:
            st.success(st.session_state.pop('company_notice'))
        entries=store.entries()
        if not entries:
            st.info('Your calendar will appear here after you add company data and build a plan.')
            st.button('Set strategy & controls',on_click=go,args=(STEPS[1],))
            return
        st.caption('Planning suggestions based on your product data and schedule. Review the evidence and suitability before approving.')
        cols=st.columns(3)
        cols[0].metric('Calendar entries',len(entries))
        cols[1].metric('Approved',sum(e['status']=='Approved' and not e['stale'] for e in entries))
        cols[2].metric('Need review',sum(e['stale'] for e in entries))
        reviewer=''
        render_bulk_ai(store,entries,'company')
        overlays=overlay_controls(store)
        if entries:
            campaign_bars(overlays,date.fromisoformat(entries[0]['date']),date.fromisoformat(entries[-1]['date']),'company')
        issues=campaign_audit(store)
        if issues:
            with st.expander('Campaign alignment review'):
                for issue in issues: st.warning(issue)
        page=st.selectbox('Proposals',range((len(entries)+3)//4),format_func=lambda i:f'{i*4+1}–{min((i+1)*4,len(entries))} of {len(entries)}')
        for offset in range(page*4,min(page*4+4,len(entries)),2):
            columns=st.columns(2)
            for col,entry in zip(columns,entries[offset:min(offset+2,page*4+4)]):
                with col:
                    proposal_card(entry,products,store,workspace_path('company',ROOT),edit_company_proposal,reviewer,prefix='company')
        st.download_button('Download calendar for review',pd.DataFrame(entries).to_csv(index=False),'company-calendar-review.csv','text/csv')
        st.button('Adjust strategy & controls',on_click=go,args=(STEPS[1],))
        st.button('Continue to Create content',on_click=go,args=(STEPS[3],))
    elif step==STEPS[3]:
        step_guide(4,'Create content','Approved proposals become email and social creative, with a separate content approval.',
                   ['Choose an approved proposal from the list.','Edit, preview, approve and export. Nothing is sent from here.'])
        render_assets(store,products)
        st.button('Continue to Learn',icon=':material/insights:',on_click=go,args=(STEPS[4],))
    elif step==STEPS[4]:
        step_guide(5,'Learn','Bring results back, compare them with a baseline and your prediction, and choose what to look for next.',
                   ['Download the results template, fill it in from your email or social platform and upload it.','Read the learnings and add the next questions to Listening.'])
        render_learn(store,'company')
