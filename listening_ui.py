"""Streamlit panel for reading sources and reviewing observations."""
import json
from urllib.parse import urlsplit

import pandas as pd
import streamlit as st

from ai_engine import AIUnavailable, available
from listening import STATUSES, import_url, merge, normalise_rows, read_source


def _add_source_form(store, products, key):
    with st.form(key + '_add_source', clear_on_submit=True):
        url = st.text_input('Feed or page URL', placeholder='https://example-travel-blog.com/feed')
        pid = st.selectbox('Related product (optional)', [''] + [p['product_id'] for p in products],
                           format_func=lambda x: next((p.get('name') or p.get('trip_name') for p in products if p['product_id'] == x), 'General source'))
        if st.form_submit_button('Add source'):
            parsed = urlsplit(url.strip())
            if parsed.scheme != 'https' or not parsed.hostname:
                st.error('Enter a public HTTPS address.')
            else:
                sources = [s for s in store.get('sources', []) if s['url'] != url.strip()]
                store.put('sources', sources + [dict(title=parsed.hostname, url=url.strip(), kind='Unclassified', product_id=pid, summary='')])
                st.rerun()


def render_listening(store, products, key, allow_add=False):
    st.subheader(':material/hearing: Listening', anchor=False)
    st.caption('Read your saved sources and turn them into dated observations linked to products. '
               'Observations feed AI drafts and company-workspace proposals. They are unverified until you mark them Useful.')
    sources = store.get('sources', [])
    prompts = store.get('listening_prompts', [])
    if prompts:
        with st.container(border=True):
            st.markdown('**Questions to listen for** (from your results)')
            for p in prompts:
                st.markdown('- ' + p)
    if allow_add:
        _add_source_form(store, products, key)
    readable = [s for s in sources if s['url'].startswith('https://')]
    left, right = st.columns([3, 1], vertical_alignment='center')
    left.write(f'{len(readable)} readable HTTPS sources saved' + (' · AI summaries on' if available() else ' · plain extracts (AI off)'))
    if right.button('Read sources now', key=key + '_read', type='primary', disabled=not readable, width='stretch'):
        added, errors = 0, []
        with st.spinner('Reading sources…'):
            for s in readable:
                try:
                    added += merge(store, read_source(s['url'], products))
                except (ValueError, OSError, AIUnavailable) as exc:
                    errors.append(f"{s['url']}: {exc}")
                except Exception as exc:  # Malformed feeds should not stop the batch.
                    errors.append(f"{s['url']}: could not be parsed ({type(exc).__name__}).")
        st.session_state[key + '_listen_notice'] = (added, errors)
        st.rerun()
    if key + '_listen_notice' in st.session_state:
        added, errors = st.session_state.pop(key + '_listen_notice')
        st.success(f'Added {added} new observations.')
        for e in errors:
            st.warning(e)

    with st.expander('Import observations from n8n or a file', icon=':material/upload:'):
        st.caption('Use an n8n workflow (see integrations/n8n/ in the project) or any tool that outputs JSON or CSV with '
                   'title, summary, link, observed_date, product_ids and optional quote and themes.')
        endpoint = st.text_input('HTTPS JSON endpoint (e.g. n8n webhook URL)', store.get('listening_endpoint', ''), key=key + '_endpoint')
        if st.button('Pull from endpoint', key=key + '_pull', disabled=not endpoint.startswith('https://')):
            try:
                added = merge(store, import_url(endpoint, products))
                store.put('listening_endpoint', endpoint)
                st.success(f'Imported {added} new observations.')
            except (ValueError, OSError) as exc:
                st.error(f'Import failed. Existing observations are unchanged. {exc}')
        upload = st.file_uploader('Or upload JSON / CSV', type=['json', 'csv'], key=key + '_obs_upload')
        if upload is not None and st.button('Import file', key=key + '_import_file'):
            try:
                rows = json.load(upload) if upload.name.lower().endswith('.json') else pd.read_csv(upload).fillna('').to_dict('records')
                added = merge(store, normalise_rows(rows, products))
                st.success(f'Imported {added} new observations.')
            except (ValueError, UnicodeError, pd.errors.ParserError) as exc:
                st.error(f'Import failed. Existing observations are unchanged. {exc}')

    observations = store.get('observations', [])
    if not observations:
        st.info('No observations yet. Add a blog, news or review feed and click Read sources now.')
        return
    frame = pd.DataFrame([dict(status=o['status'], date=o['observed_date'], title=o['title'], summary=o['summary'], quote=o.get('quote', ''),
                               products=';'.join(o.get('product_ids', [])), method=o['method'], link=o.get('link', ''), id=o['id']) for o in observations])
    edited = st.data_editor(frame, hide_index=True, width='stretch', key=key + '_obs_editor', disabled=[c for c in frame.columns if c != 'status'],
                            column_config={'status': st.column_config.SelectboxColumn('Status', options=STATUSES, required=True),
                                           'link': st.column_config.LinkColumn('Link')})
    changed = {row['id']: row['status'] for row in edited.to_dict('records')}
    if any(changed[o['id']] != o['status'] for o in observations):
        if st.button('Save status changes', key=key + '_obs_save'):
            store.put('observations', [dict(o, status=changed[o['id']]) for o in observations])
            st.rerun()
