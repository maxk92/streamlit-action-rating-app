"""
Google Sheets manager for data persistence.
Handles connections and write operations to Google Sheets.
"""
import streamlit as st
import pandas as pd
from datetime import datetime
import gspread
from google.oauth2.service_account import Credentials

# Global connection cache
_gspread_client = None


def get_gspread_client():
    """
    Get or create a cached gspread client directly from secrets.
    This is used for advanced operations like append_row.

    Returns:
        gspread.Client object or None if connection fails
    """
    global _gspread_client

    if _gspread_client is None:
        try:
            # Get credentials from secrets
            credentials_dict = dict(st.secrets["connections"]["gsheets"])

            # Remove non-credential fields
            credentials_dict.pop("spreadsheet", None)

            # Define the required scopes
            scopes = [
                "https://www.googleapis.com/auth/spreadsheets",
                "https://www.googleapis.com/auth/drive"
            ]

            # Create credentials
            credentials = Credentials.from_service_account_info(
                credentials_dict,
                scopes=scopes
            )

            # Create gspread client
            _gspread_client = gspread.authorize(credentials)
            print("[INFO] gspread client created successfully")

        except Exception as e:
            print(f"[ERROR] Failed to create gspread client: {e}")
            import traceback
            traceback.print_exc()
            return None

    return _gspread_client


def append_rating_to_gsheets(rating_data, worksheet="ratings"):
    """
    Append a single rating row to Google Sheets using true append (no overwrite).

    Parameters:
        rating_data: Dictionary with rating information
        worksheet: Name of worksheet to write to (default: "ratings")

    Returns:
        True if successful, False otherwise
    """
    try:
        # Get the gspread client for advanced operations
        gspread_client = get_gspread_client()
        if gspread_client is None:
            print("[WARNING] No gspread client available")
            return False

        # Add timestamp
        rating_data_with_timestamp = rating_data.copy()
        rating_data_with_timestamp['timestamp'] = datetime.now().isoformat()

        # Get spreadsheet URL from secrets
        spreadsheet_url = st.secrets["connections"]["gsheets"]["spreadsheet"]

        # Open the spreadsheet
        spreadsheet = gspread_client.open_by_url(spreadsheet_url)

        # Try to get the worksheet, create if it doesn't exist
        try:
            ws = spreadsheet.worksheet(worksheet)
        except Exception:
            # Worksheet doesn't exist, create it
            ws = spreadsheet.add_worksheet(title=worksheet, rows=1000, cols=26)
            print(f"[INFO] Created new worksheet: {worksheet}")

        # Check if this is the first row (header needed)
        existing_data = ws.get_all_values()

        if len(existing_data) == 0 or (len(existing_data) == 1 and not existing_data[0]):
            # Sheet is empty, write header first
            headers = list(rating_data_with_timestamp.keys())
            values = list(rating_data_with_timestamp.values())

            ws.append_row(headers, value_input_option='RAW')
            ws.append_row(values, value_input_option='USER_ENTERED')
            print(f"[INFO] Created headers and appended first rating to worksheet: {worksheet}")
        else:
            # Sheet has data, check if we need to add new columns
            existing_headers = existing_data[0]
            new_keys = set(rating_data_with_timestamp.keys())
            existing_keys = set(existing_headers)

            # If there are new columns, we need to update headers
            if new_keys != existing_keys:
                all_keys = existing_keys | new_keys
                # Create ordered list of all columns
                all_columns = existing_headers + [k for k in new_keys if k not in existing_keys]

                # Update header row
                ws.update('1:1', [all_columns], value_input_option='RAW')

                # Prepare row with values in correct column order
                row_values = [rating_data_with_timestamp.get(col, '') for col in all_columns]
            else:
                # Use existing column order
                row_values = [rating_data_with_timestamp.get(col, '') for col in existing_headers]

            # Append the new row
            ws.append_row(row_values, value_input_option='USER_ENTERED')
            print(f"[INFO] Rating appended to Google Sheets (worksheet: {worksheet})")

        return True

    except Exception as e:
        print(f"[ERROR] Failed to append rating to Google Sheets: {e}")
        import traceback
        traceback.print_exc()
        return False


def update_row_in_gsheets(user_id, values, worksheet="questionnaire"):
    """
    Write values into the (last) existing row of a user. Missing columns are added to the header.
    Values are written as RAW, so free text starting with "=" is not run as a formula.

    Parameters:
        user_id: User identifier (case-insensitive)
        values: Dictionary of column name -> value
        worksheet: Name of worksheet to write to (default: "questionnaire")

    Returns:
        True if successful, False otherwise
    """
    try:
        client = get_gspread_client()
        if client is None:
            print("[WARNING] No gspread client available")
            return False

        ws = client.open_by_url(st.secrets["connections"]["gsheets"]["spreadsheet"]).worksheet(worksheet)
        data = ws.get_all_values()
        header = data[0] if data else []
        if 'user_id' not in header:
            print(f"[ERROR] No user_id column in worksheet {worksheet}")
            return False

        id_col = header.index('user_id')
        rows = [i for i, row in enumerate(data[1:], start=2) if row[id_col].upper() == user_id.upper()]
        if not rows:
            print(f"[ERROR] No row for user {user_id} in worksheet {worksheet}")
            return False

        new_columns = [key for key in values if key not in header]
        if new_columns:
            header = header + new_columns
            if len(header) > ws.col_count:
                ws.add_cols(len(header) - ws.col_count)

        updates = [{'range': gspread.utils.rowcol_to_a1(1, header.index(key) + 1), 'values': [[key]]} for key in new_columns]
        updates += [{'range': gspread.utils.rowcol_to_a1(rows[-1], header.index(key) + 1), 'values': [[value]]}
                    for key, value in values.items()]
        ws.batch_update(updates, value_input_option='RAW')
        print(f"[INFO] Row of {user_id} updated in Google Sheets (worksheet: {worksheet})")
        return True

    except Exception as e:
        print(f"[ERROR] Failed to update row in Google Sheets: {e}")
        import traceback
        traceback.print_exc()
        return False


def read_ratings_from_gsheets(worksheet="ratings"):
    """
    Read all ratings from Google Sheets.

    Parameters:
        worksheet: Name of worksheet to read from (default: "ratings")

    Returns:
        DataFrame with all ratings, or empty DataFrame if failed
    """
    try:
        client = get_gspread_client()
        if client is None:
            return pd.DataFrame()

        spreadsheet_url = st.secrets["connections"]["gsheets"]["spreadsheet"]
        spreadsheet = client.open_by_url(spreadsheet_url)
        ws = spreadsheet.worksheet(worksheet)
        data = ws.get_all_records()
        df = pd.DataFrame(data)
        print(f"[INFO] Read {len(df)} ratings from Google Sheets")
        return df

    except Exception as e:
        print(f"[ERROR] Failed to read ratings from Google Sheets: {e}")
        return pd.DataFrame()


def get_rated_videos_for_user_from_gsheets(user_id, worksheet="ratings"):
    """
    Get list of video IDs already rated by a specific user from Google Sheets (case-insensitive).

    Parameters:
        user_id: User identifier
        worksheet: Name of worksheet to read from (default: "ratings")

    Returns:
        List of action IDs
    """
    try:
        df = read_ratings_from_gsheets(worksheet=worksheet)

        if df.empty or 'user_id' not in df.columns or 'id' not in df.columns:
            return []

        # Filter by user_id (case-insensitive)
        user_id_lower = user_id.lower()
        df['user_id_lower'] = df['user_id'].astype(str).str.lower()
        user_ratings = df[df['user_id_lower'] == user_id_lower]

        # Get unique action IDs
        rated_ids = user_ratings['id'].unique().tolist()

        return rated_ids

    except Exception as e:
        print(f"[ERROR] Failed to get rated videos from Google Sheets: {e}")
        return []


def append_user_to_gsheets(user_data, worksheet="users"):
    """
    Append a single user row to Google Sheets using true append (no overwrite).

    Parameters:
        user_data: Dictionary with user information
        worksheet: Name of worksheet to write to (default: "users")

    Returns:
        True if successful, False otherwise
    """
    try:
        # Get the gspread client for advanced operations
        gspread_client = get_gspread_client()
        if gspread_client is None:
            print("[WARNING] No gspread client available")
            return False

        # Add timestamp
        user_data_with_timestamp = user_data.copy()
        user_data_with_timestamp['timestamp'] = datetime.now().isoformat()

        # Get spreadsheet URL from secrets
        spreadsheet_url = st.secrets["connections"]["gsheets"]["spreadsheet"]

        # Open the spreadsheet
        spreadsheet = gspread_client.open_by_url(spreadsheet_url)

        # Try to get the worksheet, create if it doesn't exist
        try:
            ws = spreadsheet.worksheet(worksheet)
        except Exception:
            # Worksheet doesn't exist, create it
            ws = spreadsheet.add_worksheet(title=worksheet, rows=1000, cols=26)
            print(f"[INFO] Created new worksheet: {worksheet}")

        # Check if this is the first row (header needed)
        existing_data = ws.get_all_values()

        if len(existing_data) == 0 or (len(existing_data) == 1 and not existing_data[0]):
            # Sheet is empty, write header first
            headers = list(user_data_with_timestamp.keys())
            values = list(user_data_with_timestamp.values())

            ws.append_row(headers, value_input_option='RAW')
            ws.append_row(values, value_input_option='USER_ENTERED')
            print(f"[INFO] Created headers and appended first user to worksheet: {worksheet}")
        else:
            # Sheet has data, check if we need to add new columns
            existing_headers = existing_data[0]
            new_keys = set(user_data_with_timestamp.keys())
            existing_keys = set(existing_headers)

            # If there are new columns, we need to update headers
            if new_keys != existing_keys:
                all_keys = existing_keys | new_keys
                # Create ordered list of all columns
                all_columns = existing_headers + [k for k in new_keys if k not in existing_keys]

                # Update header row
                ws.update('1:1', [all_columns], value_input_option='RAW')

                # Prepare row with values in correct column order
                row_values = [user_data_with_timestamp.get(col, '') for col in all_columns]
            else:
                # Use existing column order
                row_values = [user_data_with_timestamp.get(col, '') for col in existing_headers]

            # Append the new row
            ws.append_row(row_values, value_input_option='USER_ENTERED')
            print(f"[INFO] User data appended to Google Sheets (worksheet: {worksheet})")

        return True

    except Exception as e:
        print(f"[ERROR] Failed to append user to Google Sheets: {e}")
        import traceback
        traceback.print_exc()
        return False


def read_users_from_gsheets(worksheet="users"):
    """
    Read all users from Google Sheets.

    Parameters:
        worksheet: Name of worksheet to read from (default: "users")

    Returns:
        DataFrame with all users, or empty DataFrame if failed
    """
    try:
        client = get_gspread_client()
        if client is None:
            return pd.DataFrame()

        spreadsheet_url = st.secrets["connections"]["gsheets"]["spreadsheet"]
        spreadsheet = client.open_by_url(spreadsheet_url)
        ws = spreadsheet.worksheet(worksheet)
        data = ws.get_all_records()
        df = pd.DataFrame(data)
        print(f"[INFO] Read {len(df)} users from Google Sheets")
        return df

    except Exception as e:
        print(f"[ERROR] Failed to read users from Google Sheets: {e}")
        return pd.DataFrame()


def user_exists_in_gsheets(user_id, worksheet="users"):
    """
    Check if a user exists in Google Sheets (case-insensitive).

    Parameters:
        user_id: User identifier to check
        worksheet: Name of worksheet to read from (default: "users")

    Returns:
        True if user exists, False otherwise
    """
    try:
        df = read_users_from_gsheets(worksheet=worksheet)

        if df.empty or 'user_id' not in df.columns:
            return False

        # Check if user_id exists (case-insensitive)
        user_id_lower = user_id.lower()
        df['user_id_lower'] = df['user_id'].astype(str).str.lower()
        return user_id_lower in df['user_id_lower'].values

    except Exception as e:
        print(f"[ERROR] Failed to check user existence in Google Sheets: {e}")
        return False


def get_all_user_ids_from_gsheets(worksheet="users"):
    """
    Get all user IDs from Google Sheets.

    Parameters:
        worksheet: Name of worksheet to read from (default: "users")

    Returns:
        List of all user IDs
    """
    try:
        df = read_users_from_gsheets(worksheet=worksheet)

        if df.empty or 'user_id' not in df.columns:
            return []

        # Get all unique user IDs
        return df['user_id'].dropna().unique().tolist()

    except Exception as e:
        print(f"[ERROR] Failed to get all user IDs from Google Sheets: {e}")
        return []
