"""
Event metadata (info bar, pitch plot) for a set of clips, from the configured source (local or Google Drive).
Shared by the practice trials and the main rating.
"""
import os
import pandas as pd
import streamlit as st

from utils.gdrive_manager import download_file_to_temp


def _resolve_metadata_path(config):
    """Return the local path of the metadata file (downloaded from Google Drive if configured), or None."""
    metadata_path = config['paths'].get('metadata_path', '')
    if config['paths'].get('metadata_source', 'local') != 'gdrive' or not metadata_path:
        return metadata_path

    try:
        filename = os.path.basename(metadata_path)
        temp_path = download_file_to_temp(st.secrets["gdrive"]["metadata_file_id"], filename)
        if temp_path:
            print(f"[INFO] Metadata downloaded from Google Drive: {filename}")
            return temp_path
        print("[ERROR] Failed to download metadata from Google Drive")
    except Exception as e:
        print(f"[ERROR] Failed to get metadata from Google Drive: {e}")
    return None


def load_metadata(config, event_ids):
    """Return the metadata rows of the given event ids (empty DataFrame if nothing can be loaded)."""
    if not event_ids:
        return pd.DataFrame()

    metadata_path = _resolve_metadata_path(config)
    try:
        if not metadata_path:
            print("[WARNING] No metadata path available, skipping metadata load")
        elif metadata_path.endswith('.duckdb'):
            # Lazy import to avoid binary conflicts on Streamlit Cloud
            import duckdb
            conn = duckdb.connect(metadata_path, read_only=True)
            event_id_str = ', '.join(f"'{event_id}'" for event_id in event_ids)
            df = conn.execute(f"SELECT * FROM events WHERE id IN ({event_id_str})").fetchdf()
            conn.close()
            return df
        elif metadata_path.endswith('.csv'):
            df = pd.read_csv(metadata_path)
            return df[df['id'].isin(event_ids)]
        else:
            print(f"[WARNING] Unsupported metadata file type: {metadata_path}")
    except Exception as e:
        print(f"[WARNING] Failed to load metadata: {e}")
    return pd.DataFrame()
