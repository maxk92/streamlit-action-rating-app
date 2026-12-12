"""
Login page - Check if user has participated before.
"""
import streamlit as st
from utils.data_persistence import user_exists, get_all_existing_user_ids, save_user_data, has_been_debriefed
from utils.navigation import get_next_page

FIRST_TIME = "Nein, ich nehme zum ersten Mal teil"
RETURNING = "Ja, ich habe bereits teilgenommen"


def show():
    """Display the login screen."""
    config = st.session_state.config
    settings = config.get('settings', {})

    # If a new-user ID was just generated (skip_questionnaire path), show confirmation panel
    if st.session_state.get('login_id_generated', False):
        _show_id_confirmation(config)
        return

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
            help="Ihre Teilnahme-ID wurde Ihnen nach dem Fragebogen angezeigt."
        ).strip()

        # Check if user ID exists
        if user_id_input:
            if user_exists(user_id_input):
                st.success(f"✓ Teilnahme-ID „{user_id_input}“ gefunden!")
                st.session_state.user_id_valid = True
                # Store the user ID as entered (preserve original case)
                st.session_state.validated_user_id = user_id_input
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
                    # Valid returning user — jump directly past questionnaire
                    st.session_state.user.user_id = st.session_state.get('validated_user_id', user_id_input)
                    enable_familiarization = settings.get('enable_familiarization', True)
                    if has_been_debriefed(st.session_state.user.user_id):
                        # Knows the real aim of the study: no further ratings
                        st.session_state.page = 'debriefing'
                    else:
                        st.session_state.page = 'pre_familiarization' if enable_familiarization else 'videoplayer'
                    st.rerun()
            else:
                # New user
                skip_questionnaire = settings.get('skip_questionnaire', False)
                skip_consent = settings.get('skip_consent', False)

                if skip_questionnaire:
                    # Generate ID immediately; show confirmation before proceeding
                    user = st.session_state.user
                    try:
                        existing_ids = get_all_existing_user_ids()
                        user.generate_random_user_id(existing_ids)
                        st.session_state.login_id_generated = True
                        st.rerun()
                    except Exception as e:
                        st.error(f"⚠️ Die Teilnahme-ID konnte nicht erzeugt werden: {e}")
                else:
                    # Must go through questionnaire; skip consent if configured
                    st.session_state.page = 'questionnaire' if skip_consent else 'consent'
                    st.rerun()


def _show_id_confirmation(config):
    """Confirmation panel shown to new users when questionnaire is skipped."""
    user = st.session_state.user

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

    with col3:
        if st.button("Verstanden, weiter ▶️", use_container_width=True, type="primary"):
            if save_user_data(user):
                st.session_state.login_id_generated = False
                st.session_state.page = get_next_page('questionnaire', config)
                st.rerun()
            else:
                st.error("Ihre Angaben konnten nicht gespeichert werden. Bitte versuchen Sie es erneut.")
