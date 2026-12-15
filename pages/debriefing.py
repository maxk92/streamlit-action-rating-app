"""
Debriefing page - Thanks the rater and briefly states what the ratings are used for.
Texts come from the "debriefing" block in page_texts.yaml. Nothing is saved here.
There is deliberately no button back to the rating.
"""
import streamlit as st


def show():
    """Display the debriefing screen."""
    config = st.session_state.get('config', {}) or {}
    texts = config.get('pages', {}).get('debriefing', {})

    st.title(texts.get('heading', 'Vielen Dank für Ihre Teilnahme!'))
    st.markdown(texts.get('body', ''))
