"""Single Streamlit entry. Compatibility services have no competing UI routes."""
import os
import signal

import streamlit as st

from .platform_support import IN_BROWSER
from .presentation import BRAND, FOLLOW_MODE, shell
from .universal.palette import is_dark
from .universal.ui import main as unified_main


def quit_button():
    """Shown only when the clickable app started this server without a Terminal window."""
    parent = os.environ.get('INSIGHTPILOT_QUIT_PID', '')
    if IN_BROWSER or not parent.isdigit() or int(parent) != os.getppid(): return
    if st.sidebar.button('Quit InsightPilot', width='stretch', key='quit-app', help='Stops the app on this Mac. Save your project first if you want to keep it.'):
        st.session_state['_quitting'] = True; st.rerun()


@st.dialog('Quit InsightPilot?')
def confirm_quit():
    st.write('This project has unsaved work. Quitting keeps your saved projects and leaves this one out.' if st.session_state.get('_project-unsaved') else 'Your saved projects stay on this Mac.')
    left, right = st.columns(2)
    if left.button('Quit', type='primary', width='stretch', key='quit-confirm'):
        st.success('InsightPilot has stopped. You can close this tab.')
        os.kill(int(os.environ['INSIGHTPILOT_QUIT_PID']), signal.SIGTERM)
    if right.button('Stay', width='stretch', key='quit-cancel'): st.rerun()


def main():
    st.set_page_config(page_title='InsightPilot', page_icon=':material/monitoring:', layout='wide', initial_sidebar_state='expanded')
    st.markdown(shell(is_dark()), unsafe_allow_html=True)
    st.sidebar.markdown(BRAND, unsafe_allow_html=True)
    unified_main()
    with st.sidebar.container(key='follow-mode'):
        st.button('Update colours', key='follow-mode-refresh')
        st.html(FOLLOW_MODE, unsafe_allow_javascript=True)
    quit_button()
    if st.session_state.pop('_quitting', False): confirm_quit()
