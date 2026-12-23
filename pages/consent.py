"""
Consent page - Participant information and consent form.
"""
import streamlit as st
import os
from utils.navigation import get_next_page, get_prev_page

def show():
    """Display the consent screen."""
    st.title("📋 Teilnehmerinformation und Einwilligung")

    st.markdown("---")

    # Get consent PDF path from config
    config = st.session_state.config
    consent_pdf_path = config.get('paths', {}).get('consent_pdf_path', None)

    # Download button for consent PDF
    if consent_pdf_path and os.path.exists(consent_pdf_path):
        st.markdown("""
        **Alle Informationen zur Studie finden Sie in der Teilnehmerinformation.**

        Bitte laden Sie das Dokument herunter und lesen Sie es sorgfältig, bevor Sie unten Ihre Einwilligung geben.
        """)

        st.markdown("")  # Spacing

        # Read PDF file and create download button
        with open(consent_pdf_path, "rb") as pdf_file:
            pdf_bytes = pdf_file.read()

        col1, col2, col3 = st.columns([1, 1, 1])
        with col2:
            st.download_button(
                label="📄 Teilnehmerinformation öffnen",
                data=pdf_bytes,
                file_name="Teilnehmerinformation.pdf",
                mime="application/pdf",
                use_container_width=True,
                type="primary"
            )
    else:
        st.warning("⚠️ Die Teilnehmerinformation ist nicht verfügbar. Bitte wenden Sie sich an die Studienleitung.")
        if consent_pdf_path:
            print(f"[ERROR] Consent PDF not found: {consent_pdf_path}")

    st.markdown("---")

    # Consent Section
    st.markdown("## Einwilligungserklärung")

    # Consent checkbox
    consent_given = st.checkbox(
        "**Ich bestätige Folgendes:**",
        key="consent_checkbox"
    )

    st.markdown("""
1. Ich habe die Teilnehmerinformation gelesen und verstanden.
2. Ich nehme freiwillig an dieser Studie teil. Ich weiß, dass ich die Teilnahme jederzeit ohne Nachteile abbrechen kann.
3. Ich willige ein, dass meine in der Teilnehmerinformation genannten Daten pseudonymisiert gespeichert und zu
   Forschungszwecken verarbeitet werden. Diese Einwilligung kann ich jederzeit mit Wirkung für die Zukunft widerrufen.
4. Ich bin damit einverstanden, dass die erhobenen Rohdaten möglicherweise in anonymisierter Form veröffentlicht werden,
   also ohne dass ein Rückschluss auf meine Person möglich ist.
5. Ich bin mindestens 18 Jahre alt.
""")

    st.markdown("")
    st.markdown("")

    # Navigation buttons
    col1, col2, col3 = st.columns([1, 1, 1])

    with col1:
        if st.button("◀️ Zurück", use_container_width=True):
            st.session_state.page = get_prev_page('consent', st.session_state.config)
            st.rerun()

    with col3:
        if st.button("Weiter ▶️", use_container_width=True, type="primary"):
            if not consent_given:
                st.error("⚠️ Ohne Ihre Einwilligung können Sie nicht an der Studie teilnehmen.")
                st.stop()
            else:
                # Store consent in session state with timestamp
                from datetime import datetime
                st.session_state.consent_given = True
                st.session_state.consent_timestamp = datetime.now().isoformat(timespec='seconds')
                st.session_state.page = get_next_page('consent', st.session_state.config)
                st.rerun()