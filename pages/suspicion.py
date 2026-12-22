"""
Open question between the questionnaire and the debriefing: did the rater notice anything (suspicion check)?
Must come before the debriefing. The answer is optional and is added to the questionnaire record that is already saved.
Texts come from the "final_question" block in page_texts.yaml.
"""
import streamlit as st

from utils.data_persistence import update_questionnaire

NO_ANSWER = "(keine Angabe)"  # reached this screen but wrote nothing; an empty cell = never got here


def show():
    """Display the open question."""
    config = st.session_state.get('config', {}) or {}
    texts = config.get('pages', {}).get('final_question', {})

    st.title(texts.get('heading', 'Ist Ihnen etwas aufgefallen?'))
    st.markdown(texts.get('body', ''))

    with st.form("final_question_form"):
        answer = st.text_area(
            label=texts.get('label', 'Ihre Antwort'),
            key="field_noticed_anything",
            height=180,
            max_chars=5000,
            placeholder=texts.get('placeholder', ''),
        )
        col1, col2, col3 = st.columns([1, 1, 1])
        with col3:
            submitted = st.form_submit_button("Weiter ▶️", use_container_width=True, type="primary")

    if submitted:
        saved = update_questionnaire(st.session_state.user.user_id, {'noticed_anything': answer.strip() or NO_ANSWER})
        # Do not trap the rater here: after a second failed attempt they still get the debriefing
        if saved or st.session_state.get('final_question_failed', False):
            st.session_state.page = 'debriefing'
            st.rerun()
        st.session_state.final_question_failed = True
        st.error("❌ Ihre Antwort konnte nicht gespeichert werden. Bitte klicken Sie noch einmal auf „Weiter“.")
