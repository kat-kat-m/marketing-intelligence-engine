"""Platform introduction and practical getting-started guide."""
import streamlit as st
from hero_visual import render_hero

st.html('<div class="brand"><span class="brand-mark">m.</span><span class="brand-label">Marketing Intelligence Engine</span></div>')
render_hero()
st.page_link('app_pages/engine.py', label='Open the engine', icon=':material/arrow_forward:')

st.subheader('Built around your business')
st.write('Marketing Intelligence Engine is a working prototype for turning company information into a marketing plan and campaign creative. It is being developed for businesses across industries. Travel is our demonstration case, with fictional data you can explore before setting up your own company.')
st.write('The ambition is to bring products, availability, customer insights and market signals into one workspace, so each campaign has a clear audience, purpose and reason behind it. You review the plan and the finished content before anything leaves the workspace.')

st.subheader('How to use it')
steps=[
    ('hub','1 · Intelligence','Build the picture','Add your company details, review a website scan, upload your catalogue, and listen to your sources: feeds and pages become dated observations linked to your products.'),
    ('tune','2 · Direction','Set your priorities','Choose your audience, channels, planning dates and publishing rhythm. Add the campaign messages and constraints the plan should follow.'),
    ('calendar_month','3 · Plan','Review the proposals','Explore the calendar, inspect the supporting facts, adjust product selection and leave feedback. Approve the proposals you want to develop.'),
    ('palette','4 · Creative','Make the campaign','Use Go to design on an approved proposal. Edit the copy, images and button links, preview the result, then approve and export the finished creative.'),
    ('insights','5 · Learn','Close the loop','Import results, compare them with a baseline and the proposal\'s prediction, and turn what you learn into the next question to listen for.'),
]
for row in (steps[:2],steps[2:4],steps[4:]):
    for col,(icon,label,title,description) in zip(st.columns(2),row):
        with col.container(border=True,height='stretch'):
            st.markdown(f':material/{icon}: **{label}**')
            st.subheader(title,anchor=False)
            st.write(description)

st.subheader('What you can use today')
left,right=st.columns(2)
with left:
    st.markdown(':material/check_circle: **Available in this prototype**')
    st.write('Company profiles, catalogue uploads, source listening (RSS, pages, n8n import), planning controls, calendar proposals, optional evidence-grounded AI drafts, feedback, separate proposal and creative approvals, creative exports and results import.')
with right:
    st.markdown(':material/construction: **Still being developed**')
    st.write('Reliable scanning across all websites, live business-system and ad-platform connections, accounts and hosting. Calendar slots use rules; AI drafts the reasoning and copy when an API key is added. The engine does not publish or send campaigns.')

with st.expander('Your work and approvals',icon=':material/verified_user:'):
    st.write('Your company workspace is saved on this computer, separately from the fictional demo. Approving a proposal agrees the plan. Approving creative is a separate review of the final content. Editing a proposal can require its creative to be reviewed again.')
    st.write('Use Version history to inspect earlier saves. Remove from calendar removes a proposal from the current plan while retaining its history.')

st.page_link('app_pages/engine.py',label='Start planning',icon=':material/arrow_forward:')
