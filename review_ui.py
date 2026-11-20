"""Shared proposal details and explicit review actions."""
from datetime import datetime
from zoneinfo import ZoneInfo
import streamlit as st
from planner import Store
from channel_icons import channel_mark, channel_svg
from proposal_context import demo_context, SEND_TIME, SEND_ZONE

AD_CHANNELS=['Paid social','Paid search','Display advertising']
CHANNELS = ['Email','Instagram','Facebook','TikTok','X (Twitter)','LinkedIn','SMS']+AD_CHANNELS


def proposal_summary(entry, audience, objective, market, reason):
    """Compact brief, with decision evidence separate from customer copy."""
    left,right=st.columns(2)
    left.markdown(':material/group: **Audience**')
    left.write(audience)
    right.markdown(':material/flag: **Objective**')
    right.write(objective+' · '+entry['channel'])
    left.markdown(':material/public: **Market**')
    left.write(market)
    right.markdown(':material/calendar_month: **Scheduled**')
    right.write(entry['date']+' · '+entry.get('send_time',SEND_TIME))
    right.caption(entry.get('send_timezone',SEND_ZONE))
    st.info(reason,icon=':material/lightbulb:',title='Why this campaign')


def feedback_form(store, entry, prefix):
    legacy_note=entry.get('editor_note','').strip()
    existing=store.get('feedback_'+entry['id'],[])
    if legacy_note and not any(item.get('note')==legacy_note for item in existing):
        existing.append(dict(note=legacy_note,time=datetime.now().isoformat(timespec='seconds'),version=entry['version'],origin='planner_note'))
        store.put('feedback_'+entry['id'],existing)
    st.markdown('#### Feedback')
    st.caption('Feedback is saved with this proposal for your next revision. It does not automatically rewrite the plan.')
    with st.form(prefix+'_feedback_'+entry['id']):
        note=st.text_area('What would you change?',placeholder='For example: focus on repeat customers, change the angle, or explain the evidence.')
        if st.form_submit_button('Save feedback'):
            if not note.strip():
                st.error('Enter a comment first.')
            else:
                items=store.get('feedback_'+entry['id'],[])
                items.append(dict(note=note.strip(),time=datetime.now().isoformat(timespec='seconds'),version=entry['version']))
                store.put('feedback_'+entry['id'],items)
                st.success('Feedback saved.')
    for item in reversed(store.get('feedback_'+entry['id'],[])):
        st.caption(f"{item['time']} · Version {item['version']}")
        st.text(item['note'])


@st.dialog('Proposal feedback',width='large')
def reject_dialog(path, eid, show_reject=True):
    store=Store(path)
    try:
        entry=next(e for e in store.entries() if e['id']==eid)
        st.subheader(entry['topic'])
        feedback_form(store,entry,'reject')
        if show_reject:
            st.caption('Rejecting keeps this proposal and its history. It will no longer count as approved.')
            if st.button('Reject proposal',icon=':material/close:',type='primary'):
                store.save(entry,review_status='Rejected')
                st.rerun()
    finally:
        store.db.close()


def proposal_card(entry, products, store, path, open_details, reviewer, problems=None, compact=False, prefix='card'):
    if compact:
        if st.button(channel_mark(entry['channel'])+' '+entry['topic'],key=prefix+'_detail_'+entry['id'],width='stretch',wrap=True,help=entry['channel']+' · Open proposal'):
            open_details(entry['id'])
        return
    facts=[p for p in products if p['product_id'] in entry['product_ids']]
    data=store.get('inputs') if entry.get('synthetic') else None
    context=demo_context(entry,data) if data else None
    topic=context['topic'] if context else entry['topic']
    audience=context['audience'] if context else entry['audience']
    if context:
        reason=context['card_reason']
    else:
        stocks=[p['inventory_count'] for p in facts if p.get('inventory_count') is not None]
        reason=(f'{sum(stocks):g} available. ' if stocks else '')+'Scheduled in your selected publishing rhythm; review audience fit.'
    send_time=entry.get('send_time',SEND_TIME)
    zone=entry.get('send_timezone',SEND_ZONE)
    try:
        scheduled=datetime.fromisoformat(entry['date']+'T'+send_time).replace(tzinfo=ZoneInfo(zone))
        timing=scheduled.strftime('%a %d %b · %H:%M %Z')
    except (ValueError,KeyError):
        timing=entry['date']+' · '+send_time+' · '+zone
    with st.container(border=True,height='stretch',gap='small',key='proposal_'+prefix+'_'+entry['id']):
        icon, schedule=st.columns([1,6],vertical_alignment='center')
        icon.image(channel_svg(entry['channel']),width=32,alt=entry['channel'])
        schedule.caption('Suggested send' if entry['channel']=='Email' else 'Suggested publish')
        schedule.markdown('**'+timing+'**')
        st.subheader(topic,anchor=False)
        st.markdown('**Who**  '+audience)
        st.info(reason,icon=':material/lightbulb:')
        linked=[b['name'] for b in store.get('campaign_briefs',[]) if b['id'] in entry.get('alignment_ids',[])]
        if linked: st.caption(':material/campaign: Supports '+', '.join(linked))
        st.space('stretch')
        if st.button('View proposal',key=prefix+'_detail_'+entry['id'],width='stretch',icon=':material/arrow_forward:',icon_position='right'):
            open_details(entry['id'])
