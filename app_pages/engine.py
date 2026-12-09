"""The working engine, separate from platform introduction."""
import streamlit as st
from planner import ROOT

calendar_focus = ((st.session_state.get('workspace_mode') == 'Try a demo workspace' and
                  st.session_state.get('next_step', st.session_state.get('workflow_step')) in ['3 · Calendar output','4 · Campaign assets','5 · Learn']) or
                  (st.session_state.get('workspace_mode') == 'Set up your company' and
                   st.session_state.get('company_next',st.session_state.get('company_step')) in ['3 · Calendar output','4 · Campaign assets','5 · Learn']))
if not calendar_focus:
    st.html('<div class="brand"><span class="brand-mark">m.</span><span class="brand-label">Marketing Intelligence Engine</span><span class="brand-sub">The strategy workspace</span></div>')

workspace_host = st.sidebar if calendar_focus else st
workspace=workspace_host.segmented_control('Choose your workspace',['Set up your company','Try a demo workspace'],default='Set up your company',key='workspace_mode')
if workspace=='Try a demo workspace':
    (st.sidebar if calendar_focus else st).info('Travel company demo · Field & Compass Travel is fictional. Its sample data, signals and November 2026 calendar are kept separately from your company.')
    import runpy
    runpy.run_path(str(ROOT / 'demo_workspace.py'))
else:
    from company_workspace import render
    render()
