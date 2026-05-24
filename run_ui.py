#!/usr/bin/env python3
"""Launcher for the Postman → MCP Generator Streamlit UI."""

import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
app_path = root / "generator" / "app.py"

if __name__ == "__main__":
    sys.exit(
        subprocess.call(
            [sys.executable, "-m", "streamlit", "run", str(app_path)],
            cwd=str(root),
        )
    )
