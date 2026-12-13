"""Student opt-in controls and read-only team health panel."""
import streamlit as st

from campus_evolution import catalog, contribute, enabled, version
from campus_quality import TOPICS, priority
from evolution_policy import ACTIONS, diagnose
from evolution_store import Store


def share(number, turn, rating, tr):
    if not enabled() or not rating or st.session_state.get("reviewed_entries"):
        return
    sig = diagnose(turn, rating, catalog().values())
    if not sig:
        return
    # Suppress duplicate signals for a family within this session, including
    # after a UI rerun, rating change or chat reset. Never persist a user ID.
    sent = st.session_state.setdefault("shared_signals", set())
    key = (sig.group, sig.faq, bool(getattr(turn, "route_version", "")))
    if key in sent:
        st.caption(tr("本次会话已分享此类反馈。", "Already shared for this topic in this session."))
        return
    st.caption(tr("可选分享 · 仅统计主题、问题类型、评价与版本，保留 30 天。不会保存对话、身份或用户原文。",
                  "Optional · Share 30-day topic, intent, rating and version counts. No chat text or identity."))
    st.write(tr(*TOPICS[sig.group][:2]) + " · " + tr(*ACTIONS[sig.cause]))
    if st.button(tr("匿名分享这条反馈", "Share anonymous feedback"), key=f"share_signal_{number}"):
        try:
            outcome = contribute(turn, rating)
        except Exception:
            st.warning(tr("共享统计暂不可用，本次评价仍保留在会话内。", "Shared counts unavailable. Local rating kept."))
            return
        if outcome not in ("disabled", "skipped"):
            sent.add(key)
            st.success(tr("已记录，感谢你帮助改进指南。", "Thanks for improving the guide."))
        else:
            st.caption(tr("已跳过，未记录。", "Skipped. No count added."))


def dashboard(tr):
    if not enabled():
        return
    with st.sidebar.expander(tr("共建动态", "Guide improvements")):
        st.caption(tr("只显示至少 3 次的匿名汇总。问法可自动优化，校园事实由团队审核。",
                      "Only groups with 3+ signals appear. Phrasing can adapt. Campus facts need team review."))
        if not st.checkbox(tr("查看近 30 天统计", "Show last 30 days"), key="evolution_stats"):
            return
        try:
            store = Store()
            summary = store.summary()
        except Exception:
            st.caption(tr("暂时无法读取统计。", "Counts unavailable."))
            return
        rows = catalog()
        current = {n: version(r) for n, r in rows.items()}
        active = {i for i, rev, status, *_ in summary["routes"]
                  if current.get(i) == rev and status == "active"}
        st.caption(tr("共享数据库" if store.remote else "当前实例 · 重启后可能清空",
                      "Shared database" if store.remote else "Current instance · may reset on restart"))
        st.write(tr("启用的问法组", "Active families"), len(active),
                 tr("累计回归用例", "Saved probes"), len(summary["cases"]))
        if not summary["groups"]:
            st.caption(tr("暂时没有达到展示门槛的反馈。", "No groups have reached the threshold."))
        for group, cause, n in sorted(summary["groups"], key=lambda x: -priority(x[0], x[2]))[:6]:
            st.text(f"{tr(*TOPICS[group][:2])}  × {n}\n{tr(*ACTIONS[cause])}")
        for i, rev, status, day, reason in summary["routes"]:
            if current.get(i) == rev:
                label = {"active": ("已启用", "Active"), "blocked": ("待核对", "Review"),
                         "rolled_back": ("已回退", "Reverted")}[status]
                st.text(f"FAQ {i} · {tr(*label)} · {day}")
