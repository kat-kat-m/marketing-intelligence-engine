"""Step 5 · Learn: import results, review learnings, choose what to listen for next."""
import pandas as pd
import streamlit as st

from ai_engine import AIUnavailable, available
from results_loop import METRICS, TEMPLATE_COLUMNS, ai_questions, demo_results, next_questions, prediction_check, save_results, template_rows, validate_results


def render_learn(store, key, demo=False):
    st.title(':material/insights: Learn')
    st.caption('Link results to the proposal version that ran, compare against a baseline, and turn what you see into the next question to listen for. '
               'Results describe what happened; they do not prove the content caused it.')
    entries = store.entries()
    if not entries:
        st.info('Build a calendar first. Results attach to calendar proposals.')
        return
    with st.container(border=True):
        st.markdown('**1 · Add results**')
        st.caption('Download the template (one row per proposal and metric), fill in values from your email or social platform, and upload it. '
                   f'Metrics: {", ".join(METRICS)}. Rates are percentages (e.g. 3.4).')
        cols = st.columns([1, 2])
        cols[0].download_button('Download results template', pd.DataFrame(template_rows(entries), columns=TEMPLATE_COLUMNS).to_csv(index=False),
                                'results-template.csv', 'text/csv', key=key + '_tmpl')
        upload = cols[1].file_uploader('Upload completed results (CSV)', type=['csv'], key=key + '_results_upload')
        if upload is not None and st.button('Import results', key=key + '_import_results', type='primary'):
            try:
                rows = pd.read_csv(upload).fillna('').to_dict('records')
                count = save_results(store, validate_results(rows, entries))
                st.success(f'Imported {count} results.')
                st.rerun()
            except (ValueError, UnicodeError, pd.errors.ParserError) as exc:
                st.error('Import rejected. Saved results are unchanged.\n\n' + str(exc))
        if demo and st.button('Load fictional sample results', key=key + '_demo_results', icon=':material/science:',
                              help='Deterministic, clearly labelled fictional numbers for demonstrating the loop.'):
            save_results(store, validate_results(demo_results(entries), entries, fictional=True))
            st.rerun()

    results = store.get('results', [])
    if not results:
        st.info('No results yet. Import a results file' + (' or load the fictional sample' if demo else '') + ' to see learnings.')
        return
    if any(r.get('fictional') for r in results):
        st.warning('Some results are fictional demo data. Do not use them for real decisions.', icon=':material/science:')
    learned = store.get('learnings', [])

    st.markdown('**2 · What we observed**')
    channel_rows = [l for l in learned if l['kind'] == 'channel' and l['lift'] is not None]
    if channel_rows:
        chart = pd.DataFrame([{'Group': f"{l['name']} · {METRICS[l['metric']]}", 'Lift vs baseline (%)': l['lift']} for l in channel_rows]).set_index('Group')
        st.bar_chart(chart, horizontal=True, height=60 + 32 * len(channel_rows))
    for l in learned[:8]:
        icon = ':material/trending_up:' if (l['lift'] or 0) > 0 else ':material/trending_down:' if (l['lift'] or 0) < 0 else ':material/remove:'
        st.markdown(f"{icon} `{l['id']}` {l['text']}")
    st.caption('Learnings with the largest lifts are shared with AI drafts as evidence (labelled as observed, not causal).')

    with st.expander('Results by proposal, with prediction checks', icon=':material/table:'):
        st.dataframe(pd.DataFrame([dict(date=r['date'], channel=r['channel'], topic=r['topic'], metric=METRICS[r['metric']], value=r['value'],
                                        baseline=r['baseline'], prediction=r.get('prediction', ''), check=prediction_check(r),
                                        version=r['entry_version'], fictional=r.get('fictional', False)) for r in sorted(results, key=lambda r: r['date'])]),
                     hide_index=True, width='stretch')

    st.markdown('**3 · What to listen for next**')
    suggestions = st.session_state.get(key + '_questions') or next_questions(learned)
    if available() and st.button('Suggest questions with AI', key=key + '_ai_q', icon=':material/auto_awesome:'):
        try:
            st.session_state[key + '_questions'] = ai_questions(learned)
            st.rerun()
        except (AIUnavailable, ValueError) as exc:
            st.error(str(exc))
    chosen = st.multiselect('Questions to add to Listening', suggestions, default=suggestions[:2], key=key + '_q_pick')
    if st.button('Add to listening prompts', key=key + '_q_save', disabled=not chosen):
        store.put('listening_prompts', list(dict.fromkeys(store.get('listening_prompts', []) + chosen)))
        st.success('Added. They appear at the top of Listening in Intelligence.')
