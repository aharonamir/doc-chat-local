#!/usr/bin/env python
"""Run the Streamlit UI."""

import subprocess
import sys

if __name__ == "__main__":
    subprocess.run([
        sys.executable, "-m", "streamlit", "run",
        "app/ui/main.py",
        "--server.port", "8501",
    ])
