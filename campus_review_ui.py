"""Bilingual controls for source checks and private review."""
import streamlit as st

from campus_feedback import LABELS, render_export
from campus_sources import KINDS, digest, review_id
from maintenance import evidence_for, investigate, queue, reviewed_html
from rag_core import retrieve_document, source_fingerprints
from web_search import search_web


SOURCE_VIEW_VERSION = 4


def compare(checks, english, tr):
    for check in checks:
        st.markdown(f"**{check.field if english else check.zh}**")
        for row in check.rows:
            st.text(f'{KINDS[row["kind"]][english]} · {row["value"]}')
            st.caption(f'{row["file"]} · {tr("核对", "Checked")} {row["checked"]} · {row["source"]}')
        if len(check.rows) == 1:
            st.caption(tr("仅有一份来源，无法交叉核对。", "One source only. No independent comparison available."))
        elif check.conflict:
            from campus_policy import priority
            tier, value = priority(check)
            if tier in {"official", "guide"}:
                st.info(tr(f"校方口径为 {value}。其他记录有差异，临时调整请看最新通知。",
                           f"Campus guidance lists {value}. Other records differ. Check for temporary changes."))
            else:
                st.warning(tr("记录有差异，暂不能确定现行规定。", "Records differ. The current rule is unclear."))
        else:
            st.success(tr("记录一致。", "The records agree."))


def review_panel(conversation, checks, tr, english, service, session, web, can_draft):
    state = st.session_state
    updates = state.reviewed_entries
    closed = state.setdefault("closed_reviews", set())
    reviewed = closed.union(updates)
    ratings = state.get("campus_ratings", {})
    tasks = [task for task in queue(conversation.turns, checks, reviewed, english, ratings)
             if review_id(task.key) not in conversation.document.text]
    order = digest(str([(task.key, task.count) for task in tasks]))
    with st.sidebar.expander(tr("知识库维护", "Knowledge maintenance") + f" ({len(tasks)})"):
        st.caption(tr("仅当前会话。审核通过后可立即检索，下载后由团队发布。",
                      "Private to this session. Approved notes are searchable here. Download for team review and publication."))
        from campus_quality import report_ui
        report_ui(tasks,tr,english)
        render_export(conversation.turns, ratings, tr)
        if updates:
            st.download_button(tr("导出已审核条目", "Download reviewed entries"),
                               "\n".join(updates.values()), "reviewed.html", "text/html")
            if state.get("review_test"):
                st.caption(state.review_test)
        if not tasks:
            st.write(tr("暂无待审核项目。", "No open reviews."))
            return
        by_key = {t.key: t for t in tasks}
        def label(key):
            task = by_key[key]
            kind = tr("冲突", "Conflict") if task.check else tr("缺口", "Gap")
            if task.feedback:
                kind = tr(*LABELS[task.feedback])
            return f"{kind} · {task.count} × {task.title}"
        key = st.selectbox(tr("按主题权重与提问次数排序", "Ranked by topic weight and frequency"),
                           list(by_key), format_func=label, key="review_task_" + order)
        task = by_key[key]
        sources = evidence_for(task, conversation.document)
        lang_key = key + ("_en" if english else "_zh")
        if task.check:
            compare([task.check], english, tr)
        else:
            st.text(task.title)
            st.caption(tr("先检查已收录的资料，必要时用公开关键词搜索。", "Check local matches first. Search with public keywords if needed."))
        query = ""
        if web:
            query = st.text_input(tr("可选的公开检索词", "Optional public search terms"),
                                  key="public_" + key, max_chars=200,
                                  help=tr("生成建议时，Agent 可将这些词交给 Tavily 搜一次。留空只查本地。",
                                          "The agent may send these terms to Tavily once. Leave blank for local sources only.")).strip()
            for src in state.get("web_" + key, []):
                st.text(src.url)
                st.text(src.text)
        for src in sources:
            if src.url or not task.check:
                st.text(src.url or src.label)
                st.text(src.text)
        if not can_draft:
            st.caption(tr("发送一次问题并允许模型调用后可生成草稿。逐次预览开启时仅允许本地审核。",
                          "Ask a question first to enable drafting. Request preview mode allows local review only."))
        if st.button(tr("生成更新建议", "Draft update"), key="draft_button_" + lang_key, disabled=not ((sources or query) and can_draft),
                     help=tr("将当前主题和候选资料发送给选定模型。", "Sends this topic and the evidence to the selected model.")):
            def call(prompt):
                return session.call(service, conversation.document_key, prompt, "maintenance", source_fingerprints(sources))
            def search():
                hits = search_web(query)
                state["web_" + key] = hits
                for hit in hits:
                    st.text(hit.url)
                    st.text(hit.text)
                return hits

            try:
                draft = investigate(task, sources, call, english, search if query else None)
                if draft:
                    state["draft_" + lang_key] = draft
                    state["note_" + lang_key] = draft[0]
                else:
                    st.info(tr("证据不足，建议继续收集资料。", "Insufficient evidence. Collect more sources."))
            except (RuntimeError, ValueError, TypeError, AttributeError):
                st.warning(tr("未能生成可核对的草稿，请检查资料后重试。", "Could not verify the draft. Check the evidence and retry."))
        draft = state.get("draft_" + lang_key)
        if not draft and task.check:
            draft = (task.check.summary(english), [s.label + " — " + s.text for s in sources if not s.url])
        if draft:
            if not task.check or state.get("draft_" + lang_key):
                for citation in draft[1]:
                    st.text(citation)
            title = st.text_input(tr("条目标题", "Entry title"), value=task.title, key="title_" + lang_key, max_chars=400)
            note = st.text_area(tr("审核草稿", "Review draft"), key="note_" + lang_key,
                                value=draft[0] if "note_" + lang_key not in state else None, max_chars=1200)
            if st.button(tr("通过并重新检索", "Approve and retest"), key="approve_" + lang_key, type="primary",
                         disabled=not (title.strip() and note and note.strip())):
                item = reviewed_html(task, title, note, draft[1])
                from campus_quality import gate
                document, lost = gate(conversation.document, updates.values(), item)
                if lost:
                    st.error(tr("更新导致原有资料漏检，未写入。","Update blocked by retrieval regressions."))
                    for q,code in sorted(lost):
                        st.text(f"{q} · {code}")
                    return
                query = task.query
                results = retrieve_document(document, query)
                entry_id = review_id(key)
                found = any(entry_id in r.text for r in results)
                state.review_test = f"{entry_id} · " + (tr("检索词前三条已命中", "Found in the top three for the search terms")
                                                         if found else tr("已加入，检索词前三条未命中", "Added, outside the top three for the search terms"))
                updates[key] = item
                closed.add(key)
                st.rerun()
        if st.button(tr("暂不采纳", "Dismiss"), key="dismiss_" + lang_key):
            closed.add(key)
            st.rerun()
