"""
Video player page - Main rating interface.
Displays videos with customizable rating scales and optional metadata/pitch visualization.
"""
import streamlit as st
import streamlit.components.v1 as components
import os
import pandas as pd
import random
import base64
from io import BytesIO

from utils.config_loader import load_rating_scales
from utils.data_persistence import save_rating, get_rated_videos_for_user
from utils.video_rating_display import display_video_rating_interface
from utils.gdrive_manager import get_all_video_filenames, get_video_path, download_file_to_temp

def stratified_sample_videos(videos_to_rate, df_metadata, number_of_videos, strat_config):
    """
    Perform hierarchical stratified sampling of videos based on metadata variables.

    Priority-based approach: First variable has highest priority in ensuring balance,
    then within each first-level stratum, second variable is applied, and so on.

    Args:
        videos_to_rate: List of video filenames (e.g., ['event_001.mp4', ...])
        df_metadata: DataFrame with metadata including 'id' column matching video IDs
        number_of_videos: Target number of videos to select (None = all available)
        strat_config: List of stratification configs, each with 'variable', 'levels', 'proportions'

    Returns:
        List of selected video filenames (shuffled)
    """
    # If no stratification config or empty, use simple random sampling
    if not strat_config or len(strat_config) == 0:
        if number_of_videos and number_of_videos < len(videos_to_rate):
            selected = random.sample(videos_to_rate, number_of_videos)
            random.shuffle(selected)
            return selected
        else:
            random.shuffle(videos_to_rate)
            return videos_to_rate

    # Get event IDs from video filenames
    event_ids = [v.replace('.mp4', '') for v in videos_to_rate]

    # Filter metadata to only available videos
    df = df_metadata[df_metadata['id'].isin(event_ids)].copy()

    if df.empty:
        print("[WARNING] No metadata found for available videos")
        return videos_to_rate

    # Determine target count
    target = number_of_videos if number_of_videos else len(df)
    target = min(target, len(df))  # Cap at available

    # Apply hierarchical stratification
    selected_ids = _stratified_sample_recursive(df, strat_config, target, 0)

    # Convert back to video filenames
    selected_videos = [vid_id + '.mp4' for vid_id in selected_ids]

    # Shuffle to randomize presentation order within strata
    random.shuffle(selected_videos)

    return selected_videos


def _stratified_sample_recursive(df, strat_config, target_count, level):
    """
    Recursively apply stratification by each variable in hierarchy.

    Args:
        df: DataFrame of available videos at this level
        strat_config: Full stratification configuration
        target_count: Number of videos to select at this level
        level: Current stratification level (0-indexed)

    Returns:
        List of selected video IDs
    """
    # Base case: no more stratification levels
    if level >= len(strat_config):
        # Sample randomly from remaining videos
        if target_count and target_count < len(df):
            sampled = df.sample(n=target_count, replace=False)
            return sampled['id'].tolist()
        else:
            return df['id'].tolist()

    # Get current stratification variable configuration
    var_config = strat_config[level]
    variable = var_config.get('variable')
    levels_list = var_config.get('levels', [])
    proportions = var_config.get('proportions', [])

    # Validate configuration
    if not variable or not levels_list or not proportions:
        print(f"[WARNING] Invalid stratification config at level {level}: {var_config}")
        return df['id'].tolist()[:target_count] if target_count else df['id'].tolist()

    if len(levels_list) != len(proportions):
        print(f"[WARNING] Levels and proportions length mismatch for '{variable}'")
        return df['id'].tolist()[:target_count] if target_count else df['id'].tolist()

    if abs(sum(proportions) - 1.0) > 0.01:
        print(f"[WARNING] Proportions for '{variable}' don't sum to 1.0: {sum(proportions)}")

    # Check if variable exists in metadata
    if variable not in df.columns:
        print(f"[WARNING] Variable '{variable}' not found in metadata. Skipping stratification.")
        return df['id'].tolist()[:target_count] if target_count else df['id'].tolist()

    # Filter to only specified levels
    df_filtered = df[df[variable].isin(levels_list)]

    if len(df_filtered) == 0:
        print(f"[WARNING] No videos found for '{variable}' with levels {levels_list}")
        # Fallback: return from unfiltered
        return df['id'].tolist()[:target_count] if target_count else df['id'].tolist()

    # Calculate target counts per level and sample
    selected_ids = []

    for i, level_value in enumerate(levels_list):
        level_df = df_filtered[df_filtered[variable] == level_value]

        if len(level_df) == 0:
            print(f"[INFO] No videos for {variable}={level_value}, skipping")
            continue

        # Calculate target count for this level based on proportion
        level_target = int(round(target_count * proportions[i])) if target_count else None

        # If too few videos available, take all
        if level_target and len(level_df) < level_target:
            print(f"[INFO] {variable}={level_value}: requested {level_target}, only {len(level_df)} available. Taking all.")
            level_target = len(level_df)

        # Recursively stratify by next variable within this stratum
        level_selected = _stratified_sample_recursive(level_df, strat_config, level_target, level + 1)
        selected_ids.extend(level_selected)

    return selected_ids

def display_video_with_mode(video_file_path, playback_mode='loop'):
    """
    Display video with specified playback mode.
    Handles both local and Google Drive video sources.

    Parameters:
    - video_file_path: Path to the video file (local or from Google Drive cache)
    - playback_mode: 'loop' or 'once'
        - 'loop': Autoplay, loop enabled, controls visible
        - 'once': Autoplay, no loop, no controls (plays once only)
    """
    # For Google Drive videos, video_file_path will be a temp path that already exists
    # For local videos, check if file exists
    if not os.path.exists(video_file_path):
        st.error(f"Videodatei nicht gefunden: {video_file_path}")
        return

    if playback_mode == 'loop':
        # Loop mode: autoplay with controls and looping
        st.video(video_file_path, autoplay=True, loop=True)

    elif playback_mode == 'once':
        # Once mode: autoplay without controls, no loop, plays once only
        # Read video file and encode as base64
        with open(video_file_path, 'rb') as f:
            video_bytes = f.read()
        video_base64 = base64.b64encode(video_bytes).decode()

        # Create HTML5 video player without controls
        # Use object-fit: contain to ensure video is never cropped
        video_html = f"""
        <div style="width: 100%; height: 100vh; display: flex; align-items: center; justify-content: center;">
            <video
                autoplay
                muted
                style="max-width: 100%; max-height: 100%; width: auto; height: auto; object-fit: contain;"
                onended="this.pause();"
            >
                <source src="data:video/mp4;base64,{video_base64}" type="video/mp4">
                Ihr Browser unterstützt die Videowiedergabe nicht.
            </video>
        </div>
        <style>
            video::-webkit-media-controls {{
                display: none !important;
            }}
            video::-webkit-media-controls-enclosure {{
                display: none !important;
            }}
        </style>
        """
        config = st.session_state.get('config', {}) or {}
        height = config.get('settings', {}).get('video_player_height', 600)
        components.html(video_html, height=height)

    else:
        # Fallback to default
        st.video(video_file_path)

def show():
    """Display the video player screen."""
    user = st.session_state.user
    config = st.session_state.config

    if not config:
        st.error("Die Konfiguration wurde nicht geladen. Bitte starten Sie die Anwendung neu.")
        return

    # Initialize video player state
    if 'video_initialized' not in st.session_state:
        initialize_video_player(config)

    # No clips found at all (e.g. network error). This must not look like a finished
    # session, because the debriefing reveals the aim and ends the participation.
    if st.session_state.get('video_load_failed', False):
        st.error("⚠️ Die Videos konnten nicht geladen werden. Bitte versuchen Sie es erneut oder wenden Sie sich an die Studienleitung.")
        if st.button("Erneut versuchen", type="primary"):
            del st.session_state['video_initialized']
            st.rerun()
        return

    # Check if there are videos to rate
    if not st.session_state.get('videos_to_rate'):
        go_to_debriefing(completed=True)
        return

    # Load current video
    current_video_index = st.session_state.get('current_video_index', 0)
    videos = st.session_state.videos_to_rate

    if current_video_index >= len(videos):
        go_to_debriefing(completed=True)
        return

    current_video = videos[current_video_index]
    action_id = os.path.splitext(current_video)[0]

    # Branch on display mode
    display_mode = config.get('settings', {}).get('display_mode', 'combined')

    if display_mode == 'separate':
        if 'current_screen' not in st.session_state:
            st.session_state.current_screen = 'video'

        if st.session_state.current_screen == 'video':
            display_video_screen(action_id, current_video, config)
        else:
            display_rating_screen(action_id, current_video, config)
    else:
        display_rating_interface(action_id, current_video, config)

def initialize_video_player(config):
    """Initialize video player state - load videos, metadata, and rating scales."""
    user = st.session_state.user

    # Load rating scales (now returns dict with scales, groups, and requirements)
    rating_data = load_rating_scales(config)
    st.session_state.rating_scales = rating_data['scales']
    st.session_state.rating_groups = rating_data['groups']
    st.session_state.group_requirements = rating_data['group_requirements']

    # Track which scales are required individually (not in a group)
    st.session_state.required_scales = [
        scale.get('title') for scale in st.session_state.rating_scales
        if scale.get('required_to_proceed', True) and not scale.get('group')
    ]

    # Get configuration
    metadata_path = config['paths'].get('metadata_path', '')
    metadata_source = config['paths'].get('metadata_source', 'local')
    video_source = config['paths'].get('video_source', 'local')
    min_ratings_per_video = config['settings']['min_ratings_per_video']

    # Download metadata from Google Drive if configured
    if metadata_source == 'gdrive' and metadata_path:
        try:
            filename = os.path.basename(metadata_path)
            file_id = st.secrets["gdrive"]["metadata_file_id"]
            temp_path = download_file_to_temp(file_id, filename)
            if temp_path:
                metadata_path = temp_path
                print(f"[INFO] Metadata downloaded from Google Drive: {filename}")
            else:
                print("[ERROR] Failed to download metadata from Google Drive")
                metadata_path = None
        except Exception as e:
            print(f"[ERROR] Failed to get metadata from Google Drive: {e}")
            metadata_path = None

    # Get all video files based on source
    if video_source == 'gdrive':
        # Get videos from Google Drive
        try:
            folder_id = st.secrets["gdrive"]["video_folder_id"]
            all_videos = get_all_video_filenames(folder_id)
            print(f"[INFO] Loaded {len(all_videos)} videos from Google Drive")
            # Store folder_id for later use
            st.session_state.gdrive_folder_id = folder_id
            st.session_state.video_source = 'gdrive'
        except Exception as e:
            st.error(f"Die Videos konnten nicht geladen werden: {e}")
            print(f"[ERROR] Google Drive error: {e}")
            all_videos = []
    else:
        # Get videos from local filesystem
        video_path = config['paths']['video_path']
        try:
            all_videos = [f for f in os.listdir(video_path) if f.lower().endswith('.mp4')]
            st.session_state.video_path = video_path
            st.session_state.video_source = 'local'
        except FileNotFoundError:
            st.error(f"Videoordner nicht gefunden: {video_path}")
            all_videos = []

    st.session_state.video_load_failed = not all_videos

    # Filter out videos already rated by this user
    videos_rated_by_user = get_rated_videos_for_user(user.user_id)
    unrated_videos = [v for v in all_videos if v.replace('.mp4', '') not in videos_rated_by_user]

    # Count total ratings per video and filter out fully-rated videos
    try:
        rated_files = os.listdir('user_ratings')
        rated_ids = [f.split('_')[1].replace('.json', '') for f in rated_files if f.endswith('.json')]
        rating_counts = pd.Series(rated_ids).value_counts()
        videos_fully_rated = rating_counts[rating_counts >= min_ratings_per_video].index.tolist()
        videos_to_rate = [v for v in unrated_videos if v.replace('.mp4', '') not in videos_fully_rated]
    except Exception as e:
        print(f"[WARNING] Error filtering fully-rated videos: {e}")
        videos_to_rate = unrated_videos

    # Load metadata FIRST (before sampling) to enable stratification
    df_metadata = pd.DataFrame()
    try:
        if videos_to_rate:
            # Get event IDs from video filenames
            event_ids = [v.replace('.mp4', '') for v in videos_to_rate]

            # Detect file type and load metadata accordingly
            if not metadata_path:
                print("[WARNING] No metadata path available, skipping metadata load")
            elif metadata_path.endswith('.duckdb'):
                # Load from DuckDB (lazy import to avoid binary conflicts on Streamlit Cloud)
                import duckdb
                conn = duckdb.connect(metadata_path, read_only=True)
                event_id_str = ', '.join(f"'{event_id}'" for event_id in event_ids)
                query = f"SELECT * FROM events WHERE id IN ({event_id_str})"
                df_metadata = conn.execute(query).fetchdf()
                conn.close()
            elif metadata_path.endswith('.csv'):
                # Load from CSV
                df_full = pd.read_csv(metadata_path)
                df_metadata = df_full[df_full['id'].isin(event_ids)]
            else:
                print(f"[WARNING] Unsupported metadata file type: {metadata_path}")
                df_metadata = pd.DataFrame()
    except Exception as e:
        print(f"[WARNING] Failed to load metadata: {e}")
        df_metadata = pd.DataFrame()

    # Apply stratified sampling or simple random sampling
    number_of_videos = config['settings'].get('number_of_videos', None)
    strat_config = config['settings'].get('variables_for_stratification', [])

    if strat_config and len(strat_config) > 0:
        # Use stratified sampling
        print(f"[INFO] Applying stratified sampling with {len(strat_config)} variable(s)")
        videos_to_rate = stratified_sample_videos(
            videos_to_rate,
            df_metadata,
            number_of_videos,
            strat_config
        )
    else:
        # Use simple random sampling
        if number_of_videos and number_of_videos < len(videos_to_rate):
            videos_to_rate = random.sample(videos_to_rate, number_of_videos)
        random.shuffle(videos_to_rate)

    # Store in session state
    st.session_state.videos_to_rate = videos_to_rate
    st.session_state.current_video_index = 0
    # Note: video_path or gdrive_folder_id already set above based on video_source

    # Filter metadata to only selected videos
    if not df_metadata.empty:
        selected_event_ids = [v.replace('.mp4', '') for v in videos_to_rate]
        df_metadata = df_metadata[df_metadata['id'].isin(selected_event_ids)]

    st.session_state.metadata = df_metadata
    st.session_state.video_initialized = True

def _resolve_video_path(video_filename):
    """
    Resolve the video directory path and normalized filename based on video source.

    Returns:
        (video_path, video_filename) tuple, or (None, None) if the video cannot be loaded.
        For Google Drive sources, shows an error + skip button and returns (None, None).
    """
    video_source = st.session_state.get('video_source', 'local')

    if video_source == 'gdrive':
        folder_id = st.session_state.gdrive_folder_id
        video_file_path = get_video_path(video_filename, folder_id)

        if not video_file_path:
            st.error(f"⚠️ Das Video konnte nicht geladen werden: {video_filename}")
            st.warning("Das Video konnte wegen eines Netzwerkfehlers nicht geladen werden. Sie können es überspringen und fortfahren.")
            col1, col2, col3 = st.columns([1, 1, 1])
            with col2:
                if st.button("Zum nächsten Video", use_container_width=True, type="primary"):
                    st.session_state.current_video_index = st.session_state.get('current_video_index', 0) + 1
                    st.session_state.current_screen = 'video'
                    st.rerun()
            return None, None

        return os.path.dirname(video_file_path), os.path.basename(video_file_path)

    else:
        return st.session_state.video_path, video_filename


def display_video_screen(action_id, video_filename, config):
    """Show the video-only screen in separate display mode."""
    metadata = st.session_state.metadata
    current_index = st.session_state.get('current_video_index', 0)
    total = len(st.session_state.videos_to_rate)

    st.info(f"**Video {current_index + 1} von {total}**: Bitte sehen Sie sich den Clip aufmerksam an.")

    video_path, resolved_filename = _resolve_video_path(video_filename)
    if video_path is None:
        return

    display_video_rating_interface(
        video_filename=resolved_filename,
        video_path=video_path,
        config=config,
        rating_scales=[],
        key_prefix="scale_",
        action_id=action_id,
        metadata=metadata,
        display_video_func=display_video_with_mode,
        display_mode='video_only'
    )

    st.markdown("---")
    col1, col2, col3 = st.columns([1, 1, 1])
    with col1:
        end_participation_button()
    with col3:
        if st.button("Weiter zur Bewertung ▶️", use_container_width=True, type="primary"):
            st.session_state.current_screen = 'rating'
            st.rerun()


def display_rating_screen(action_id, video_filename, config):
    """Show the rating-only screen in separate display mode."""
    rating_scales = st.session_state.rating_scales
    current_index = st.session_state.get('current_video_index', 0)
    total = len(st.session_state.videos_to_rate)
    user = st.session_state.user

    st.info(f"**Bewertung {current_index + 1} von {total}**")

    scale_values = display_video_rating_interface(
        video_filename=video_filename,
        video_path="",  # not used in rating_only mode
        config=config,
        rating_scales=rating_scales,
        key_prefix="scale_",
        action_id=action_id,
        metadata=None,
        display_video_func=display_video_with_mode,
        display_mode='rating_only'
    )

    # "Action not recognized" acts as an immediate submit
    if scale_values.get('_action_not_recognized', False):
        if save_rating(user.user_id, action_id, scale_values):
            st.session_state.current_video_index += 1
            st.session_state.current_screen = 'video'
            st.session_state.confirm_back = False
            st.rerun()
        else:
            st.error("❌ Die Bewertung konnte nicht gespeichert werden. Bitte versuchen Sie es erneut.")
        return

    st.markdown("---")
    col1, col2, col3 = st.columns([1, 1, 1])

    with col1:
        if st.button("◀️ Zurück zum Video", use_container_width=True):
            st.session_state.current_screen = 'video'
            st.rerun()

    with col3:
        if st.button("Bewertung abgeben ▶️", use_container_width=True, type="primary"):
            validation_errors = _validate_ratings(scale_values)

            if validation_errors:
                st.error("⚠️ Bitte vervollständigen Sie Ihre Bewertung:")
                for error in validation_errors:
                    st.warning(error)
                st.stop()

            if save_rating(user.user_id, action_id, scale_values):
                st.success("✅ Bewertung gespeichert!")
                st.session_state.current_video_index += 1
                st.session_state.current_screen = 'video'
                st.session_state.confirm_back = False
                st.rerun()
            else:
                st.error("❌ Die Bewertung konnte nicht gespeichert werden. Bitte versuchen Sie es erneut.")


def display_rating_interface(action_id, video_filename, config):
    """Display the main rating interface with video and scales (combined mode)."""
    user = st.session_state.user
    metadata = st.session_state.metadata
    rating_scales = st.session_state.rating_scales

    video_path, video_filename = _resolve_video_path(video_filename)
    if video_path is None:
        return {}

    # Use shared display function
    scale_values = display_video_rating_interface(
        video_filename=video_filename,
        video_path=video_path,
        config=config,
        rating_scales=rating_scales,
        key_prefix="scale_",
        action_id=action_id,
        metadata=metadata,
        header_content=None,  # No header for main videoplayer
        display_video_func=display_video_with_mode
    )

    # "Action not recognized" acts as an immediate submit — save and advance
    # without requiring a separate Submit button click (which would reset the flag).
    if scale_values.get('_action_not_recognized', False):
        if save_rating(user.user_id, action_id, scale_values):
            st.session_state.current_video_index += 1
            st.session_state.confirm_back = False
            st.rerun()
        else:
            st.error("❌ Die Bewertung konnte nicht gespeichert werden. Bitte versuchen Sie es erneut.")
        return

    st.markdown("---")

    # Navigation and submission buttons
    col1, col2, col3 = st.columns([1, 1, 1])

    with col1:
        end_participation_button()

    with col3:
        if st.button("Bewertung abgeben ▶️", use_container_width=True, type="primary"):
            # Validate ratings
            validation_errors = _validate_ratings(scale_values)

            if validation_errors:
                st.error("⚠️ Bitte vervollständigen Sie Ihre Bewertung:")
                for error in validation_errors:
                    st.warning(error)
                st.stop()

            # Save rating
            if save_rating(user.user_id, action_id, scale_values):
                st.success("✅ Bewertung gespeichert!")

                # Move to next video
                st.session_state.current_video_index += 1
                st.session_state.confirm_back = False

                # Clear scale values for next video
                st.rerun()
            else:
                st.error("❌ Die Bewertung konnte nicht gespeichert werden. Bitte versuchen Sie es erneut.")

def _validate_ratings(scale_values):
    """
    Validate that all required ratings are provided.
    Checks both individual required scales and group requirements.

    Returns:
        List of error messages (empty if validation passes)
    """
    errors = []

    # If action not recognized, skip validation
    action_not_recognized = scale_values.get('_action_not_recognized', False)
    if action_not_recognized:
        return errors

    # Check individually required scales (not in groups)
    required_scales = st.session_state.get('required_scales', [])
    missing_scales = [
        title for title in required_scales
        if scale_values.get(title) is None or scale_values.get(title) == ''
    ]

    if missing_scales:
        errors.append(f"Es fehlt noch: {', '.join(missing_scales)}")

    # Check group requirements
    group_requirements = st.session_state.get('group_requirements', {})
    rating_scales = st.session_state.get('rating_scales', [])

    for group_id, group_info in group_requirements.items():
        required_count = group_info['number_of_ratings']
        error_msg = group_info.get('error_msg', '')
        group_title = group_info.get('title', group_id)

        # Find all scales in this group
        group_scales = [
            scale for scale in rating_scales
            if scale.get('group') == group_id
        ]

        # Count how many scales in this group have been changed
        changed_count = 0
        for scale in group_scales:
            title = scale.get('title')
            value = scale_values.get(title)

            # Check if value exists and is not empty
            if value is None or value == '':
                continue

            # For sliders, check if value has been changed from initial position
            if scale.get('type') == 'slider':
                initial_state = scale.get('initial_state', 'low')
                slider_min = scale.get('slider_min', 0)
                slider_max = scale.get('slider_max', 100)

                # Calculate initial value based on initial_state
                if initial_state == 'low':
                    initial_value = slider_min
                elif initial_state == 'high':
                    initial_value = slider_max
                else:  # center
                    initial_value = (slider_min + slider_max) / 2

                # Count as changed if value is different from initial
                if value != initial_value:
                    changed_count += 1
            else:
                # For discrete and text types, any non-empty value counts as changed
                changed_count += 1

        if changed_count < required_count:
            # Use custom error message if provided, otherwise use default
            if error_msg:
                errors.append(error_msg)
            else:
                errors.append(
                    f"Gruppe „{group_title}“: Bitte bewerten Sie mindestens {required_count} Skalen "
                    f"(aktuell {changed_count}/{required_count})"
                )

    return errors

def go_to_debriefing(completed):
    """Leave the rating for the debriefing page. There is no way back to the rating."""
    st.session_state.completed_all_clips = completed
    st.session_state.page = 'debriefing'
    st.rerun()


def end_participation_button():
    """Button to stop early (two clicks), so that people who stop are debriefed too."""
    if st.button("Teilnahme beenden", use_container_width=True):
        if st.session_state.get('confirm_back', False):
            go_to_debriefing(completed=False)
        else:
            st.session_state.confirm_back = True
            st.warning(
                "⚠️ Möchten Sie die Teilnahme endgültig beenden? Sie können danach keine weiteren Clips bewerten. "
                "Klicken Sie zur Bestätigung erneut.\n\n"
                "Wenn Sie nur eine Pause machen möchten, schließen Sie einfach das Fenster und melden Sie sich später "
                f"mit Ihrer Teilnahme-ID **{st.session_state.user.user_id}** wieder an."
            )
