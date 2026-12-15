"""
Participant ID page for new raters (after consent, before the practice clips).
Generates a random ID once, shows it and saves the bare user record (ID, consent, time).
The questionnaire answers are saved separately at the end (pages/questionnaire.py).
"""
import streamlit as st

from utils.data_persistence import get_all_existing_user_ids, save_user_data
from utils.navigation import get_next_page, get_prev_page


def show():
    """Display the generated participant ID."""
    config = st.session_state.config
    user = st.session_state.user

    if not user.user_id:
        try:
            user.generate_random_user_id(get_all_existing_user_ids())
        except Exception as e:
            st.error(f"⚠️ Die Teilnahme-ID konnte nicht erzeugt werden: {e}")
            print(f"[ERROR] User ID generation failed: {e}")
            return

    st.title("✅ Ihre Teilnahme-ID")
    st.markdown("### Ihre Teilnahme-ID lautet:")
    st.markdown(f"# `{user.user_id}`")

    st.warning("""
    **⚠️ WICHTIG: Bitte notieren Sie sich Ihre Teilnahme-ID!**

    Sie benötigen diese ID, wenn Sie die Bewertung später fortsetzen oder Ihre Daten löschen lassen möchten.
    Nur über diese ID können wir Ihre Angaben zuordnen.
    """)

    st.markdown("---")
    col1, col2, col3 = st.columns([1, 1, 1])

    with col1:
        if st.button("◀️ Zurück", use_container_width=True):
            st.session_state.page = get_prev_page('user_id', config)
            st.rerun()

    with col3:
        if st.button("Verstanden, weiter ▶️", use_container_width=True, type="primary"):
            if st.session_state.get('user_saved') or save_user_data(user):
                st.session_state.user_saved = True
                st.session_state.page = get_next_page('user_id', config)
                st.rerun()
            else:
                st.error("Ihre Angaben konnten nicht gespeichert werden. Bitte versuchen Sie es erneut.")
