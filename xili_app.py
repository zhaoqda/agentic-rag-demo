"""Streamlit entry point for the Xili campus guide."""

from pathlib import Path
from runpy import run_path

run_path(str(Path(__file__).with_name("app.py")), init_globals={"CAMPUS_GUIDE": True})
