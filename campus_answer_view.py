"""Presentation only. Never rewrite the stored answer, evidence or citation map."""
from html import escape
import re

XILI_RELEASE = 3

_CLOCK = r"(?:[01]?\d|2[0-3]):[0-5]\d"
_SPAN = rf"{_CLOCK}\s*[–—-]\s*{_CLOCK}"
_TRIPLE = re.compile(rf"(?P<a>{_SPAN})(?:、|, | / )(?P<b>{_SPAN})(?:、| and | / )(?P<c>{_SPAN})")
_MEALS = re.compile(
    rf"(?P<a>早餐为\s*{_SPAN}|breakfast\s+{_SPAN})[,，] *"
    rf"(?P<b>午餐\s*{_SPAN}|lunch\s+{_SPAN})(?:，| and )"
    rf"(?P<c>晚餐\s*{_SPAN}|dinner\s+{_SPAN})", re.I)
_LABEL = re.compile(r"^([^：:\n。！？]{1,32})(?:：\s*|: +)(.+)$", re.S)
_CITE = re.compile(r"\s*\[(?:来源|Source\s*)(\d+)\]$")
_HINT = re.compile(r"未确认|未获|未核实|未写明|待核实|不能确认|有出入|有差异|尚待|没有可靠|暂无统一|"
                   r"unconfirmed|unverified|does not confirm|not confirmed|may vary|different hours", re.I)
_RESIDENT = re.compile(
    r"住户(?:记录|经验|对|反馈|反映|提到|称)|同学转述|"
    r"\bresidents?\s+(?:also |have )?(?:reports?|recalls?|give|seen|say)\b", re.I)
_TOKEN = re.compile(rf"(?<!\d)(?:{_SPAN}|{_CLOCK}|24:00)(?!\d)|"
                    r"(?<![\d.,])\d+(?:,\d{3})*(?:\.\d+)?\s*(?:[wW]\b|瓦|元|小时|hours?\b)|"
                    r"(?:(?<![A-Za-z0-9])\d+[A-E](?![A-Za-z0-9])(?:\s*栋)?|\bBuildings?\s+\d+[A-Za-z]?\b|(?<!\d)\d+[A-Za-z]?\s*(?:号?栋|楼|层))", re.I)


def inline(text):
    safe = escape(text)
    safe = re.sub(r"\*\*([^*\n]+)\*\*", r"<strong>\1</strong>", safe)
    return _TOKEN.sub(r'<b class="xa-fact">\g<0></b>', safe)


def _ref(number, sources, en):
    if not 1 <= number <= len(sources):
        return ""
    web = bool(sources[number - 1].url)
    kind = ("Web" if en else "网页") if web else ("Guide" if en else "指南")
    return (f'<span class="xa-ref{" xa-web" if web else ""}" '
            f'title="{kind} [{number}]">{kind} [{number}]</span>')


def _periods(text):
    # Convert only a complete three-slot sequence. No inferred labels or hours.
    for pattern in (_MEALS, _TRIPLE):
        m = pattern.search(text)
        if not m or text[m.end():].strip() not in ("", "。", "."):
            continue
        prefix = text[:m.start()].rstrip(" ：:,，")
        if pattern is _MEALS:
            prefix = re.sub(r"的$| serve$", "", prefix)
        cells = []
        for value in m.groups():
            time = re.search(_SPAN, value)
            name = value[:time.start()].strip().removesuffix("为")
            label = f'<span>{escape(name)}</span>' if name else ""
            cells.append(f'<div>{label}<b>{escape(time[0])}</b></div>')
        prefix = re.sub(r"时段为$", "时段", prefix)
        return prefix, '<div class="xa-slots">' + "".join(cells) + '</div>'
    return text, ""


def _guide_parts(text):
    # Chinese and English guide summaries have ordinary sentence boundaries.
    # Split only at a full stop, never inside a decimal or a clock time.
    return [s.strip() for s in re.split(r"(?<=。)(?![」”])|(?<=[a-z0-9]\.) +(?=[A-Z])", text)
            if s.strip()]


def _row(text, ref="", lead=False, en=False, guide=False):
    label, body = "", text
    if not guide and (m := _LABEL.match(text)):
        label, body = m[1], m[2]
    if guide and lead and (m := re.fullmatch(r"(.+?) · (.+?)  (.+)", text)):
        if m[2] in ("指南时段", "Guide hours"):
            body = m[1] + (" · Opening hours  " if en else " · 开放时间  ") + m[3]
        else:
            label, body = m[2], m[1] + "  " + m[3]
    body, slots = _periods(body)
    # A single verified claim can be a long paragraph. Emphasize its opening
    # sentence without detaching the remainder from its one citation.
    continuation = ""
    if lead and not guide and not slots:
        split = re.search(r"(?<=。)(?![」”])(?=.)|(?<=[a-z0-9]\.) +(?=[A-Z])", body)
        if split:
            continuation = body[split.end():]
            body = body[:split.start()]
    resident = bool(_RESIDENT.search(text))
    caution = bool(_HINT.search(text))
    classes = "xa-row" + (" xa-lead" if lead else "")
    if not lead and (resident or caution):
        classes += " xa-aside" if caution else " xa-record"
        if not label:
            label = (("Resident report" if en else "住户记录") if resident
                     else ("Check first" if en else "需留意"))
    if label:
        head = f'<div class="xa-label">{inline(label)}</div>'
    else:
        head = ""
    content = inline(body)
    if continuation:
        content += f'<span class="xa-continuation">{inline(continuation)}{ref}</span>'
        ref = ""
    return (f'<div class="{classes}">{head}<div class="xa-body">{content}'
            f'{ref}</div>{slots}</div>')


def _guide(result, en):
    main, _, extra = result.answer.strip().partition("\n\n")
    parts = _guide_parts(main)
    # Promote explicit fee terms only for a standalone pricing question.
    query = result.retrieval_query
    if re.search(r"收费|免费|free\b|fees?\b", query, re.I) and not re.search(
            r"哪里|在哪|怎么|where|how|weights", query, re.I):
        for i, sentence in enumerate(parts):
            if re.match(r"用电按", sentence):
                parts.insert(0, parts.pop(i))
                break
    refs = "".join(f'<span class="xa-ref">[{i}]</span>' for i in range(1, len(result.sources)+1))
    badge = "Guide summary" if en else "指南摘要"
    rows = [f'<div class="xa-meta"><span>{badge}</span>{refs}</div>']
    grouped = []
    for part in parts:
        if len(grouped) > 1 and _RESIDENT.search(grouped[-1]) and (
                _RESIDENT.search(part) or part.startswith("Its official status")):
            grouped[-1] += (" " if en else "") + part
        else:
            grouped.append(part)
    for i, part in enumerate(grouped):
        rows.append(_row(part, lead=i == 0, en=en, guide=True))
    if extra:
        label, sep, detail = extra.partition(" · ")
        if not sep:
            rows.append(_row(extra, en=en, guide=True))
        else:
            items = re.split(r"(?=[①-⑩])", detail)
            lines = "".join(f'<div class="xa-body">{inline(s.strip())}</div>'
                            for s in items if s.strip())
            style = "xa-record" if label == "住户记录" else "xa-aside"
            rows.append(f'<div class="xa-row {style}"><div class="xa-label">{escape(label)}</div>{lines}</div>')
    return "".join(rows)


def _generated(result, en):
    rows = []
    # Preserve the displayed, compact numbering, even when retrieval order differs.
    for i, part in enumerate(re.split(r"(?<=\])\n\n", result.answer.strip())):
        citation = _CITE.search(part)
        ref = _ref(int(citation[1]), result.sources, en) if citation and len(citation[1]) < 5 else ""
        body = part[:citation.start()] if ref else part
        rows.append(_row(body, ref, lead=i == 0, en=en))
    return "".join(rows)


def comparison_label(checks, en=False):
    conflicts = [c.field if en else c.zh for c in checks if c.conflict]
    if not conflicts:
        return "Cross-check sources" if en else "多文档核对"
    return ("Records differ · " if en else "记录有差异 · ") + (" / " if en else "、").join(conflicts)


def answer_html(result, en=False):
    if result.status == "guide" and result.reason_code == "matched_guide_note":
        content = _guide(result, en)
    elif result.status == "answered":
        content = _generated(result, en)
    else:
        raise ValueError("Only display accepted claims or matched notes")
    return f'<div class="campus-answer">{content}</div>'
