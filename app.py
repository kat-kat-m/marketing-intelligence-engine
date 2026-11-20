"""Marketing Intelligence Engine: Streamlit entry point."""
from pathlib import Path

import streamlit as st

from styles import GLOBAL_CSS

HERE = Path(__file__).parent

st.set_page_config(page_title='Marketing Intelligence Engine', page_icon=':material/explore:', layout='wide')
st.html(GLOBAL_CSS)

# Keep the workspace choice when visitors move between the About page and the engine.
if 'workspace_mode' in st.session_state:
    st.session_state['workspace_mode'] = st.session_state['workspace_mode']

# Absolute paths so the app starts correctly from any working directory.
page = st.navigation([
    st.Page(HERE / 'app_pages' / 'about.py', title='About the platform', icon=':material/info:', default=True),
    st.Page(HERE / 'app_pages' / 'engine.py', title='Open engine', icon=':material/hub:', url_path='engine'),
], position='top')
page.run()
