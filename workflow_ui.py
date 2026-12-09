"""Shared, numbered workflow navigation."""
import streamlit as st

LABELS = ['Gather evidence', 'Set direction', 'Review plan', 'Create content', 'Learn']
ICONS = [':material/hub:', ':material/tune:', ':material/calendar_month:', ':material/palette:', ':material/insights:']


def workflow_panel(steps, key, host=st):
    selected = st.session_state.get(key, steps[0])
    index = steps.index(selected) if selected in steps else 0
    def choose(step):
        st.session_state[key] = step

    with host.container(key=key+'_panel'):
        # Keep real buttons for keyboard navigation and Streamlit callbacks.
        # Scope the numbered circles to this navigator only.
        styles = []
        for i in range(len(steps)):
            selector = f'.st-key-{key}_go_{i} button'
            styles.append(f'''{selector} {{justify-content:flex-start;gap:10px;
                padding:8px 12px;min-height:52px;border-radius:12px;text-align:left;}}
                {selector}::before {{content:"{i+1}";display:grid;place-items:center;
                flex:0 0 28px;height:28px;border-radius:50%;font-size:14px;
                background:{'#ffffff' if i==index else '#e7eef1'};
                color:#315b6c;font-weight:700;}}
                {selector} p {{font-size:14px;}}''')
        st.html('<style>'+''.join(styles)+'</style>')
        columns=st.columns(len(steps), gap='small', wrap=False)
        for i, col in enumerate(columns):
            with col:
                st.button(LABELS[i], key=key+'_go_'+str(i),
                          icon=ICONS[i],
                          type='primary' if i==index else 'secondary', width='stretch',
                          on_click=choose, args=(steps[i],))
    return st.session_state.get(key,steps[0])


def step_guide(number, title, purpose, todo, tip=None, host=st):
    """Plain-language banner: where you are, why this step exists and what to do now."""
    with host.container(border=True, key=f'guide_{number}_{title[:12].replace(" ", "_")}'):
        st.caption(f'Step {number} of 5')
        st.markdown(f'### {title}')
        st.write(purpose)
        st.markdown('**What to do here**')
        st.markdown('\n'.join(f'{i}. {item}' for i, item in enumerate(todo, 1)))
        if tip:
            st.caption(':material/lightbulb: ' + tip)
