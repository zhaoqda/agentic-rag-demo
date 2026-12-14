import base64
import os
import re
from pathlib import Path
from time import perf_counter

import streamlit as st
from dotenv import load_dotenv

from conversation import Conversation
from evidence_turn import EvidenceTurn
from grounding import AnswerResult
from rag_core import answer_document, retrieve_document
from model_services import KIMI_HIGHSPEED, ModelSession, campus_reviewer, load_services
from send_preview import PreviewFlow, PreviewRequired

ROOT = Path(__file__).parent
campus_guide = globals().get("CAMPUS_GUIDE", False)
english = campus_guide and st.session_state.get("campus_language", "zh") == "en"


def tr(chinese, english_text):
    return english_text if english else chinese


def switch_language():
    st.session_state.campus_language = "zh" if english else "en"


load_dotenv()
st.set_page_config(page_title=tr("西丽小灵通", "Xili Help Desk") if campus_guide else "知页 · 文档问答", page_icon="📚", layout="wide",
                   initial_sidebar_state="collapsed" if campus_guide else "auto")
st.markdown("<style>" + (ROOT / "assets/style.css").read_text() + "</style>", unsafe_allow_html=True)
if campus_guide:
    from campus_guide import load_campus_skill, missing_info_note

    evidence_guidance, answer_guidance = load_campus_skill()
    answer_guidance += (
        "\n第一条 claim 直接回答所问，保留理解它所必需的限定。其余 claim 只补充新信息。"
        "有多个方面时，每条补充用符合问题的短标签开头，例如“费用：”“开放时间：”或“备用地点：”。"
        "列举设施时，保留同一官方时刻表所覆盖的所有相关楼栋，区分现场记录和转述。并列地点可用地点名作标签。使用回答语言，英文例如 Hours: 或 Cost: 。"
        "标签与正文用纯文本，不加 Markdown 标题、编号或列表符号。"
    )
    if english:
        answer_guidance += (
            "\nUse Building + number for building names in English. Preserve letter suffixes. "
            "For a list of facilities, include relevant resident reports alongside official listings, "
            "clearly distinguishing them. Group related locations from the same source when possible. "
            "Only attribute official hours to the buildings covered by that schedule.\n"
        )
    title_font = base64.b64encode((ROOT / "assets/campus-title.ttf").read_bytes()).decode("ascii")
    radio = base64.b64encode((ROOT / "assets/xili-radio.svg").read_bytes()).decode("ascii")
    radio_url = f"data:image/svg+xml;base64,{radio}"
    campus_css = (ROOT / "assets/campus.css").read_text()
    font_face = ("@font-face { font-family: CampusTitle; font-style: normal; font-weight: 700;"
                 f"src: url(data:font/ttf;base64,{title_font}) format('truetype'); font-display: swap; }}")
    st.markdown("<style>" + font_face + f':root {{ --campus-radio: url("{radio_url}"); }}' + campus_css + "</style>", unsafe_allow_html=True)
    from campus_sources import assemble
    from campus_review_ui import compare, review_panel

    data, source_checks = assemble(updates=st.session_state.setdefault("reviewed_entries", {}).values())
    faq_rules = (
        "\n已收录的住户记录是内置校园指南的正式资料。适用的校方文件优先，住户记录补充日常使用情况。"
        "校方文件没写不等于有冲突，具体、直接的住户记录足以回答日常问题。简洁注明‘按住户记录’即可。"
        "不要额外加‘听说’‘记得’‘尚未核实’或例行要求询问前台。只有原文确属转述、推测或有冲突时才保留相应限定。"
        "住户记录不能证明校方承诺、适用所有地点、永久有效或正式资格。"
        "与指南冲突时优先引用适用的指南规定。勿把口味偏好说成最好、把暂未收录说成没有。"
        "轻松说法仅供语气参考。第三方平台评分只是查询时的快照，需提示样本数及平台。\n"
    )
    evidence_guidance += faq_rules
    answer_guidance += faq_rules
    evidence_guidance += (
        "\n对照同一地点、时段和事项下的不同文件，区分官方、住户、旧版和已审核补充。"
        "checked 仅为核对日期。冲突时说明差异并保留限制，不能把转述或旧版当作现行规定。"
    )
    answer_guidance += (
        "\nFor conflicting records about the requested fact, state which source supports each value. "
        "Prefer applicable official notices for policy. A checked date is not an effective date. "
        "Treat reviewed supplements as annotations, never official policy.\n"
    )
    filename = "西丽生活指南.html"
    guide_panel = st.sidebar.expander(tr("校园生活指南", "Campus guide (original Chinese)"),
                                     key="campus_guide_panel", on_change="rerun")
    if guide_panel.open:
        with guide_panel:
            st.html(data.decode("utf-8"))
            st.download_button(tr("下载 HTML 生活指南", "Download the guide"), data, "xili-guide.html", "text/html")
    with st.sidebar.expander(tr("当前 Skill · campus-help-desk", "Skill · campus-help-desk")):
        st.markdown(tr("**证据判断**", "**Evidence assessment**"))
        st.write(evidence_guidance)
        st.markdown(tr("**回答生成**", "**Answer generation**"))
        st.write(answer_guidance)
    settings_area = st.sidebar.expander(tr("高级设置", "Settings"))
else:
    st.markdown('<div class="eyebrow">知页 / DOCUMENT ASSISTANT</div>', unsafe_allow_html=True)
    st.title("让每个回答，都有出处。")
    st.caption("试用版 · 2026-10-18｜请使用公开或有权处理的文档，重要答案需回看原文。")
    st.markdown('<div class="intro">读懂文档，接着追问。把结论和原文放在一起核对。</div>', unsafe_allow_html=True)

if "conversation" not in st.session_state:
    st.session_state.conversation = Conversation()
conversation = st.session_state.conversation
if campus_guide:
    school_logo = base64.b64encode((ROOT / "assets/cuhksz-logo.png").read_bytes()).decode("ascii")
    with st.container(key="campus-header"):
        logo_col, campus_col, language_col = st.columns([5, 2, 1], gap="small", vertical_alignment="center")
        with logo_col:
            st.markdown(f'<img class="campus-logo" src="data:image/png;base64,{school_logo}" '
                        f'alt="{tr("香港中文大学（深圳）校徽及中英文校名", "The Chinese University of Hong Kong, Shenzhen")}">',
                        unsafe_allow_html=True)
        with campus_col:
            st.markdown('<div class="campus-location"><strong>西丽校区</strong><span>XILI CAMPUS</span></div>',
                        unsafe_allow_html=True)
        with language_col:
            st.button(tr("EN", "中文"), key="campus_language_button", on_click=switch_language,
                      help=tr("Switch to English", "切换为中文"), use_container_width=True)
    from campus_quick import local_result, quick_access, show_hits
    from campus_personal import contextual, contextual_followup
    from campus_tools_ui import memory_sync, tool_panel, pending_choice, route
    memory_sync(tr)
    if not conversation.turns:
        skyline = base64.b64encode((ROOT / "assets/xili-campus.svg").read_bytes()).decode("ascii")
        title = tr("西丽小灵通", "Xili Help Desk")
        slogan = tr("西丽虽远，答案很近", "Life at Xili, one question away.")
        st.markdown(f"""
<section class="xili-hero {'en' if english else ''}">
  <img class="skyline" src="data:image/svg+xml;base64,{skyline}" alt="">
  <div><h1>{title}<img class="xili-radio" src="{radio_url}" alt=""></h1>
  <p>{slogan}</p></div>
</section>
""", unsafe_allow_html=True)
if "model_session" not in st.session_state or not hasattr(st.session_state.model_session, "turn_sender"):
    st.session_state.model_session = ModelSession()
model_session = st.session_state.model_session
try:
    services = load_services(campus=campus_guide)
except ValueError as exc:
    services = []
    st.error(str(exc))
service = None


def render_campus_source_list(result):
    sources = result.sources
    from campus_knowledge import campus_source_details

    with st.expander(tr(f"参考来源 · {len(sources)}", f"Sources · {len(sources)}")):
        if result.reason_code == "matched_guide_note":
            st.caption(tr("指南摘要 · 已核对条目版本", "Guide summary · Source version matched"))
        if result.review_status == "passed":
            st.caption(tr("模型已复核事实与条件，重要信息仍请以原文为准。",
                          "Model review passed. Check the original for important details."))
        for i, source in enumerate(sources, 1):
            if i > 1:
                st.divider()
            if source.url:
                title = source.filename.removeprefix("联网搜索 · ")
                st.text(f"[{i}] {title}")
                st.caption(" · ".join((tr("外部网页", "Web source"), *source.locations)))
                st.link_button(tr("查看网页", "Open website"), source.url)
            else:
                title, origin, date = campus_source_details(source.text)
                st.text(f"[{i}] {title}")
                metadata = [tr("校园指南", "Campus guide"), origin]
                if date and date not in origin:
                    metadata.append(f"{tr('核对日期', 'Verified')} {date}")
                st.caption(" · ".join(item for item in metadata if item))
            candidates = getattr(result, "retrieved_sources", ()) or sources
            quotes = list(dict.fromkeys(
                claim.quote for claim in getattr(result, "claim_evidence", ())
                if 1 <= claim.source_id <= len(candidates) and candidates[claim.source_id - 1] == source
            ))
            if quotes:
                st.caption(tr("本次回答实际引用的摘句", "Excerpts cited in this answer"))
                for quote in quotes:
                    st.text(quote)
                st.caption(tr("完整条目", "Full entry"))
            st.text(source.text)


def clear_index():
    retriever = st.session_state.pop("vector_retriever", None)
    if retriever is not None:
        retriever.clear()


def clear_conversation():
    st.session_state.pop("preview_flow", None)
    conversation.turns.clear()
    for transient in ("proposed","clarifying","plan_setup","nearby","show_tool"):
        st.session_state.pop(transient,None)
    for key in list(st.session_state):
        if key.startswith(("web_", "draft_", "note_", "public_", "title_")) and re.fullmatch(r"[a-z]+_[0-9a-f]{16}(_en|_zh)?", key):
            del st.session_state[key]
    st.session_state.pop("campus_ratings", None)
    for key in list(st.session_state):
        if key.startswith("rating_"):
            del st.session_state[key]
    st.session_state.pop("closed_reviews", None)
    st.session_state.clear_confirm = False


@st.cache_resource
def load_embedding_model():
    from vector_retrieval import LocalEmbedder
    return LocalEmbedder()


if campus_guide:
    editions = {
        "deepseek-v4.1-flash": (tr("日常版", "Everyday"), "DeepSeek Flash"),
        KIMI_HIGHSPEED: (tr("深思版", "Deep Think"), "Kimi Pro Highspeed"),
        "kimi-k3.1-pro": (tr("深思版", "Deep Think"), "Kimi Pro"),
    }
    by_model = {item.model: item for item in services}
    services = [by_model[model] for model in editions if model in by_model]

if campus_guide and services:
    options = {s.id: s for s in services}
    active_id = st.session_state.get("campus_answer_service")
    service = options.get(active_id, services[0])

    def model_label(service_id):
        return " · ".join(editions[options[service_id].model])


with (settings_area if campus_guide else st.sidebar):
    st.subheader(tr("数据与模型服务", "Model service"))
    if not campus_guide:
        st.caption("上传文件先到运行本应用的服务器。解析、关键词检索和向量化在该服务器执行；首次语义检索需下载模型。")
    if services:
        if not campus_guide:
            service_id = st.selectbox("回答服务", [s.id for s in services],
                format_func=lambda value: next(s.name for s in services if s.id == value), key="answer_service")
            service = next(s for s in services if s.id == service_id)
        if st.session_state.get("selected_service_fingerprint") != service.fingerprint:
            model_session.revoke()
            st.session_state.selected_service_fingerprint = service.fingerprint
        st.text(tr(f"接收方：{service.provider}\n模型：{service.model}\n地址：{service.base_url}",
                   f"Provider: {service.provider}\nModel: {service.model}\nEndpoint: {service.base_url}"))
    if not campus_guide:
        st.caption("发送内容：问题、检索到的原文（含文件名与位置）；仅在允许历史问答时，追问改写会发送最近三轮有效问题和回答。短文档可能全部进入候选原文。")
        st.caption("服务品牌不代表数据安全承诺。请依据企业批准的部署方式和数据规则使用；切换服务不会自动清除历史回答。")
    st.divider()
    st.subheader(tr("资料库", "Knowledge base"))
    if campus_guide:
        st.download_button(tr("下载住户采集表", "Download contribution form"), (ROOT / "campus/contributions.csv").read_bytes(),
                           "xili-contributions.csv", "text/csv")
        use_demo = False
        uploaded = None
    else:
        use_demo = st.toggle("使用内置示例", help="虚构员工手册，可体验直接提问、追问和资料不足提示。")
        uploaded = st.file_uploader("选择文档", type=["pdf", "docx", "txt"], disabled=use_demo,
                                    help="支持文字版 PDF、Word 和 UTF-8 TXT，最大 20 MB。")
    mode = st.radio(tr("检索方式", "Retrieval method"), ["关键词检索", "混合检索" if campus_guide else "语义检索"], key="retrieval_mode",
                    format_func=lambda value: tr(value, {"关键词检索": "Keyword search", "语义检索": "Semantic search", "混合检索": "Hybrid search"}[value]),
                    help=tr("关键词适合原文中的具体词语；语义检索更适合换一种说法的问题。", "Keyword search finds matching terms; semantic search handles paraphrases."))
    if mode != "关键词检索":
        st.caption(tr("首次使用需下载本地向量模型。混合模式同时检索关键词，向量不可用时回退到关键词。", "First use downloads a local model. Hybrid mode falls back to keywords if vectors are unavailable."))
    st.divider()
    st.caption(tr("问答与调用元数据仅保存在当前会话。调用记录不含文档正文、问题、回答或密钥，刷新可能丢失。", "Chat and call metadata are stored for this session only. Refreshing may clear them."))
with st.sidebar.expander(tr("会话管理", "Conversation")):
    clear_requested = st.checkbox(tr("确认清空当前问答", "Confirm clearing chat"), key="clear_confirm", disabled=not conversation.turns)
    st.button(tr("清空对话", "Clear chat"), disabled=not (clear_requested and conversation.turns), on_click=clear_conversation)
    if st.button(tr("清除索引（保留对话）", "Clear search index (keep chat)")):
        clear_index()
    st.caption(tr("刷新或关闭页面可能丢失记录。清空对话后无法在页面中恢复。", "Refreshing or closing the page may clear the chat. Clearing is irreversible."))

if not campus_guide:
    if use_demo:
        data = (ROOT / "examples/员工手册.txt").read_bytes()
        filename = "员工手册（虚构示例）.txt"
    else:
        data = uploaded.getvalue() if uploaded else None
        filename = uploaded.name if uploaded else ""

pending = Conversation.key_for(data, filename) != conversation.document_key
too_large = data is not None and len(data) > 20 * 1024 * 1024
if too_large:
    st.error("文件超过 20 MB，请压缩或拆分后再上传。当前记录仍然保留。")
elif pending and campus_guide and conversation.document:
    # Keep historical citations on their original snapshot when a reviewed note is added.
    from documents import read_document
    previous_key = conversation.document_key
    conversation.document = read_document(data, filename)
    conversation.document_key = Conversation.key_for(data, filename)
    if previous_key in model_session.blocked_documents:
        model_session.set_document_blocked(conversation.document_key, True)
    model_session.revoke()
    clear_index()
    pending = False
elif pending and conversation.turns:
    st.warning("你选择了新文档或移除了文件。请先导出当前记录，再确认切换；确认前不会清空对话。")
    if st.button("确认切换文档", type="primary"):
        with st.spinner("正在读取文档…"):
            conversation.select_document(data, filename)
            model_session.revoke()
        clear_index()
        pending = False
elif pending:
    with st.spinner("正在读取文档…"):
        conversation.select_document(data, filename)
        model_session.revoke()
    clear_index()
    pending = False

if conversation.error:
    st.error(conversation.error)
if conversation.document:
    if not campus_guide:
        st.text(conversation.document.filename)
        columns = st.columns(3)
        columns[0].metric("已读取文字", f"{len(conversation.document.text):,}")
        columns[1].metric("问答轮次", len(conversation.turns))
        columns[2].metric("最近用时", f"{conversation.turns[-1].elapsed_seconds:.1f} 秒"
                          if conversation.turns and conversation.turns[-1].elapsed_seconds is not None else "—")
    for warning in conversation.document.warnings:
        st.warning(warning)
    if not conversation.document.passages:
        st.warning("未提取到可检索文字。扫描版 PDF 需要先进行 OCR。")
elif not conversation.error:
    with st.container(border=True):
        st.subheader("从一份文档开始")
        st.write("在侧栏上传资料，或开启「使用内置示例」。输入问题后，每轮回答都可以展开原文核对。")
        st.caption("适合员工手册、课程材料和产品说明。扫描图片暂不支持直接识别。")

if conversation.document and not conversation.turns and use_demo:
    st.info("试着问：正式员工年假有几天？ → 那试用期员工呢？ → 公司提供免费午餐吗？")

blocked = False
include_history = True
if conversation.document:
    with (settings_area if campus_guide else st.sidebar):
        st.subheader(tr("当前文档发送规则", "Data sharing"))
        blocked = st.toggle(tr("禁止发送给模型服务", "Disable model calls"), key="blocked_" + conversation.document_key,
                            value=conversation.document_key in model_session.blocked_documents,
                            help=tr("仍可在应用服务器上解析和关键词检索；不会调用回答或追问模型。", "You can still search original text without calling the model."))
        if blocked != (conversation.document_key in model_session.blocked_documents):
            model_session.set_document_blocked(conversation.document_key, blocked)
        include_history = st.checkbox(tr("允许发送历史问答以理解追问", "Use recent chat for follow-up questions"), value=True,
                                      key="include_history", disabled=blocked)
        model_session.set_history_allowed(include_history)
        if not include_history:
            st.caption(tr("只发送本轮完整问题与候选原文。请写明主题；历史记录仍保留在页面中。", "Only the current question and source excerpts are sent. Include the topic in your question."))

if blocked:
    st.info(tr("当前文档禁止模型调用。文件仍由应用服务器处理；下方可检索原文，不生成 AI 回答。此处只做关键词检索，不触发向量模型下载。禁止发送无法撤回此前已发送的内容。", "Model calls are disabled. You can still search the guide. Previously sent requests cannot be recalled."))

if conversation.document and not pending and not too_large and conversation.document.passages:
    lookup_area = st.sidebar if campus_guide else st
    with lookup_area.expander(tr("仅检索原文 · 不调用模型", "Search original text (no model calls)"), expanded=blocked):
        with st.form("original_passages"):
            local_query = st.text_input(tr("输入文档中的关键词", "Enter keywords"), max_chars=400)
            local_submit = st.form_submit_button(tr("查找原文", "Search"))
        if local_submit and local_query.strip():
            local_sources = retrieve_document(conversation.document, local_query)
            if not local_sources:
                st.info(tr("未找到匹配原文，请换用文档中的词语。", "No matching passages. Try terms from the original guide."))
            for source in local_sources:
                with st.container(border=True):
                    st.text(source.label)
                    st.write(source.text)
            st.caption(tr("结果按关键词匹配排序，不表示这些片段足以回答问题。", "Results are ranked by keyword matches and may not answer the question fully."))

web_enabled = False
with (settings_area if campus_guide else st.sidebar):
    st.subheader(tr("回答与发送选项", "Answer and search settings"))
    agentic = st.radio(tr("问答流程", "Retrieval workflow"), ("固定检索", "Agentic RAG"), index=int(campus_guide), key="agentic_mode",
        format_func=lambda value: tr(value, "Fixed retrieval" if value == "固定检索" else value),
        help=tr("根据问题和证据缺口按需补查。", "Follow-up searches depend on the question and evidence gaps.")) == "Agentic RAG"
    if agentic:
        if campus_guide:
            st.caption(tr("按需补查指南，普通问题最多两次，复杂问题最多三次。", "Up to two extra guide searches, or three for complex questions."))
        else:
            st.caption("证据判断会把问题和候选原文发给已确认的服务。内置补检最多两次。")
    if campus_guide:
        search_configured = bool(os.getenv("TAVILY_API_KEY", "").strip())
        web_enabled = st.checkbox(tr("允许 Agent 联网补检", "Enable web search"), value=search_configured, key="web_search_enabled",
                                  disabled=not (agentic and search_configured),
                                  help=tr("内置证据不足时，允许将公开搜索词发送至 Tavily。请勿在搜索问题中填写私人信息。", "If the guide is insufficient, send public search terms to Tavily. Avoid private information."))
        if not search_configured:
            st.caption(tr("联网补检未配置。添加 TAVILY_API_KEY 后可启用。", "Web search is not configured."))
        elif web_enabled and agentic:
            st.caption(tr("普通问题最多联网一次，复杂问题最多三次。仅发送公开检索词。", "One web lookup for regular questions, up to three for complex ones. Only public search terms are sent."))
        web_enabled = web_enabled and agentic and search_configured
    expand_evidence = st.checkbox(tr("补充长文证据（最多 6 处）", "Expand evidence (up to six excerpts)"), value=campus_guide, key="expand_evidence",
        help=tr("原模式取前三片段；补充模式最多六处，会增加发送文字量，仍不保证覆盖全部证据。", "Use up to six excerpts instead of three."))
    review_conditions = st.checkbox(tr("回答后核对事实和条件", "Verify facts and conditions after answering") if campus_guide else "回答后核对关键条件", value=campus_guide, key="review_conditions",
        help=tr("生成后按原文核对关键事实，增加费用和耗时；核对模型仍可能漏判或误报。", "An additional model review may take longer and use more tokens."))
    preview_enabled = st.checkbox(tr("每次发送前查看内容", "Preview each outgoing request"), value=False, key="preview_enabled",
        help=tr("在追问改写、证据判断、回答生成和条件核对前分别查看完整发送文本。取消后无法撤回已完成的请求。", "Preview each model or web search request before sending."))
    reviewer = campus_reviewer(service) if campus_guide and review_conditions else None
    if review_conditions and service:
        review_name = (reviewer or service).model
        st.caption(tr(f"由 {review_name} 核对生成的结论与原文。发现问题时按需修正并复核。",
                      f"{review_name} checks generated claims against sources. Corrections are reviewed again."))

configured = bool(service and service.configured)
local_only = campus_guide and (blocked or not configured or st.session_state.get("guide_only", False))
approved = bool(service and model_session.allowed(service, conversation.document_key)
                and (not reviewer or model_session.review_allowed(reviewer, conversation.document_key)))
if configured and conversation.document and not pending and not too_large and not blocked:
    if not approved:
        if not campus_guide:
            st.warning("请确认这份文档可以发给上方所列模型服务。更换文档、服务地址或模型后需要重新确认。当前历史发送设置会一并生效，请检查侧栏。")
            if st.button("确认接收方并允许当前文档问答", type="primary"):
                model_session.approve(service, conversation.document_key)
                st.rerun()
    else:
        revoke_area = st.sidebar if campus_guide else st
        if revoke_area.button(tr("撤回发送许可", "Revoke permission")):
            model_session.revoke()
            st.rerun()
if not configured and not campus_guide:
    st.info("尚未配置回答服务。可以先查看文档；已有问答仍可导出。")

if campus_guide and conversation.document:
    can_draft = approved and not local_only and not preview_enabled
    from evolution_ui import dashboard
    dashboard(tr)
    review_panel(conversation, source_checks, tr, english, service, model_session,
                 web_enabled and not local_only and not preview_enabled, can_draft)

scope = (conversation.document_key, service.fingerprint if service else None,
         reviewer.fingerprint if reviewer else None, include_history, mode, review_conditions, expand_evidence, agentic, web_enabled, english,
         (evidence_guidance, answer_guidance) if campus_guide else (),
         tuple((t.question, t.result.answer, t.result.status) for t in conversation.turns))
flow = st.session_state.get("preview_flow")
if flow and (local_only or flow.scope != scope or blocked or not approved or not configured or pending or too_large or not preview_enabled):
    st.session_state.pop("preview_flow", None)
    flow = None
    st.info("发送范围或设置已变化，待发送请求已取消；已完成的请求无法撤回。")
resume = False
if flow and flow.pending:
    labels = {"rewrite": tr("理解追问", "Understand follow-up"), "translate_query": tr("转换检索词", "Translate query"),
              "assess_evidence": tr("判断证据覆盖", "Assess evidence"), "answer": tr("生成回答", "Generate answer"),
              "review": tr("核对条件", "Review conditions"), "web_search": tr("联网补检", "Web search")}
    with st.container(border=True):
        st.subheader(tr("本次发送预览 · ", "Request preview · ") + labels.get(flow.pending["phase"], "模型调用"))
        if flow.pending["phase"] == "web_search":
            st.text(tr("接收方：Tavily 公开网页搜索", "Recipient: Tavily public web search"))
            st.caption(tr("此次仅发送以下搜索词，请确认不含私人信息。", "Only the following search terms will be sent. Avoid private information."))
        else:
            recipient = reviewer if reviewer and flow.pending["phase"] == "review" else service
            st.text(tr(f"接收方：{recipient.provider} · 模型：{recipient.model}", f"Provider: {recipient.provider} · Model: {recipient.model}"))
            st.caption(tr("以下是本次实际发送的完整文本，含任务说明与资料。不会发送密钥到正文。短资料可能全部包含在内。", "This is the complete request text, including instructions and relevant passages."))
        st.text(flow.pending["prompt"])
        c1, c2 = st.columns(2)
        if c1.button(tr("确认发送本次内容", "Send request"), type="primary"):
            flow.approve()
            resume = True
        if c2.button(tr("取消本轮问答", "Cancel question")):
            st.session_state.pop("preview_flow", None)
            st.rerun()

chat_disabled = bool(flow or pending or too_large or ((blocked or not configured) and not local_only)
                     or (not approved and not campus_guide)
                     or not conversation.document or not conversation.document.passages)
suggestion = None
if campus_guide:
    with (st.bottom if conversation.turns else st.container(key="home-search")):
        with st.container(key="campus-composer", horizontal=True, vertical_alignment="center", gap=None):
            if service and not blocked:
                label = tr("查原文", "Guide") if local_only else editions[service.model][0]
                with st.popover(label, key="campus-mode-menu",
                                help=tr("切换搜索与回答模型", "Switch search and answer model")):
                    st.toggle(tr("仅查指南原文", "Guide search only"), key="guide_only")
                    st.radio(tr("搜索与回答模型", "Search and answer model"),
                             list(options), format_func=model_label, key="campus_answer_service",
                             disabled=st.session_state.guide_only)
                    if not configured:
                        st.caption(tr("当前模型未配置，已改用指南检索。", "Model unavailable. Using guide search."))
                    elif not local_only:
                        st.caption(tr("先查校园指南，资料不足时可联网补查。",
                                  "Searches the campus guide first, with web lookup when needed."))
            question = st.chat_input(tr("问问西丽校园生活…", "Ask about campus life…"), max_chars=400, disabled=chat_disabled)
        if local_only:
            st.caption(tr("当前仅查指南原文 · 不调用模型或联网搜索", "Guide search only · No AI or external search"))
        elif configured:
            if english:
                notice = f"By sending, you agree to {service.model} processing your question and relevant guide excerpts"
                if include_history:
                    notice += ", including recent chat"
                if reviewer:
                    notice += f", with {reviewer.model} reviewing drafts against evidence"
                if web_enabled:
                    notice += ", and public web searches via Tavily when needed"
                st.caption(notice + ". Avoid private information.")
            else:
                notice = f"发送即同意 {service.provider}（{service.model}）处理问题及相关指南资料"
                if include_history:
                    notice += "、最近对话"
                if reviewer:
                    notice += f"，由 {reviewer.model} 复核回答与证据"
                if web_enabled:
                    notice += "，必要时使用 Tavily 联网搜索"
                st.caption(notice + "。请勿输入私人信息。")
    if conversation.document and not flow and not pending:
        quick_access(conversation.document, tr, english)
        tool_panel(conversation.document,tr,english)
        suggestion=pending_choice(tr)
if campus_guide and not conversation.turns and not flow and "clarifying" not in st.session_state:
    with st.container(key="campus-suggestions"):
        st.markdown(f'<div class="campus-suggest-label">{tr("试试这些问题", "Try asking")}</div>', unsafe_allow_html=True)
        for column, example in zip(st.columns(3), (tr("晚上去哪儿自习？", "Where can I study late?"), tr("洗衣烘干收费吗？", "Is laundry free?"), tr("校车怎么预约？", "How do I book a shuttle?"))):
            with column:
                if st.button(example, use_container_width=True, disabled=chat_disabled):
                    suggestion = example
if campus_guide:
    chosen = suggestion if not question else None
    question = (question or suggestion or "").strip()
    if question and not chat_disabled:
        if not chosen:
            st.session_state.pop("clarifying",None)
            route(question,st.session_state.profile,english,tr)
        if include_history and conversation.turns and (local_only or
                conversation.turns[-1].result.reason_code == "matched_guide_note"):
            question=contextual_followup(question,conversation.turns[-1].question)
        question=contextual(question,st.session_state.profile,en=english)
    if question and not chat_disabled and not flow and not resume:
        from campus_precision import guide_answer
        start = perf_counter()
        note_result = guide_answer(conversation.document, question, english)
        route_version = ""
        if not note_result and not st.session_state.get("reviewed_entries"):
            from campus_evolution import route
            learned = route(conversation.document, question, english)
            if learned:
                note_result, route_version = learned
        if note_result:
            from campus_policy import needs_review, safety_question
            if (needs_review(note_result, source_checks, question)
                    or (not local_only and safety_question(question))):
                note_result = None
        if note_result:
            refs = {s.locations[0] for s in note_result.sources}
            matched = tuple(check for check in source_checks if check.entry in refs)
            conversation.turns.append(EvidenceTurn(question, note_result, "Guide", perf_counter() - start,
                                                   history_allowed=False, checks=matched, route_version=route_version))
            st.rerun()
    if local_only and question and question.strip() and not chat_disabled:
        start = perf_counter()
        result = local_result(conversation.document, question.strip())
        conversation.turns.append(EvidenceTurn(question.strip(), result, "Guide", perf_counter() - start,
                                               history_allowed=False))
        st.rerun()
    if local_only:
        question = None
else:
    question = st.chat_input("问一个问题，也可以接着上一轮追问…", max_chars=400, disabled=chat_disabled)
if (question and not chat_disabled) or resume:
    question = flow.question if resume else question.strip()
    if campus_guide and question and not resume:
        model_session.approve(service, conversation.document_key, reviewer)
    if preview_enabled and not flow:
        flow = PreviewFlow(question, scope, len(model_session.records))
        st.session_state.preview_flow = flow
    start = perf_counter()
    record_start = flow.record_start if flow else len(model_session.records)
    paused = False
    if flow:
        flow.begin()
    with st.status(tr("正在查找资料…", "Finding information…") if campus_guide else "正在处理问题…", expanded=not campus_guide) as progress:
        try:
            retriever = None
            if mode != "关键词检索":
                try:
                    from vector_retrieval import VectorRetriever
                    if "vector_retriever" not in st.session_state:
                        st.write(tr("正在加载语义检索模型…", "Loading the search model…"))
                        st.session_state.vector_retriever = VectorRetriever(load_embedding_model())
                    retriever = st.session_state.vector_retriever
                except Exception:
                    if mode != "混合检索":
                        raise
                if mode == "混合检索":
                    from campus_ranking import HybridCampusRetriever
                    retriever = HybridCampusRetriever(retriever)
            web_caller = None
            if web_enabled:
                from web_search import search_web
                web_caller = (lambda query: flow.call(
                    query, "web_search", (), lambda text, phase, chunks: search_web(text)
                )) if flow else search_web
            with model_session.turn_sender(service, conversation.document_key, reviewer) as sender:
                caller = (lambda prompt, phase, chunks: flow.call(prompt, phase, chunks, sender)) if flow else sender
                campus_options = dict(
                    answer_guidance=answer_guidance, evidence_guidance=evidence_guidance,
                    answer_language="en" if english else "zh", fast_answer=True,
                    strict_grounding=True, campus_checks=source_checks,
                ) if campus_guide else {}
                result = answer_document(
                    conversation.document, question, retriever,
                    history=conversation.turns if include_history else (),
                    on_progress=(lambda _: None) if english else st.write,
                    model_call=caller, source_limit=6 if expand_evidence else 3,
                    review_conditions=review_conditions, agentic=agentic, web_search=web_caller,
                    **campus_options,
                )
        except PreviewRequired:
            paused = True
        except Exception as exc:
            if campus_guide and isinstance(exc, (RuntimeError, ValueError, OSError, TimeoutError)):
                result = local_result(conversation.document, question, failed=True)
            elif campus_guide:
                result = AnswerResult("本轮处理失败，请重试或使用速查。", "error", reason_code="processing_error")
            else:
                result = AnswerResult(str(exc), "error", reason_code="service_or_processing_error",
                                  next_step="根据错误提示检查服务或稍后重试；不会自动切换模型。")
        if paused:
            progress.update(label=tr("等待确认发送", "Waiting for confirmation"), state="complete", expanded=False)
        else:
            progress.update(label=tr("处理完成", "Done") if result.status not in {"error", "unverified"} else tr("本轮需要检查", "Check this response"),
                            state="complete" if result.status not in {"error", "unverified"} else "error", expanded=False)
    if flow:
        flow.active_seconds += perf_counter() - start
    if paused:
        st.rerun()
    turn_mode = f"{mode} · Agentic RAG" if agentic else mode
    if getattr(retriever, "degraded", False):
        turn_mode = "关键词回退 / Keyword fallback"
    matched_checks = ()
    if campus_guide:
        linked = {location for source in (result.sources or result.candidates[:1]) for location in source.locations}
        matched_checks = tuple(check for check in source_checks if check.entry in linked)
    conversation.turns.append(EvidenceTurn(question, result, turn_mode, flow.active_seconds if flow else perf_counter() - start,
        service.name, service.model, tuple(r["call_id"] for r in model_session.records[record_start:]), include_history, matched_checks))
    st.session_state.pop("preview_flow", None)
    st.rerun()

for number, turn in enumerate(conversation.turns, 1):
    with st.chat_message("user"):
        st.write(turn.question)
    with st.chat_message("assistant"):
        result = turn.result
        if turn.mode.startswith("关键词回退"):
            st.caption(tr("向量检索不可用，已使用关键词检索。", "Vector search unavailable. Used keywords."))
        displayed_answer = result.answer
        displayed_next_step = result.next_step
        if english and result.status != "answered":
            displayed_answer = {
                "no_match": "No matching information was found in the available sources.",
                "insufficient": "The available evidence is insufficient to answer this question reliably.",
                "unverified": "The answer could not pass the evidence and citation checks.",
                "error": "The answer service is temporarily unavailable. Please try again.",
            }.get(result.status, result.answer)
            if result.reason_code == "answer_language":
                displayed_answer = "We couldn't generate an English answer. Please try again."
            displayed_next_step = "Try a more specific question or check the source excerpts." if result.next_step else ""
            if result.reason_code == "private_query":
                displayed_answer = "Search terms may contain personal information. No request was sent to web search."
                displayed_next_step = "Try public place or service names only."
        if campus_guide and (result.status == "answered" or
                             (result.status == "guide" and result.reason_code == "matched_guide_note")):
            from campus_answer_view import answer_html
            st.html(answer_html(result, english))
        elif campus_guide and result.status == "guide":
            show_hits(result, tr, english)
        elif result.status == "answered":
            st.write(displayed_answer)
        elif result.status in {"error", "unverified"}:
            st.error(displayed_answer)
        else:
            st.info(displayed_answer)
        if campus_guide and result.status in {"no_match", "insufficient"} and result.reason_code != "private_query":
            note = missing_info_note(result.retrieval_query or turn.question) if not english else ""
            if note:
                st.caption(note)
        if displayed_next_step:
            st.caption(tr("下一步：", "Next: ") + displayed_next_step)
        if result.review_status == "passed" and not campus_guide:
            st.caption(tr("事实与条件复核通过；这是模型判断，重要信息仍请结合原文确认。", "Claim and condition review passed; check the original source for important facts."))
        if result.review_notes:
            with st.expander(tr("条件核对发现", "Review findings")):
                for note in result.review_notes:
                    st.text(note)
        if result.retrieval_query and result.retrieval_query != turn.question:
            st.caption(tr("本轮理解的问题：", "Interpreted question: ") + result.retrieval_query)
        duration = f" · {turn.elapsed_seconds:.1f} {tr('秒', 's')}" if turn.elapsed_seconds is not None else ""
        if not campus_guide:
            st.caption(f"第 {number} 轮 · {turn.mode}{duration}")
        if campus_guide and getattr(turn, "checks", ()):
            from campus_answer_view import comparison_label
            with st.expander(comparison_label(turn.checks, english)):
                compare(turn.checks, english, tr)
        if campus_guide and result.sources:
            render_campus_source_list(result)
        if campus_guide and (result.status == "answered" or result.reason_code == "matched_guide_note"):
            from campus_feedback import render_feedback
            render_feedback(number, tr, turn)
        elif campus_guide and (result.status in ("insufficient", "unverified", "no_match") or
                               (result.status == "guide" and result.reason_code == "guide_only")):
            from evolution_ui import share
            with st.expander(tr("反馈缺失的信息", "Report a gap")):
                share(number, turn, "missing", tr)
        if result.retrieval_steps:
            decisions = {"answer": tr("进入回答核验", "Generate and verify answer"),
                         "search": tr("继续补检", "Search again"), "stop": tr("停止并提示资料不足", "Insufficient evidence"),
                         "budget_exhausted": tr("达到补检上限", "Search limit reached"), "repeated_query": tr("补检词重复", "Repeated query"),
                         "invalid_plan": tr("证据判断格式异常", "Invalid evidence decision"), "web_search": tr("转为联网补检", "Search the web"),
                         "private_query": tr("已拦截疑似私人信息", "Private search blocked"),
                         "web_unavailable": tr("联网服务暂时不可用", "Web search unavailable")}
            with st.expander(tr("检索过程", "Search process") + (duration if campus_guide else "")):
                if campus_guide:
                    calls = [r for r in model_session.records if r["call_id"] in turn.call_ids]
                    reviewers = [r["model"] for r in calls if r["phase"] == "review"]
                    if reviewers:
                        st.caption(tr(f"主答 {turn.model} · 复核 {reviewers[-1]} × {len(reviewers)}",
                                      f"Answer {turn.model} · Review {reviewers[-1]} × {len(reviewers)}"))
                for index, step in enumerate(result.retrieval_steps, 1):
                    channel = tr("联网搜索", "Web search") if step.channel == "web" else tr("内置知识库", "Campus knowledge base")
                    counts = tr(f"命中 {step.hits} 处，新增 {step.new_hits} 处，候选 {step.candidates} 处",
                                f"{step.hits} matches, {step.new_hits} new, {step.candidates} candidates")
                    st.text(f"{index}. {channel} · {step.query}\n{counts} · {decisions[step.decision]}")
        if turn.service_name and not campus_guide:
            st.caption(f"服务：{turn.service_name} · 模型：{turn.model} · 历史问答：{'允许发送' if turn.history_allowed else '不发送'}")
            with st.expander("本轮调用编号"):
                st.text("\n".join(turn.call_ids) or "本轮未调用模型")
        if result.sources and not campus_guide:
            with st.expander(f"引用原文 · {len(result.sources)} 处"):
                st.caption(tr("点击网页来源或对照指南条目查看依据。", "Open the source link or check the original guide entry.") if campus_guide else "编号对应本轮回答。PDF 使用文件页码；请结合原文核对结论。")
                for i, source in enumerate(result.sources, 1):
                    with st.container(border=True):
                        st.markdown(f"**[{tr('来源', 'Source ')}{i}]**")
                        st.text(source.label)
                        st.write(source.text)
                        if source.url:
                            st.link_button(tr("查看网页来源", "Open website"), source.url)
        if result.candidates:
            with st.expander(tr("候选原文 · 暂不足以支持回答", "Relevant excerpts · insufficient evidence")):
                for source in result.candidates:
                    with st.container(border=True):
                        st.text(source.label)
                        st.write(source.text)
                        if source.url:
                            st.link_button(tr("查看网页来源", "Open website"), source.url)

if conversation.turns:
    with st.sidebar:
        st.download_button(tr("导出问答记录", "Export chat"), conversation.export_markdown(),
                           file_name="问答记录.md", mime="text/markdown", use_container_width=True)

if model_session.records:
    with st.sidebar:
        with st.expander(tr("调用追溯", "Call records")):
            st.caption(tr("这些记录用于定位调用，不能证明服务商泄漏数据，也不是不可篡改的审计凭证。问答导出另含正文，请谨慎分享。",
                          "Call records help troubleshoot requests. Exported chat includes conversation content; share it carefully."))
            st.dataframe([{k: r[k] for k in ("time_utc", "service_id", "model", "phase", "status")} for r in model_session.records])
            last_failure = next((r for r in reversed(model_session.records) if r["status"] == "error"), None)
            if last_failure:
                details = [last_failure["model"], last_failure["phase"], last_failure.get("error_code", "error")]
                if "http_status" in last_failure:
                    details.append(f"HTTP {last_failure['http_status']}")
                if "tokenhub_code" in last_failure:
                    details.append(f"TokenHub {last_failure['tokenhub_code']}")
                st.text(tr("最近一次失败 · ", "Last failed call · ") + " · ".join(details))
            st.download_button(tr("导出调用元数据", "Export call metadata"), model_session.export(), file_name="调用元数据.json", mime="application/json")
            if st.button(tr("清空调用元数据", "Clear call records")):
                model_session.records.clear()
                st.rerun()
