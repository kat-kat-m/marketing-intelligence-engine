"""Company-owned account registry; authorization state is never inferred."""
import uuid
import streamlit as st
from competitor_report import valid_url
from channel_icons import channel_symbol

PLATFORMS=['Instagram','Facebook','LinkedIn','TikTok','X (Twitter)','YouTube','Pinterest','Meta Ads','Google Ads','LinkedIn Ads']


def save_channel(store,platform,name,url):
    if platform not in PLATFORMS or not name.strip() or not valid_url(url):
        raise ValueError('Choose a platform, add an account name and use a valid profile or account URL.')
    accounts=store.get('company_channels',[])
    existing=next((a for a in accounts if a['platform']==platform and a['url'].rstrip('/').casefold()==url.rstrip('/').casefold()),None)
    if existing:
        existing.update(name=name.strip(),active=True)
    else:
        accounts.append(dict(id='ACCOUNT-'+uuid.uuid4().hex[:10],platform=platform,name=name.strip(),url=url.strip(),active=True,authorization='Not authorized',sync='Not connected'))
    store.put('company_channels',accounts)


def render_company_channels(store):
    st.subheader(':material/share: Company channels')
    st.caption('Your own social profiles and advertising accounts, kept separately from competitor research.')
    accounts=store.get('company_channels',[])
    for account in [a for a in accounts if a.get('active',True)]:
        with st.container(border=True):
            st.markdown('**'+channel_symbol(account['platform'])+' '+account['name']+'**')
            st.caption(account['platform']+' · Profile recorded · Live sync not connected')
            with st.container(horizontal=True):
                st.link_button('Open account',account['url'])
                if st.button('Remove account',key='remove_account_'+account['id']):
                    account['active']=False;store.put('company_channels',accounts);st.rerun()
    with st.popover('Add company channel',icon=':material/add:'):
        with st.form('company_channel'):
            platform=st.selectbox('Platform',PLATFORMS)
            name=st.text_input('Account or page name')
            url=st.text_input('Profile or account URL',placeholder='https://…')
            st.caption('Do not enter passwords or access tokens here.')
            if st.form_submit_button('Save account'):
                try:save_channel(store,platform,name,url);st.rerun()
                except ValueError as exc:st.error(str(exc))
    with st.expander('Enable a live data connection'):
        st.write('Live metrics require an authorized provider connection and a verified data import into this app. Windsor.ai is an available option for social and advertising data. Adding a profile here does not connect it.')
        st.caption('Adding an account URL records it for planning only. It does not authorize data access, publishing or ad spend. Live data imports will need a verified connection before they can inform recommendations.')
