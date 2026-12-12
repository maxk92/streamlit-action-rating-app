"""
Debriefing page - Discloses the real aim of the study after the rating and asks
whether the data may be used. Texts come from the "debriefing" block in page_texts.yaml.
There is deliberately no button back to the rating.
"""
import os
import streamlit as st

from utils.data_persistence import save_debriefing


def show():
    """Display the debriefing screen."""
    config = st.session_state.get('config', {}) or {}
    texts = config.get('pages', {}).get('debriefing', {})
    user_id = st.session_state.user.user_id
    completed = st.session_state.get('completed_all_clips')  # None for returning raters

    # Log right away: from now on this rater must not rate further clips,
    # even if they close the window without answering the question below.
    if not st.session_state.get('debriefing_logged', False):
        st.session_state.debriefing_logged = save_debriefing(user_id, 'opened', completed)

    st.title(texts.get('heading', 'Vielen Dank für Ihre Teilnahme!'))
    st.markdown(texts.get('body', ''))

    pdf_path = config.get('paths', {}).get('debriefing_pdf_path')
    if pdf_path and os.path.exists(pdf_path):
        with open(pdf_path, 'rb') as pdf_file:
            st.download_button(
                label="📄 Aufklärung als PDF herunterladen",
                data=pdf_file.read(),
                file_name="Aufklaerung_zur_Studie.pdf",
                mime="application/pdf"
            )

    st.markdown("---")

    decision = st.session_state.get('data_use_decision')
    if decision is not None:
        st.success(texts.get('final_yes' if decision else 'final_no', '').replace('{user_id}', user_id))
        return

    yes = texts.get('data_use_yes', 'Ja')
    no = texts.get('data_use_no', 'Nein')
    question = texts.get('data_use_question', '')
    st.markdown(f"### {question}")
    choice = st.radio(
        question,
        options=[yes, no],
        index=None,
        key="data_use_radio",
        label_visibility="collapsed"
    )

    if st.button("Angabe speichern", type="primary"):
        if choice is None:
            st.error("⚠️ Bitte wählen Sie eine der beiden Antworten aus.")
        elif save_debriefing(user_id, 'decision', completed, data_use_allowed=(choice == yes)):
            st.session_state.data_use_decision = (choice == yes)
            st.rerun()
        else:
            st.error("❌ Ihre Angabe konnte nicht gespeichert werden. Bitte versuchen Sie es erneut.")
