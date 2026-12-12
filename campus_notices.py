"""Local OCR, review and evidence-linked notice import. No external OCR service."""

from functools import lru_cache
from io import BytesIO
import re
from threading import RLock
import unicodedata

from campus_sources import article, digest, review_id
from campus_quick import CLOCK, excerpt
from campus_quality import gate
from rag_core import retrieve_document

_lock = RLock()


@lru_cache(maxsize=1)
def _reader():
    from rapidocr import RapidOCR

    return RapidOCR()


def mask(text):
    value = unicodedata.normalize("NFKC", text)
    for pattern in (
        r"(?i)https?://\S+|[\w.+-]+@[\w.-]+",
        r"(?i)(?:姓名|手机号|学号|身份证|微信号|QQ号|房间号|student id|phone|room)\s*[:：]?\s*\S+",
        r"(?<!\d)(?!20\d{2}-\d\d?-\d\d?(?!\d))(?:\d[ -]?){7,}\d[Xx]?",
        r"(?i)\b[37][bc][-# ]?\d{3,4}\b",
    ):
        value = re.sub(pattern, "[隐去]", value)
    return value.strip()


def _ocr(image):
    from PIL import ImageOps
    import numpy as np

    if image.width * image.height > 20000000:
        raise ValueError("Image too large")
    image = ImageOps.exif_transpose(image).convert("RGB")
    image.thumbnail((2300, 2300))
    result = _reader()(np.array(image)[:, :, ::-1].copy())
    return "\n".join(result.txts or ())


def scan(payload, is_pdf):
    from PIL import Image

    if not payload or len(payload) > 8 * 1024 * 1024:
        raise ValueError("File size")
    with _lock:
        if not is_pdf:
            with Image.open(BytesIO(payload), formats=["PNG", "JPEG", "WEBP"]) as im:
                return mask(_ocr(im))[:6000]
        import pypdfium2 as pdf

        blocks = []
        doc = pdf.PdfDocument(payload)
        try:
            if not 1 <= len(doc) <= 5:
                raise ValueError("Page limit")
            for page in doc:
                try:
                    textpage = page.get_textpage()
                    body = (
                        textpage.get_text_range(count=min(textpage.count_chars(), 6000))
                        if textpage.count_chars()
                        else ""
                    )
                    textpage.close()
                    if len(body.strip()) < 16:
                        scale = min(3, 2100 / max(page.get_size()))
                        bitmap = page.render(scale=scale)
                        body = _ocr(bitmap.to_pil())
                        bitmap.close()
                    blocks.append(body)
                finally:
                    page.close()
        finally:
            doc.close()
        return mask("\n".join(blocks))[:6000]


def compare_notice(text, old):
    def clocks(body):
        return {t.zfill(5) for t in re.findall(rf"(?<![\d:]){CLOCK}(?!\d)", body)}

    dates = re.findall(r"(?:20\d{2}年)?\d{1,2}月\d{1,2}日|20\d{2}[-/.]\d{1,2}[-/.]\d{1,2}", text)
    fields = re.findall(
        r"[0-9]+(?:[A-C]|号?栋)|工作日|节假日|周末|暂停|停运|取消|恢复|调整|生效|延期", text
    )
    existing = clocks(excerpt(old))
    times = clocks(text)
    return dict(
        dates=list(dict.fromkeys(dates)),
        fields=list(dict.fromkeys(fields)),
        times=sorted(times),
        new=sorted(times - existing),
        existing=sorted(existing),
    )


def notice_item(key, title, body, day):
    if (
        not title.strip()
        or not body.strip()
        or len(body) > 6000
        or len(title) > 100
        or mask(title) != title
        or mask(body) != body
    ):
        raise ValueError("Check the sanitized draft")
    code = digest("notice/" + key + "/" + title + "/" + body)
    name = (f"[{key}] " if key else "") + title
    return code, article(
        review_id(code), name, body, "住户审核的公告摘录 · 来源及生效范围请核实", day.isoformat()
    )


def notice_dialog(document, tr, en):
    import streamlit as st
    from campus_cards import note, lines
    from campus_plan import now_sz
    from campus_faq import FAQ
    import json

    s = st.session_state
    st.caption(
        tr(
            "图片或 PDF 在应用服务器识别，不调用外部 OCR。请先裁去人名、群号和二维码。仅处理可公开的公告，最多 5 页。",
            "Server-side OCR, no external OCR API. Crop personal details and QR codes first. Public notices only. Up to 5 pages.",
        )
    )
    upload = st.file_uploader(
        tr("选择文件", "Choose file"),
        type=["png", "jpg", "jpeg", "webp", "pdf"],
        key="notice_upload",
        max_upload_size=8,
    )
    if upload and st.button(tr("识别并初步脱敏", "Read and mask"), width="stretch"):
        try:
            with st.spinner(tr("正在提取文字…", "Reading…")):
                s.notice_body = scan(upload.getvalue(), upload.name.lower().endswith(".pdf"))
            if not s.notice_body:
                st.warning(tr("未读到文本，可手动粘贴。", "No text found. Paste below."))
        except Exception:
            st.warning(
                tr(
                    "未能读取，请检查页数、清晰度和 OCR 依赖，或直接粘贴。",
                    "Cannot read this file. Check the page limit and OCR installation or paste text.",
                )
            )
    body = st.text_area(
        tr("核对原文，也可以粘贴公告", "Review or paste a notice"),
        key="notice_body",
        height=120,
        max_chars=6000,
    )
    if not body.strip():
        return
    body = mask(body)
    if body != s.notice_body.strip():
        st.caption(tr("以下是规范化和初步脱敏后的内容，请再次检查。", "Double-check the masked text."))
        st.text(body)
    docs = {
        p.locations[0]: p.text
        for p in document.passages
        if p.locations and not p.locations[0].startswith("REV-")
    }
    matched = [
        p.locations[0]
        for p in retrieve_document(document, body[:390], source_limit=6)
        if p.locations[0] in docs
    ]
    labels = list(dict.fromkeys([*matched, "", *docs]))
    key = st.selectbox(
        tr("对照条目", "Compare with"),
        labels,
        format_func=lambda k: docs[k].splitlines()[0] if k else tr("独立新条目", "New entry"),
    )
    delta = compare_notice(body, docs.get(key, ""))
    lines(
        [
            (tr("日期线索", "Dates"), " / ".join(delta["dates"][:4]) or "—", False),
            (tr("涉及范围", "Scope"), " · ".join(delta["fields"][:6]) or "—", False),
            (tr("公告时间", "Notice"), " · ".join(delta["times"][:10]) or "—", True),
            (tr("原文时间", "Guide"), " · ".join(delta["existing"][:10]) or "—", False),
        ]
    )
    if key:
        affected = [str(row["id"]) for row in json.loads(FAQ.read_text()) if key in row["entries"]]
        if delta["new"]:
            note(
                tr("新出现的时间，请核对方向和生效日。", "New times. Verify direction and effective date. ")
                + " / ".join(delta["new"][:8])
            )
        if affected:
            st.caption(tr("需复核 FAQ 编号 ", "Review FAQ IDs ") + ", ".join(affected))
        with st.expander(tr("对比原文", "Compare original")):
            st.text(excerpt(docs[key]))
    name = st.text_input(tr("公开出处和标题", "Public source and title"), max_chars=100)
    try:
        code, item = notice_item(key, mask(name), body, now_sz().date())
    except ValueError:
        return
    if code in s.reviewed_entries:
        st.caption(tr("已经加入。", "Already added."))
        return
    confirm = st.checkbox(
        tr(
            "我已核对内容和个人信息，允许加入本会话。后续 AI 问答可能使用这段文字。",
            "Reviewed and safe for this session, including future AI questions.",
        ),
        key="approve_notice_" + code,
    )
    if st.button(
        tr("审核并测试检索", "Approve and test"), disabled=not confirm, type="primary", width="stretch"
    ):
        with st.spinner(tr("检查原有问题能否找齐证据…", "Testing evidence coverage…")):
            candidate, lost = gate(document, s.reviewed_entries.values(), item)
        hits = retrieve_document(
            candidate, (key + " " + name + " " + body[:90]).strip()[:400], source_limit=6
        )
        if lost or not any(review_id(code) in p.text for p in hits):
            st.error(
                tr(
                    "更新未通过检索测试，未保存。请调整关联或标题。",
                    "Update blocked. Check the link or title and try again.",
                )
            )
            for question, entry in sorted(lost):
                st.text(question + " · " + entry)
            return
        s.reviewed_entries[code] = item
        s.review_test = tr(
            "公告已加入本会话。检索测试通过，可从侧栏导出。",
            "Notice added to this session. Tests passed. Export from sidebar.",
        )
        s.notice_success = True
        st.rerun()


XILI_RELEASE = 3
