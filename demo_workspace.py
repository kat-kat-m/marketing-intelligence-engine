"""Local marketing calendar prototype."""
from datetime import date, time
import json
import uuid
import pandas as pd
import streamlit as st
from planner import ROOT, Store, validate, constraints, generate, opportunities
from review_ui import proposal_summary, CHANNELS, AD_CHANNELS, proposal_card, feedback_form
from workflow_ui import workflow_panel, step_guide
from plan_window import data_window, window_label, month_start, shift_demo_data, workspace_path, reset_workspace, shared_storage
from proposal_context import EMAIL_OBJECTIVES, OTHER_OBJECTIVES, SEND_TIME, SEND_ZONE, demo_context, normalize_saved_email
from competitor_report import render_competitors
from channel_icons import channel_heading
from campaign_layer import render_briefs, render_events, overlay_controls, campaign_audit, align, alignment_issues, render_alignment
from month_calendar import render_month, show_calendar_context
from priority_editor import render_priorities, LABELS
from company_channels import render_company_channels
from campaign_assets import render_assets
from proposal_controls import product_input, region_input, region_name, normalize_region, save_region, campaign_assignment
from asset_previews import render_proposal_design
from ai_ui import render_ai_panel, render_bulk_ai
from listening_ui import render_listening
from learn_ui import render_learn

@st.dialog('Campaign proposal',width='large')
def edit_proposal(selected):
    store=Store(DB)
    data=store.get('inputs')
    window_start,window_end=data_window(data)
    try:
        current=next((e for e in store.entries() if e['id']==selected),None)
        current=normalize_saved_email(current,store,data)
        base=current or dict(id='MAN-'+uuid.uuid4().hex[:12],date=window_start.isoformat(),channel='Email',audience='Culture seekers',objective='Branding',topic='',product_ids=[],campaign_id='',source_ids=[],rationale='',terms='',offer='',synthetic=True,stale=False)
        if current is None:
            base['channel']=st.selectbox('Choose channel for new proposal',CHANNELS,index=0)
            base['objective']='Branding' if base['channel']=='Email' else 'Awareness'
        context=demo_context(base,data)
        objective=base['objective']
        if base['channel']=='Email' and objective not in EMAIL_OBJECTIVES:
            objective=context['objective']
        channel_heading(base['channel'],context['topic'] or 'New proposal')
        proposal_summary(base,context['audience'],objective,region_name(base.get('market','US')),context['why'])
        campaign_assignment(store,base,data)
        if base.get('stale'): st.warning('Inputs changed. Review and save against current facts before approval.')
        with st.expander('Edit proposal',expanded=current is None,icon=':material/edit:'):
            channel=base['channel']
            with st.form('entry_'+selected):
                objectives=EMAIL_OBJECTIVES if channel=='Email' else OTHER_OBJECTIVES
                chosen=objective if objective in objectives else objectives[0]
                goal=st.segmented_control('Objective',objectives,default=chosen)
                topic=st.text_input('Planned topic',context['topic'])
                audience=st.text_input('Audience segment',context['audience'])
                market=region_input(store,base)
                cols=st.columns(3)
                scheduled=cols[0].date_input('Send date',date.fromisoformat(base['date']),min_value=window_start,max_value=window_end)
                send_time=cols[1].time_input('Suggested send time',time.fromisoformat(base.get('send_time',SEND_TIME)))
                zones=[SEND_ZONE,'America/Chicago','America/Denver','America/Los_Angeles','Europe/London','UTC']
                zone=base.get('send_timezone',SEND_ZONE)
                if zone not in zones: zones.append(zone)
                timezone=cols[2].selectbox('Time zone',zones,index=zones.index(zone))
                pids,products_checked=product_input(base,data['Products'])
                if st.form_submit_button('Save changes',type='primary'):
                    candidate=dict(base,date=scheduled.isoformat(),channel=channel,topic=topic,audience=audience,objective=goal,product_ids=pids,send_time=send_time.strftime('%H:%M'),send_timezone=timezone,market=normalize_region(market),stale=False)
                    updated=demo_context(candidate,data)
                    candidate.update(rationale=updated['why'],source_ids=updated['source_ids'])
                    problems=constraints(candidate,data)+alignment_issues(candidate,store.get('campaign_briefs',[]))
                    if set(pids)!=set(base['product_ids']) and not products_checked:problems.append('Confirm that the topic and audience match the changed products.')
                    if not candidate['market']:problems.append('Choose an audience region.')
                    if problems: st.error('\n\n'.join(problems))
                    else:save_region(store,market);store.save(candidate);st.rerun()
        with st.expander('Supporting evidence',icon=':material/fact_check:'):
            render_alignment(store,base)
            st.dataframe(pd.DataFrame(context['evidence']),hide_index=True,width='stretch')
            st.caption('Inventory is for the listed departure only. Sales are booked travellers before cancellations, not revenue. No live trend feed is connected.')
            st.caption('All demo facts are fictional. Send time is a planning default, not optimized from engagement history. The proposed audience requires matching consent and interest tags in your database.')
        render_ai_panel(store,current,'demo')
        render_proposal_design(store,base,data['Products'])
        if current:
            problems=constraints(current,data)+alignment_issues(current,store.get('campaign_briefs',[]))
            for problem in problems: st.warning(problem)
            reviewer=st.text_input('Reviewer name',key='demo_dialog_reviewer')
            aligned_reviewed=not current.get('alignment_ids') or st.checkbox('I have checked the linked campaign messages and restrictions',key='brief_review_'+current['id']+'_'+str(current['version']))
            with st.container(horizontal=True):
                if st.button('Approve proposal',disabled=bool(problems) or current.get('stale',False) or not reviewer.strip() or not aligned_reviewed):
                    store.save(current,approve_by=reviewer.strip()); st.rerun()
                if st.button('Reject proposal',disabled=current['status']=='Rejected'):
                    store.save(current,review_status='Rejected'); st.rerun()
            if current['status']=='Approved': st.success('Approved by '+current['approved_by']+' at '+current['approved_at'])
            with st.expander('Feedback'):
                feedback_form(store,current,'demo')
            with st.expander('Version history',icon=':material/history:'):
                st.caption('Previous saved versions and approval decisions for this proposal.')
                st.json([json.loads(r[0]) for r in store.db.execute('SELECT value FROM versions WHERE id=? ORDER BY version DESC',(selected,))])
            with st.expander('Remove from calendar',icon=':material/delete:'):
                st.caption('Removes this proposal from the current calendar. Saved history is retained.')
                confirm=st.checkbox('Remove this proposal from the calendar',key='delete_'+selected)
                if st.button('Delete entry',disabled=not confirm): store.delete(selected); st.rerun()
    finally:
        store.db.close()

DB = workspace_path('demo', ROOT)


def seed_demo(store):
    store.import_data(shift_demo_data(validate(pd.read_excel(ROOT / 'synthetic-travel-inputs.xlsx', sheet_name=None))))
    store.put('demo_seed_month', month_start().isoformat())
    store.put('custom_workbook', False)


store = Store(DB)
seeded = store.get('demo_seed_month')
if store.get('inputs') is not None and seeded != month_start().isoformat() and not store.get('custom_workbook', False):
    # The sample month has rolled over: start the fictional demo again for the new month.
    store.db.close()
    reset_workspace('demo', ROOT)
    store = Store(DB)
if store.get('inputs') is None:
    seed_demo(store)
data = store.get('inputs')
plan_first, plan_last = data_window(data)
plan_label = window_label(plan_first)
sale = next((c for c in data['Campaigns'] if int(c['priority']) == 1), None)
launch = next((c for c in data['Campaigns'] if int(c['priority']) == 2), None)


def quick_build():
    store = Store(DB)
    try:
        _quick_build(store)
    finally:
        store.db.close()


def _quick_build(store):
    settings = store.get('frequency', {'social': 3, 'email': 1, 'sale_email': 2})
    store.put('frequency', settings)
    existing = {e['id'] for e in store.entries()}
    added = 0
    from priority_editor import DEFAULT_ORDER
    for e in generate(data, **settings, priority_order=store.get('priority_order', DEFAULT_ORDER)):
        e = align(e, store.get('campaign_briefs', []), store.get('planning_market', 'US'))
        if e['id'] not in existing and not constraints(e, data):
            store.save(e)
            added += 1
    st.session_state['build_notice'] = f'Built a plan with {added} new proposals. Click any entry in the calendar to see why it was suggested.'
    st.session_state['next_step'] = steps[2]


def restart_demo():
    store.db.close()
    reset_workspace('demo', ROOT)
    for key in ['workflow_step', 'next_step', 'build_notice']:
        st.session_state.pop(key, None)

steps=['1 · Data inputs','2 · Planning controls','3 · Calendar output','4 · Campaign assets','5 · Learn']
if 'next_step' in st.session_state:
    st.session_state['workflow_step']=st.session_state.pop('next_step')
step=workflow_panel(steps,'workflow_step')
def navigate(target):
    st.session_state['workflow_step']=target

with st.sidebar:
    st.markdown('**Demo: Field & Compass Travel**')
    st.caption(f'Planning {plan_label}. ' + ('Your changes are private to you and clear when you leave.' if not shared_storage() else 'Changes are saved on this computer.'))
    st.button('Restart the demo', icon=':material/restart_alt:', on_click=restart_demo, help='Clear your changes and start again with fresh sample data.')

if step==steps[0]:
    if not store.entries():
        with st.container(border=True):
            st.markdown('#### :material/bolt: In a hurry? See the finished plan first')
            st.write(f'Build a {plan_label} calendar with the recommended settings, then explore it. You can come back and change anything.')
            st.button('Build the demo plan now', type='primary', icon=':material/auto_awesome:', on_click=quick_build)
    step_guide(1, 'Gather evidence',
               f'Field & Compass Travel (fictional) wants to plan its marketing for {plan_label}. The engine starts from the business facts, not a blank page.',
               ['Look at the four numbers below: this is everything the plan will be based on.',
                'Skim the key facts. They are why some trips get promoted and others do not.',
                'Click **Continue** when you are ready. The other evidence sources are optional.'],
               tip='Nothing here is real. Everything is sample data for a made-up company.')
    counts=st.columns(4)
    for col,name,label in zip(counts,['Products','Sales','Campaigns','Signals'],['Products','Sales records','Campaigns','Market signals']):
        col.metric(label,len(data[name]))
    products_by_id={p['product_id']:p for p in data['Products']}
    low=[p for p in data['Products'] if int(p['available_seats'])<=3]
    ranked=opportunities(data)
    top=next((r for r in ranked if r[1] is not None and r[1]>0),None)
    facts=[]
    if sale: facts.append(f":material/sell: **{sale['name']}** runs {sale['start_date']} to {sale['end_date']}: {sale['offer']} on {', '.join(products_by_id[p]['trip_name'] for p in sale['product_ids'].split(';'))}.")
    if launch: facts.append(f":material/rocket_launch: **{launch['name']}** opens bookings on {launch['start_date']}.")
    if top: facts.append(f":material/trending_up: **{top[0]['trip_name']}** has the fastest-growing bookings ({top[1]:+.0f}%).")
    for p in low: facts.append(f":material/inventory_2: **{p['trip_name']}** has only {int(p['available_seats'])} seats left, so it gets targeted messages, not broad promotion.")
    if data['Signals']: facts.append(f":material/hearing: {len(data['Signals'])} market signals, such as *{data['Signals'][0]['theme'].lower()}*, can inspire extra stories.")
    with st.container(border=True):
        st.markdown('**Key facts the plan will use**')
        for fact in facts: st.markdown(fact)
    st.space('small')
    st.markdown('**Explore the evidence (optional)**')
    source_mode=st.segmented_control('Evidence source',['Use saved data','Upload a workbook','Listening','Company channels','Competitor activity','Campaign briefs','Business events'],default='Use saved data',
                                     format_func=lambda x:{'Use saved data':'Sample data'}.get(x,x),label_visibility='collapsed')
    if source_mode=='Listening':
        render_listening(store,data['Products'],'demo',allow_add=True)
    if source_mode=='Company channels':
        render_company_channels(store)
    if source_mode=='Competitor activity':
        render_competitors(store,data['Products'],demo=True)
    if source_mode=='Campaign briefs':
        render_briefs(store,data['Products'])
    if source_mode=='Business events':
        render_events(store,data['Products'])
    if source_mode not in ['Listening','Company channels','Competitor activity','Campaign briefs','Business events']:
        st.caption('The bundled sample is loaded on first use. Successful imports replace the saved inputs.')
        upload = st.file_uploader('Workbook with Settings, Products, Sales, Campaigns and Signals sheets', type=['xlsx']) if source_mode=='Upload a workbook' else None
        if source_mode=='Upload a workbook' and st.button('Validate and save workbook', disabled=upload is None):
            try:
                imported = validate(pd.read_excel(upload, sheet_name=None))
                store.import_data(imported)
                store.put('custom_workbook', True)
                st.success('Workbook saved. Calendar entries affected by a changed workbook require review.')
                st.rerun()
            except Exception as exc:
                st.error('Import rejected; prior valid inputs retained.\n\n' + str(exc))
        st.markdown('**Sample data**')
        sheet=st.segmented_control('Dataset',list(data),default='Products')
        if sheet:
            st.dataframe(pd.DataFrame(data[sheet]),hide_index=True,width='stretch')
        st.markdown('**Which trips are growing or slowing**')
        st.caption('Same definition for every product: booked travellers before cancellations, summed across channels; first versus last supplied month. Gross booking value is not net revenue. Inventory applies only to the listed departure and is never reduced by historical sales.')
        st.dataframe(pd.DataFrame([{'Product': p['trip_name'], 'Change %': change, 'Evidence': reason} for p,change,reason,_ in opportunities(data)]), hide_index=True)
    st.button('Continue to step 2: Set direction',type='primary',icon=':material/arrow_forward:',on_click=navigate,args=(steps[1],))

elif step==steps[1]:
    settings=store.get('frequency', {'social':3,'email':1,'sale_email':2})
    step_guide(2, 'Set direction',
               'Tell the engine what matters most this month and how often to show up. Sale dates, launch dates and stock limits are always respected.',
               ['Drag the four priorities into the order you want. The default order works well.',
                'Check the channels and how many posts and emails per week.',
                'Click **Save controls & build calendar** at the bottom.'],
               tip='Use "Preview suggestions" to see how a different ranking changes the plan before saving anything.')
    window,priorities=st.columns([1,2],gap='large')
    with window,st.container(border=True,height='stretch'):
        st.markdown(f'### :material/calendar_month: {plan_label}')
        st.caption(f'{plan_first.day}–{plan_last.day} {plan_first:%B} · Demo planning month')
        st.markdown('**Always protected**')
        st.write(':material/check: Launch dates and offer eligibility')
        st.write(':material/check: Available product inventory')
        st.write(':material/check: Reserved sale and launch slots')
        st.caption('Priorities guide the remaining flexible slots. Your existing edits and approvals are kept.')
    with priorities:
        st.markdown('### Your planning priorities')
        st.caption('Drag to rank, or use the arrows. Changes save automatically and apply to new suggestions.')
        priority_order=render_priorities(store)
    if st.button('Preview suggestions with this ranking',icon=':material/preview:'):
        preview=generate(data,**settings,priority_order=priority_order)
        st.caption('Preview only · Saved calendar entries are unchanged. Reserved campaign slots stay protected.')
        st.dataframe(pd.DataFrame([{'Date':e['date'],'Channel':e['channel'],'Topic':e['topic'],'Reason':LABELS[e['selection_category']],'Reserved slot':e['reserved_campaign_slot']} for e in preview]),hide_index=True,width='stretch')
    channels=st.multiselect('Output channels',CHANNELS,default=settings.get('channels',['Instagram','Facebook','Email']))
    st.caption('Start with email and social. Add paid channels when you need advertising; this plans assets without activating campaigns or spend.')
    with st.form('frequency'):
        st.markdown('**How often would you like to show up?**')
        social=st.number_input('Social concepts per week',0,7,int(settings['social'])) if any(c not in ['Email','SMS']+AD_CHANNELS for c in channels) else 0
        if 'Email' in channels:
            cols=st.columns(2)
            email=cols[0].number_input('Emails per week',0,7,int(settings['email']))
            sale_email=cols[1].number_input('Emails in sale week (minimum)',0,7,int(settings['sale_email']))
        else:email=sale_email=0
        sms=st.number_input('SMS messages per week',0,7,int(settings.get('sms',1))) if 'SMS' in channels else 0
        ads=st.number_input('Advertising concepts per week',0,7,int(settings.get('ads',1))) if any(c in AD_CHANNELS for c in channels) else 0
        st.caption('Each social concept creates entries for your selected social channels. Existing entries, edits and approvals are kept; building adds missing suggestions only. Lowering frequency does not remove existing entries.')
        build=st.form_submit_button('Save controls & build calendar',type='primary',icon=':material/arrow_forward:')
        if build:
            settings=dict(social=social,email=email,sale_email=sale_email,channels=channels,sms=sms,ads=ads)
            store.put('frequency',settings)
            existing={e['id'] for e in store.entries()}
            added=0
            for e in generate(data, **settings,priority_order=priority_order):
                e=align(e,store.get('campaign_briefs',[]),store.get('planning_market','US'))
                if e['id'] not in existing and not constraints(e,data):
                    store.save(e)
                    added+=1
            st.session_state['build_notice']=f'Added {added} calendar entries. Existing work and approvals were preserved.'
            st.session_state['next_step']=steps[2]
            st.rerun()
    with st.container(horizontal=True):
        st.button('Back to data inputs',on_click=navigate,args=(steps[0],))
        st.button('View saved calendar',on_click=navigate,args=(steps[2],))

elif step==steps[2]:
    st.title(plan_label)
    if 'build_notice' in st.session_state:
        st.success(st.session_state.pop('build_notice'))
    if store.entries():
        step_guide(3, 'Review plan',
                   'Each entry is a proposal: a channel, a date, a topic and the evidence behind it. You decide what goes ahead.',
                   ['**Click any entry in the calendar** to open it.',
                    'Open **Supporting evidence** to see the facts behind it.',
                    'Try **Draft with AI** if it is turned on. The AI may only cite those facts, and anything unsupported is flagged.',
                    'Type your name and click **Approve proposal**, then continue to step 4.'],
                   tip='The Portugal Coastal Walks email is a good one to start with.')
    st.sidebar.button('Adjust planning controls',icon=':material/tune:',on_click=navigate,args=(steps[1],))
    entries=store.entries()
    approved=sum(e['status']=='Approved' and not e.get('stale') for e in entries)
    st.sidebar.caption(f"{len(entries)} entries · {approved} approved · {sum(bool(e.get('stale')) for e in entries)} need review")
    view=st.sidebar.segmented_control('Calendar view',['Month','Cards','List'],default='Month',key='demo_calendar_view')
    channel_filter=st.sidebar.pills('Channels',CHANNELS,default=CHANNELS,selection_mode='multi')
    overlays=overlay_controls(store,data)
    issues=campaign_audit(store)
    if issues:
        with st.expander(f'Campaign alignment · {len(issues)} items to review'):
            for issue in issues: st.warning(issue)
    if store.get('campaign_briefs',[]):
        with st.expander('Link existing entries to matching campaigns'):
            st.caption('Matches dates, market, channel and product eligibility. Saving links marks entries for review and clears their approvals. Confirm audience and messaging in each proposal.')
            if st.button('Link matching entries and mark for review'):
                for existing in entries:
                    updated=align(existing,store.get('campaign_briefs',[]),existing.get('market','US'))
                    if updated.get('alignment_ids')!=existing.get('alignment_ids',[]):
                        store.save(dict(updated,stale=True))
                st.rerun()
    reviewer=''
    render_bulk_ai(store,entries,'demo')
    visible=[e for e in entries if e['channel'] in channel_filter]
    if not entries:
        with st.container(border=True):
            st.subheader('Your month is a blank canvas')
            st.write('Build your first plan from launches, sales opportunities and the sale, or create your own entry below.')
            st.button('Build the demo plan now', type='primary', icon=':material/auto_awesome:', on_click=quick_build, key='empty_quick_build')
    elif not visible:
        st.info('No entries match these channels. Select a channel to see your plan.')
    if view=='Cards':
        ordered=sorted(visible,key=lambda e:(e['date'],e['channel']))
        if len(ordered)>6:
            pages=(len(ordered)+5)//6
            page=st.selectbox('Browse your stories',range(pages),format_func=lambda i,total=len(ordered):f'Stories {i*6+1} to {min((i+1)*6,total)} of {total}')
            ordered=ordered[page*6:(page+1)*6]
        for start in range(0,len(ordered),2):
            columns=st.columns(2)
            for col,e in zip(columns,ordered[start:start+2]):
                with col:
                    proposal_card(e,data['Products'],store,DB,edit_proposal,reviewer,constraints(e,data),prefix='demo')
    elif view=='List':
        st.dataframe(pd.DataFrame([{'ID':e['id'],'Date':e['date'],'Channel':e['channel'],'Topic':e['topic'],'Campaign':e['campaign_id'],'Products':';'.join(e['product_ids']),'Status':'Stale' if e.get('stale') else e['status'],'Version':e['version']} for e in visible]),hide_index=True,width="stretch")
        if visible:
            choice=st.selectbox('Choose a proposal to review',[e['id'] for e in visible],format_func=lambda x:next(e['date']+' · '+e['topic'] for e in visible if e['id']==x))
            if st.button('Open selected proposal'): edit_proposal(choice)
    elif view=='Month':
        selection=render_month(visible,overlays,plan_first.year,plan_first.month)
        if selection.entry and selection.entry in {e['id'] for e in visible}:
            edit_proposal(selection.entry)
        elif selection.campaign:
            brief=next((b for b in overlays if b['id']==selection.campaign),None)
            if brief:show_calendar_context(brief)
    if st.button('Create a proposal',icon=':material/add:'):
        edit_proposal('New entry')
    if entries:
        st.download_button('Download calendar for review (CSV)',pd.DataFrame(entries).to_csv(index=False),f'{plan_first:%Y-%m}-calendar-review.csv','text/csv',help='Planning export may include drafts. This does not export publishable content.')
    st.button('Continue to step 4: Create content',type='primary',icon=':material/arrow_forward:',on_click=navigate,args=(steps[3],))
elif step==steps[3]:
    step_guide(4, 'Create content',
               'Approved proposals become real email and social creative. Content gets its own approval, separate from the plan.',
               ['Choose an approved proposal from the list.',
                'Edit the copy, images and button links, then preview the result.',
                'Approve the content and export it. Nothing is ever sent or published from here.'],
               tip='Nothing to design yet? Go back to step 3 and approve a proposal first.')
    render_assets(store,data['Products'])
    st.button('Continue to step 5: Learn',type='primary',icon=':material/arrow_forward:',on_click=navigate,args=(steps[4],))
elif step==steps[4]:
    step_guide(5, 'Learn',
               'After campaigns run, results come back here. Each result is compared with a baseline and with the prediction made when the proposal was planned.',
               ['Click **Load fictional sample results** to see how this works.',
                'Read the learnings: what beat the baseline and what did not.',
                'Add the suggested next questions to Listening, so the next plan looks for them.'],
               tip='Results show what happened. They do not prove the content caused it.')
    render_learn(store,'demo',demo=True)
with st.expander('Details: planning rules and approvals'):

    st.markdown('''### Planning and approvals
1. Set frequency and generate suggestions. Weeks run Monday–Sunday, with partial weeks at month boundaries. Social frequency counts concepts, each adapted to Instagram and Facebook; a partial week is capped by its number of days.
2. Select an entry to edit its date, topic, audience, products or campaign. Saving an edit removes approval. Delete removes the entry from the current calendar; its history remains.
3. Review source references, product facts and campaign terms. Enter your name and approve the current entry.
4. Changed inputs flag entries stale. Review and save against current inputs before approving again.

Regeneration adds missing suggestions only. Existing edits and approvals remain intact. A deleted suggested slot may be proposed again. To replace an existing suggestion, edit it explicitly. Frequency changes apply to the next generation and do not remove existing work.

Approvals record a reviewer name and time locally; this prototype has no sign-in. Content creation and its separate approval are a later milestone. Calendar edits already invalidate the content approval marker.

The local SQLite database stores imports, settings, entries, versions, approval records and deletion history. Keep this app running to use the preview. AI drafting is optional: when an API key is configured, only the evidence records for the selected proposal are sent to the AI provider, and each draft is saved as a new version that needs review.''')
    st.markdown((ROOT / 'docs' / 'BRAND-AND-PRODUCT-UPDATES.md').read_text(encoding='utf-8'))

store.db.close()
