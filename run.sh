#!/bin/bash
# Run the Streamlit app with the project's uv environment (.venv, Python 3.11, from uv.lock).
# uv creates or updates .venv as needed.
cd "$(dirname "$0")" || exit 1

echo "Starting rating app..."
exec uv run streamlit run app.py "$@"
