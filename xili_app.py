"""Streamlit entry point for the Xili campus guide."""

from importlib import reload
from pathlib import Path
from runpy import run_path

import campus_sources
import campus_review_ui

# A running Streamlit worker can retain older imports across a Git deployment.
# Refresh only the outdated modules, once, in dependency order.
for module in (campus_sources, campus_review_ui):
    if getattr(module, "SOURCE_VIEW_VERSION", 1) < 2:
        reload(module)

run_path(str(Path(__file__).with_name("app.py")), init_globals={"CAMPUS_GUIDE": True})
