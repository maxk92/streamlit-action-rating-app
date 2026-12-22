"""
Questionnaire page - Collect demographic and experience information at the END of the participation
(after all clips are rated or after "Teilnahme beenden"), so that the questions cannot hint at the aim of the
study before the rating. Dynamically builds the form from config/questionnaire_fields.yaml.
Answers are saved with save_questionnaire(); then the open question (pages/suspicion.py) and the debriefing follow. There is no way back to the rating.
"""
import re
import streamlit as st
from utils.config_loader import load_questionnaire_fields
from utils.data_persistence import save_questionnaire

EMAIL_PATTERN = re.compile(r"\w[^@\s]*@[^@\s]+\.[^@\s]+")


def show_multi_select(field_config):
    """
    Checkboxes: one block per entry of `columns` (side by side, on phones below each other), then `options` and an
    optional free-text field (`other_text`). Returns the ticked values in config order as one string,
    e.g. "DE_professional; AT_academy"; a filled free-text field adds "other".
    """
    field_name = field_config.get('field_name', '')

    def ticked(options):
        # Escape a leading number ("2. Liga"), otherwise Markdown reads it as a list and drops it
        return [o['value'] for o in options
                if st.checkbox(re.sub(r"^(\d+)\.", r"\1\\.", o['label']), key=f"field_{field_name}_{o['value']}")]

    chosen = []
    blocks = field_config.get('columns', [])
    if blocks:
        for column, block in zip(st.columns(len(blocks)), blocks):
            with column:
                st.markdown(f"**{block['heading']}**")
                chosen += ticked(block['options'])

    other = field_config.get('other_text')
    if other:
        text = st.text_input(other['label'], key=f"field_{other['field_name']}", max_chars=200).strip()
        st.session_state.user.set_field_value(other['field_name'], text)
        if text:
            chosen.append('other')

    chosen += ticked(field_config.get('options', []))
    return '; '.join(chosen)


def validation_errors(field_config, value):
    """Return the error messages for a filled field (missing required fields are checked separately)."""
    title = field_config.get('title', '')
    if field_config.get('type') == 'multi_select' and value:
        exclusive = field_config.get('exclusive_value')
        chosen = value.split('; ')
        if exclusive in chosen and len(chosen) > 1:
            label = next(o['label'] for o in field_config['options'] if o['value'] == exclusive)
            return [f"„{title}“: Die Antwort „{label}“ kann nicht mit anderen Angaben kombiniert werden."]
    if field_config.get('format') == 'email' and value and not EMAIL_PATTERN.fullmatch(value.strip()):
        return [f"„{title}“: Bitte prüfen Sie die Adresse oder lassen Sie das Feld leer."]
    return []


def show():
    """Display the questionnaire screen."""
    config = st.session_state.config

    # Load questionnaire fields
    if 'questionnaire_fields' not in st.session_state:
        st.session_state.questionnaire_fields = load_questionnaire_fields(config)

    show_questionnaire_form(st.session_state.questionnaire_fields)

def show_questionnaire_form(fields):
    """Display the main questionnaire form."""
    user = st.session_state.user

    st.title("📋 Fragebogen")
    st.markdown("Bitte beantworten Sie die folgenden Fragen zu Ihrer Person und Ihrer Fußballerfahrung:")
    st.markdown("---")

    # Create form
    with st.form("questionnaire_form"):
        # Process fields and group related ones
        processed_groups = set()

        for field_config in fields:
            field_type = field_config.get('type', 'text')
            field_name = field_config.get('field_name', '')
            title = field_config.get('title', '')
            hint_text = field_config.get('hint_text', '')
            help_text = field_config.get('help_text', '')
            group = field_config.get('group', None)

            # Skip if already processed as part of a group
            if group and group in processed_groups:
                continue

            if field_type == 'multiple_choice':
                # Multiple choice field
                options = field_config.get('options', [])
                required = field_config.get('required_to_proceed', False)
                if title:
                    st.markdown(f"**{title}** {'*(Pflichtfeld)*' if required else ''}")
                if help_text:
                    st.caption(help_text)

                selected = st.radio(
                    label=title or "Bitte auswählen:",
                    options=options,
                    index=None,  # no preselection, otherwise a skipped question stores the first option
                    key=f"field_{field_name}",
                    horizontal=True,
                    label_visibility="collapsed" if title else "visible"
                )

                # Store value
                user.set_field_value(field_name, selected)

            elif field_type == 'multi_select':
                # Tick all that apply
                required = field_config.get('required_to_proceed', False)
                if title:
                    st.markdown(f"**{title}** {'*(Pflichtfeld)*' if required else ''}")
                if help_text:
                    st.caption(help_text)

                # Store value
                user.set_field_value(field_name, show_multi_select(field_config))

            elif field_type == 'dropdown':
                # Single choice from a long option list
                required = field_config.get('required_to_proceed', False)
                if title:
                    st.markdown(f"**{title}** {'*(Pflichtfeld)*' if required else ''}")
                if help_text:
                    st.caption(help_text)

                selected = st.selectbox(
                    label=title or hint_text,
                    options=field_config.get('options', []),
                    index=None,
                    key=f"field_{field_name}",
                    placeholder=hint_text or "Bitte auswählen",
                    label_visibility="collapsed" if title else "visible"
                )

                # Store value
                user.set_field_value(field_name, selected)

            elif field_type in ('text', 'numeric'):
                # Handle grouped fields (e.g., birthday)
                if group:
                    # Find all fields in this group
                    group_fields = [f for f in fields if f.get('group') == group]

                    # Get title from first field with a title
                    group_title = next((f.get('title') for f in group_fields if f.get('title')), '')

                    # Check if any field in the group is required
                    group_required = any(f.get('required_to_proceed', False) for f in group_fields)

                    if group_title:
                        st.markdown(f"**{group_title}** {'*(Pflichtfeld)*' if group_required else ''}")

                    # Create columns for group fields
                    cols = st.columns(len(group_fields))

                    for idx, gf in enumerate(group_fields):
                        gf_name = gf.get('field_name', '')
                        gf_hint = gf.get('hint_text', '')
                        gf_type = gf.get('type', 'text')
                        max_len = gf.get('max_length', None)

                        with cols[idx]:
                            if gf_type == 'numeric':
                                value = st.number_input(
                                    label=gf_hint,
                                    key=f"field_{gf_name}",
                                    min_value=0,
                                    step=1,
                                    value=None,
                                    label_visibility="collapsed",
                                    placeholder=gf_hint
                                )
                            else:
                                value = st.text_input(
                                    label=gf_hint,
                                    key=f"field_{gf_name}",
                                    max_chars=max_len,
                                    placeholder=gf_hint,
                                    label_visibility="collapsed"
                                )

                            # Store value
                            if value is not None:
                                user.set_field_value(gf_name, value)

                    processed_groups.add(group)

                else:
                    # Single field (not grouped)
                    max_len = field_config.get('max_length', None)
                    required = field_config.get('required_to_proceed', False)

                    # Display title as bold markdown if it exists (same as multiple choice)
                    if title:
                        st.markdown(f"**{title}** {'*(Pflichtfeld)*' if required else ''}")
                    if help_text:
                        st.caption(help_text)

                    if field_type == 'numeric':
                        value = st.number_input(
                            label=title if title else hint_text,
                            key=f"field_{field_name}",
                            min_value=0,
                            step=1,
                            value=None,
                            placeholder=hint_text,
                            label_visibility="collapsed" if title else "visible"
                        )
                    else:
                        value = st.text_input(
                            label=title if title else hint_text,
                            key=f"field_{field_name}",
                            max_chars=max_len,
                            placeholder=hint_text,
                            label_visibility="collapsed" if title else "visible"
                        )

                    # Store value
                    if value is not None:
                        user.set_field_value(field_name, value)

            st.markdown("")  # Add spacing between fields

        # Form submission button (no way back to the rating)
        st.markdown("---")
        col1, col2, col3 = st.columns([1, 1, 1])

        with col3:
            next_button = st.form_submit_button("Absenden ▶️", use_container_width=True, type="primary")

    if next_button:
        # Validate that required fields are filled
        missing_fields = []

        # Check all fields marked as required_to_proceed
        for field_config in fields:
            if field_config.get('required_to_proceed', False):
                field_name = field_config.get('field_name', '')
                field_value = user.data.get(field_name)
                field_title = field_config.get('title', field_config.get('hint_text', field_name))

                # Check if field is empty, None, or empty string
                # For numeric fields, 0 is a valid value, so we check for None or empty string only
                if field_value is None or field_value == '':
                    missing_fields.append(field_title)

        format_errors = [e for f in fields for e in validation_errors(f, user.data.get(f.get('field_name', '')))]

        if format_errors:
            st.error("⚠️ Bitte prüfen Sie Ihre Angaben:\n\n" + "\n".join(f"- {m}" for m in format_errors))
        if missing_fields:
            st.error("⚠️ Bitte füllen Sie noch die folgenden Pflichtfelder aus:\n\n" + "\n".join(f"- {m}" for m in missing_fields))
        elif not format_errors and save_questionnaire(user, st.session_state.get('completed_all_clips')):
            st.session_state.page = 'final_question'
            st.rerun()
        elif not format_errors:
            st.error("❌ Ihre Angaben konnten nicht gespeichert werden. Bitte versuchen Sie es erneut.")
