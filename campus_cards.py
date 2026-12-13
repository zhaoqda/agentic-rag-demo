"""Shared, escaped presentation primitives for bilingual guide panels."""

from html import escape


def card(label, headline, detail="", tone=""):
    import streamlit as st
    st.html(
        f'<div class="xi-card {tone}"><small>{escape(label)}</small>'
        f"<strong>{escape(headline)}</strong><div>{escape(detail)}</div></div>"
    )


def lines(rows):
    import streamlit as st
    html = "".join(
        f'<div class="xi-line {"current" if current else ""}">'
        f"<span>{escape(left)}</span><b>{escape(right)}</b></div>"
        for left, right, current in rows
    )
    st.html(f'<div class="xi-lines">{html}</div>')


def note(text):
    import streamlit as st
    st.html(f'<div class="xi-note">{escape(text)}</div>')


def switch(label, items, key, default=0):
    import streamlit as st
    return st.segmented_control(
        label,
        range(len(items)),
        format_func=items.__getitem__,
        default=default,
        required=True,
        key=key,
        width="stretch",
        label_visibility="collapsed",
    )


def sources(entries, keys, tr):
    import streamlit as st
    from campus_knowledge import campus_source_details
    from campus_quick import excerpt

    for key in dict.fromkeys(keys):
        if key not in entries:
            continue
        text = entries[key]
        title, origin, date = campus_source_details(text)
        with st.expander(tr("查看来源", "Source") + "  ·  " + (title.partition(" ")[2] or title)):
            st.caption(" · ".join(x for x in (key, date, origin) if x))
            st.text(excerpt(text))
            if "REV-" in text or " | " in text:
                st.text(text.partition("caveats")[2] or text)


XILI_RELEASE = 3
