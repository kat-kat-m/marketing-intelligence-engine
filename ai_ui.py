"""Streamlit controls for the optional AI layer, shared by both workspaces."""
from html import escape

import streamlit as st

from ai_engine import AIUnavailable, apply_enrichment, available, enrich_proposal
from planner import ROOT

BULK_LIMIT = 12


def _setup_hint():
    st.caption(':material/key: AI drafting is off. Add `ANTHROPIC_API_KEY` to `.streamlit/secrets.toml` '
               'or your environment to turn it on (see README). Everything else works without it.')


def render_ai_panel(store, entry, key):
    """Show the saved AI analysis for a proposal and offer to (re)draft it."""
    if not entry:
        return
    ai = entry.get('ai')
    with st.expander('AI analysis & draft', icon=':material/auto_awesome:', expanded=bool(ai)):
        if not available():
            _setup_hint()
        if ai:
            outdated = ai.get('proposal_version', 0) < entry.get('version', 0) - 1
            st.markdown('**Why this proposal**')
            st.markdown(ai['rationale'])
            st.markdown('**Draft copy**')
            st.markdown(f"**{escape(ai['headline'])}**  \n*{escape(ai.get('preview_text', ''))}*")
            st.text(ai['body'])
            st.caption('Call to action: ' + ai.get('cta', ''))
            cols = st.columns(2)
            cols[0].markdown('**Prediction to test**  \n' + (ai.get('prediction') or '—'))
            cols[1].markdown('**Measure**  \n' + (ai.get('metric') or '—').replace('_', ' '))
            if ai.get('uncertainties'):
                st.info(ai['uncertainties'], icon=':material/help:', title='Check before approving')
            for warning in ai.get('warnings', []):
                st.warning(warning, icon=':material/warning:')
            if ai.get('evidence'):
                with st.container(border=True):
                    st.caption('Evidence the model cited')
                    for cid, text in ai['evidence'].items():
                        st.markdown(f'`{cid}` {text}')
            st.caption(f"AI draft · {ai.get('model', '')} · {ai.get('generated_at', '')}. Review every claim. "
                       'This draft was saved as a new version, so approval was cleared.'
                       + (' The proposal has changed since this draft.' if outdated else ''))
        label = 'Redraft with AI (uses feedback)' if ai else 'Draft with AI'
        if st.button(label, key=f'{key}_ai_{entry["id"]}', icon=':material/auto_awesome:', disabled=not available()):
            with st.spinner('Reading the evidence and drafting…'):
                try:
                    apply_enrichment(store, entry, enrich_proposal(store, entry, root=ROOT))
                except (AIUnavailable, ValueError) as exc:
                    st.error(str(exc))
                    return
            st.rerun(scope='fragment')


def render_bulk_ai(store, entries, key):
    """Draft AI analysis for proposals that do not have one yet."""
    # Skip approved proposals so a bulk run never clears an approval; redraft those one at a time.
    pending = [e for e in entries if not e.get('ai') and e.get('status') not in ('Rejected', 'Approved')]
    if not pending:
        return
    with st.container(border=True):
        left, right = st.columns([3, 1], vertical_alignment='center')
        left.markdown(f':material/auto_awesome: **{len(pending)} draft proposals have no AI analysis yet.**')
        if not available():
            with left:
                _setup_hint()
        else:
            left.caption(f'Drafts up to {BULK_LIMIT} at a time. Each draft is saved as a new version and needs your review.')
        if right.button('Draft with AI', key=key + '_bulk_ai', type='primary', disabled=not available(), width='stretch'):
            batch = pending[:BULK_LIMIT]
            progress = st.progress(0.0, text='Drafting…')
            failures = []
            for i, entry in enumerate(batch, 1):
                try:
                    apply_enrichment(store, entry, enrich_proposal(store, entry, root=ROOT))
                except (AIUnavailable, ValueError) as exc:
                    failures.append(f"{entry['date']} {entry['channel']}: {exc}")
                    if isinstance(exc, AIUnavailable):
                        break
                progress.progress(i / len(batch), text=f'Drafted {i} of {len(batch)}')
            for failure in failures:
                st.error(failure)
            if not failures:
                st.rerun()
