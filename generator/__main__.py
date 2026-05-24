"""Allow `python -m generator` to launch the Streamlit UI."""
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
app_path = root / "app.py"

sys.exit(
    subprocess.call(
        [sys.executable, "-m", "streamlit", "run", str(app_path)],
        cwd=str(root.parent),
    )
)
