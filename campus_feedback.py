"""Private by default. Sharing aggregate signals requires a separate click."""
import json
import re

LABELS = {
    "useful": ("有帮助", "Helpful"),
    "wrong": ("事实有误", "Incorrect"),
    "stale": ("信息过期", "Outdated"),
    "missing": ("回答不完整", "Incomplete"),
}


def feedback_rows(turns, ratings, include_text=False):
    for number, turn in enumerate(turns, 1):
        rating = ratings.get(number)
        if (turn.result.status != "answered" and turn.result.reason_code != "matched_guide_note") or rating not in LABELS:
            continue
        row = {"turn": number, "feedback": rating, "model": turn.model,
               "seconds": turn.elapsed_seconds,
               "cited_ids": sorted({loc for s in turn.result.sources for loc in s.locations
                                    if re.fullmatch(r"[A-Z]{2,5}-(?:[A-Z]+-)?[0-9]+", loc)})}
        if include_text:
            row.update(question=turn.question, answer=turn.result.answer)
        yield row


def render_feedback(number, tr, turn=None):
    import streamlit as st
    key = f"rating_{number}"
    ratings = st.session_state.setdefault("campus_ratings", {})

    def save():
        choice = st.session_state[key]
        if choice in LABELS:
            ratings[number] = choice
        else:
            ratings.pop(number, None)

    with st.expander(tr("评价这条回答", "Rate this answer")):
        options = [None, *LABELS]
        st.selectbox(tr("评价", "Feedback"), options, key=key,
                     index=options.index(ratings.get(number)), on_change=save,
                     format_func=lambda k: tr(*LABELS[k]) if k else tr("未评价", "Not rated"))
        st.caption(tr("默认只在本次会话保存。", "Private to this session by default."))
        if turn:
            from evolution_ui import share
            share(number, turn, ratings.get(number), tr)


def render_export(turns, ratings, tr):
    import streamlit as st
    if not ratings:
        return
    include = st.checkbox(tr("导出时包含原始问答（可能含个人信息，分享前请脱敏）",
                             "Include chat text (may be private, redact before sharing)"),
                          key="rating_include_text", value=False)
    rows = list(feedback_rows(turns, ratings, include))
    st.download_button(tr("导出本次评价", "Export feedback"), json.dumps(rows, ensure_ascii=False, indent=2),
                       "campus-feedback.json", "application/json")
