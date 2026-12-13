"""Streamlit entry point for the Xili campus guide."""

from importlib import import_module, reload
from pathlib import Path
from runpy import run_path

# Streamlit may keep old imports when the repository updates in place.
# Reload dependencies before their consumers, only on a version mismatch.
for name in ("retrieval", "campus_knowledge", "campus_faq", "campus_vocabulary", "campus_ranking",
             "campus_sources", "campus_policy", "web_search", "claim_checks", "grounding", "answer_checks", "rag_core", "campus_precision",
             "campus_quality", "maintenance", "campus_cards", "campus_answer_view", "campus_quick", "campus_plan", "campus_personal",
             "campus_live", "campus_notices", "campus_tools_ui"):
    module = import_module(name)
    stamp = Path(module.__file__).stat().st_mtime_ns
    if getattr(module, "XILI_RELEASE", 0) < 3 or getattr(module, "_xili_stamp", stamp) != stamp:
        reload(module)
    module._xili_stamp = stamp

import model_services
if not hasattr(model_services.ModelSession, "turn_sender"):
    reload(model_services)
import campus_review_ui
if getattr(campus_review_ui, "SOURCE_VIEW_VERSION", 1) < 4:
    reload(campus_review_ui)

run_path(str(Path(__file__).with_name("app.py")), init_globals={"CAMPUS_GUIDE": True})
