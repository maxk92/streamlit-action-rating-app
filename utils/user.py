"""
User class for storing demographic and experience data.
"""
import random
import string

class User:
    """
    Stores demographic and experience data for a user/rater.
    User ID is randomly generated as 4 letters + 2 digits (e.g., ABCD12).
    """
    def __init__(self):
        self.user_id = ''
        self.data = {}  # Stores all questionnaire field responses

    def generate_random_user_id(self, existing_user_ids=None):
        """
        Generate a random user ID: 4 uppercase letters + 2 digits (e.g., ABCD12).
        Ensures the generated ID doesn't already exist in the system.

        Parameters:
        - existing_user_ids: List of existing user IDs to avoid duplicates

        Returns:
        - Generated user ID string
        """
        if existing_user_ids is None:
            existing_user_ids = []

        max_attempts = 1000  # Prevent infinite loop
        attempts = 0

        while attempts < max_attempts:
            # Generate 4 random uppercase letters
            letters = ''.join(random.choices(string.ascii_uppercase, k=4))
            # Generate 2 random digits
            digits = ''.join(random.choices(string.digits, k=2))
            # Combine
            new_id = letters + digits

            # Check if ID already exists
            if new_id not in existing_user_ids:
                self.user_id = new_id
                return new_id

            attempts += 1

        # Fallback if somehow we can't generate a unique ID (very unlikely)
        raise Exception("Failed to generate unique user ID after 1000 attempts")

    def set_field_value(self, field_name, value):
        """Set the value for a specific field."""
        self.data[field_name] = value

    def to_dict(self):
        """Convert user data to dictionary for JSON export."""
        from datetime import datetime
        import streamlit as st

        user_dict = {
            'user_id': self.user_id,
            'saved_at': datetime.now().isoformat(timespec='seconds'),
            **self.data
        }

        # Add consent information if available in session state
        if st.session_state.get('consent_given', False):
            user_dict['consent_given'] = True
            user_dict['consent_timestamp'] = st.session_state.get('consent_timestamp', '')

        return user_dict
