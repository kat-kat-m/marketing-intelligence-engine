"""Platform introduction and practical getting-started guide."""
import streamlit as st
from hero_visual import render_hero
from plan_window import shared_storage


def open_demo():
    st.session_state['workspace_mode'] = 'Try a demo workspace'


def open_company():
    st.session_state['workspace_mode'] = 'Set up your company'


st.html('<div class="brand"><span class="brand-mark">m.</span><span class="brand-label">Marketing Intelligence Engine</span></div>')
render_hero()

with st.container(border=True):
    st.subheader('See it work in two minutes', anchor=False)
    st.write('Explore Field & Compass Travel, a fictional tour operator. The engine reads its sales, '
             'inventory, launches and market signals, proposes a month of email and social content, '
             'and shows the evidence behind every idea.')
    with st.container(horizontal=True):
        if st.button('Try the demo', type='primary', icon=':material/play_arrow:', on_click=open_demo):
            st.switch_page('app_pages/engine.py')
        if st.button('Use my own company', icon=':material/business:', on_click=open_company):
            st.switch_page('app_pages/engine.py')

st.subheader('The problem it solves', anchor=False)
st.write('AI can write marketing content in seconds, but it cannot tell you whether that content is true, '
         'on-strategy or worth sending. This engine starts from your business facts instead: what is selling, '
         'what is launching, what has stock and what your market is talking about. Every proposal shows '
         'the records behind it, and nothing leaves the workspace until a person approves it.')

st.subheader('How it works', anchor=False)
steps = [
    ('hub', '1 · Gather evidence', 'Collect the facts', 'Products, sales, campaigns and market signals in one place. Listening turns news feeds and web pages into dated observations.'),
    ('tune', '2 · Set direction', 'Decide what matters', 'Rank priorities such as sales, launches and trends, then choose channels and how often to post.'),
    ('calendar_month', '3 · Review plan', 'Check every proposal', 'Open any calendar entry to see why it was suggested. Draft copy with AI, which may only cite the evidence. Approve or reject.'),
    ('palette', '4 · Create content', 'Make the campaign', 'Turn approved proposals into email and social creative, preview it, approve it and export it.'),
    ('insights', '5 · Learn', 'Close the loop', 'Import results, compare them with a baseline and the original prediction, and feed what you learn into the next plan.'),
]
for row in (steps[:3], steps[3:]):
    for col, (icon, label, title, description) in zip(st.columns(3), row):
        with col.container(border=True, height='stretch'):
            st.markdown(f':material/{icon}: **{label}**')
            st.markdown(f'**{title}**')
            st.write(description)

with st.expander('What is real and what is still a prototype', icon=':material/construction:'):
    st.write('**Working now:** planning rules and constraints, evidence-linked proposals, optional AI drafting with '
             'citation checks, listening (RSS, pages, n8n import), two-stage approvals, creative export and results import.')
    st.write('**Not yet:** live connections to business systems and ad platforms, user accounts, and publishing. '
             'The engine never sends or publishes anything.')
    st.write('**Demo data:** Field & Compass Travel, its products, sales, signals and results are all fictional.')

with st.expander('Your data', icon=':material/verified_user:'):
    if shared_storage():
        st.write('Your company workspace is saved on this computer, separately from the fictional demo.')
    else:
        st.write('Each visitor gets a private workspace. Nothing you enter is visible to other visitors, and it is '
                 'cleared when you close the tab or after a few hours. Do not enter confidential information in this public demo.')
