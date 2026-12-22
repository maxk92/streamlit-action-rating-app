"""
Login page - Check if user has participated before.
"""
import streamlit as st
from utils.data_persistence import user_exists, has_completed_questionnaire
from utils.navigation import get_next_page

FIRST_TIME = "Nein, ich nehme zum ersten Mal teil"
RETURNING = "Ja, ich habe bereits teilgenommen"


def show():
    """Display the login screen."""
    config = st.session_state.config
    settings = config.get('settings', {})

    st.title("🔐 Anmeldung")

    st.markdown("### Haben Sie bereits an dieser Studie teilgenommen?")

    # Radio button for Yes/No
    participated = st.radio(
        "Bitte auswählen:",
        options=[FIRST_TIME, RETURNING],
        key="participated_radio",
        label_visibility="collapsed"
    )

    st.markdown("")  # Spacing

    # If user selected "Yes", show user ID input
    if participated == RETURNING:
        st.markdown("### Bitte geben Sie Ihre Teilnahme-ID ein")

        user_id_input = st.text_input(
            "Teilnahme-ID:",
            key="user_id_input",
            placeholder="Ihre Teilnahme-ID (z. B. ABCD12)",
            help="Ihre Teilnahme-ID wurde Ihnen zu Beginn Ihrer ersten Teilnahme angezeigt."
        ).strip()

        # Check if user ID exists
        if user_id_input:
            if user_exists(user_id_input):
                st.success(f"✓ Teilnahme-ID „{user_id_input}“ gefunden!")
                st.session_state.user_id_valid = True
                # IDs are generated in upper case; store them that way, otherwise ratings and questionnaire do not join
                st.session_state.validated_user_id = user_id_input.upper()
            else:
                st.error("⚠️ Teilnahme-ID nicht gefunden. Bitte prüfen Sie Ihre Eingabe oder wählen Sie „Nein“, wenn Sie zum ersten Mal teilnehmen.")
                st.info("💡 Falls Sie Ihre Teilnahme-ID nicht mehr wissen, wenden Sie sich bitte an die Studienleitung.")
                st.session_state.user_id_valid = False
        else:
            st.session_state.user_id_valid = False

    # Navigation buttons
    st.markdown("")
    st.markdown("")
    col1, col2, col3 = st.columns([1, 1, 1])

    with col1:
        if st.button("◀️ Zurück", use_container_width=True):
            st.session_state.page = 'welcome'
            st.rerun()

    with col3:
        if st.button("Weiter ▶️", use_container_width=True, type="primary"):
            if participated == RETURNING:
                if not user_id_input:
                    st.error("Bitte geben Sie Ihre Teilnahme-ID ein.")
                    st.info("💡 Falls Sie Ihre Teilnahme-ID nicht mehr wissen, wenden Sie sich bitte an die Studienleitung.")
                    st.stop()
                elif not st.session_state.get('user_id_valid', False):
                    st.error("Teilnahme-ID nicht gefunden. Bitte prüfen Sie Ihre Eingabe.")
                    st.info("💡 Falls Sie Ihre Teilnahme-ID nicht mehr wissen, wenden Sie sich bitte an die Studienleitung.")
                    st.stop()
                else:
                    # Valid returning user: resume the rating
                    st.session_state.user.user_id = st.session_state.get('validated_user_id', user_id_input)
                    st.session_state.user_saved = True
                    enable_familiarization = settings.get('enable_familiarization', True)
                    if has_completed_questionnaire(st.session_state.user.user_id):
                        # Finished (questionnaire answered, aim disclosed): no further ratings
                        st.session_state.page = 'debriefing'
                    else:
                        st.session_state.page = 'pre_familiarization' if enable_familiarization else 'videoplayer'
                    st.rerun()
            else:
                # New user: consent (if not skipped), then the generated ID (pages/user_id.py)
                st.session_state.page = get_next_page('login', config)
                st.rerun()
