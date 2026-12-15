"""
Screen between the rating and the questionnaire: thanks the rater and announces the questionnaire and the debriefing.
Texts come from the "pre_questionnaire" block in page_texts.yaml. After "Teilnahme beenden"
(clips left to rate) there is a button back to the rating, in case somebody got here by accident.
"""
import streamlit as st


def show():
    """Display the screen that announces the questionnaire."""
    config = st.session_state.get('config', {}) or {}
    texts = config.get('pages', {}).get('pre_questionnaire', {})

    st.title(texts.get('heading', 'Vielen Dank für Ihre Teilnahme!'))
    st.markdown(texts.get('body', ''))

    clips_left = not st.session_state.get('completed_all_clips', False)
    if clips_left:
        st.info(texts.get('return_hint', ''))

    st.markdown("---")

    col1, col2, col3 = st.columns([1, 1, 1])

    with col1:
        if clips_left and st.button("◀️ Zurück zur Bewertung", use_container_width=True):
            st.session_state.confirm_back = False
            st.session_state.page = 'videoplayer'
            st.rerun()

    with col3:
        if st.button("Weiter zum Fragebogen ▶️", use_container_width=True, type="primary"):
            st.session_state.page = 'questionnaire'
            st.rerun()
