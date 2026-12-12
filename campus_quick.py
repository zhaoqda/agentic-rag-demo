"""Guide-only shortcuts. Never request an embedding, a completion or a network search."""
from datetime import datetime
from html import escape
import json
import re
from zoneinfo import ZoneInfo

from campus_faq import FAQ, reading_note
from campus_knowledge import campus_source_details
from grounding import AnswerResult
from rag_core import retrieve_document

CLOCK = r"(?:[01]?\d|2[0-3]):[0-5]\d"
ACTIONS = (
    ("bus", "directions_bus", "校车时刻", "Shuttle"),
    ("food", "restaurant", "食堂饭点", "Dining"),
    ("pickup", "inventory_2", "取件取餐", "Pickups"),
    ("study", "menu_book", "自习空间", "Study"),
    ("gym", "fitness_center", "健身房", "Gyms"),
    ("faq", "forum", "常见问题", "FAQs"),
)


def steps(text):
    return text.partition("answer_steps")[2].partition("\nsource")[0].strip(" ：:\n")


def departures(entries, weekend, reverse):
    key = "XC-SHUTTLE-" + ("003" if weekend else "001" if reverse else "002")
    body = steps(entries.get(key, ""))
    if weekend:
        direction = "龙岗 → 西丽" if reverse else "西丽 → 龙岗"
        times = re.findall(re.escape(direction) + rf"：[^。\n]*?({CLOCK})\s*始发", body)
    else:
        times = re.findall(rf"({CLOCK})\s*→\s*{CLOCK}\s*→\s*{CLOCK}", body)
    return key, sorted(set(times), key=minutes)


def minutes(clock):
    h, m = clock.split(":")
    return int(h) * 60 + int(m)


def next_departure(times, now):
    return next((t for t in times if minutes(t) > now.hour * 60 + now.minute), None)


def periods(body):
    return re.findall(rf"({CLOCK})\s*[–—-]\s*({CLOCK})", body)


def excerpt(text):
    """Keep qualifications and attributed notes with the primary passage."""
    body = steps(text)
    if not body:
        return text
    caveat = text.partition("\ncaveats")[2].strip(" ：:\n")
    notes = [line for line in caveat.splitlines() if " | " not in line]
    body = re.sub(r"\n(?=[，。；）])|(?<=[（])\n", "", body)
    return "\n".join([body, *notes])


def local_result(document, query, failed=False):
    sources = tuple(retrieve_document(document, query, source_limit=6))
    return AnswerResult("\n\n".join(excerpt(s.text) for s in sources[:3]),
                        "guide", sources=sources, retrieval_query=query,
                        reason_code="service_fallback" if failed else "guide_only")


def show_hits(result, tr, english):
    import streamlit as st
    if result.reason_code == "service_fallback":
        st.warning(tr("本轮问答未完成，下面是指南原文。", "The AI request failed. Showing original guide matches."))
    if not result.sources:
        st.info(tr("没找到对应条目，试试具体的地点或设施名。", "No match. Try a specific building or facility."))
        return
    if english:
        available = {s.locations[0]: s.text for s in result.sources if s.locations}
        top = result.sources[0].locations[0]
        words = set(re.findall(r"[a-z]{3,}", result.retrieval_query.lower()))
        rows = [r for r in json.loads(FAQ.read_text(encoding="utf-8"))
                if r["entries"][0] == top and reading_note(r, available, True)]
        if rows:
            row = max(rows, key=lambda r: len(words.intersection(re.findall(r"[a-z]{3,}", r["en"].lower()))))
            st.caption("Related FAQ · " + row["en"])
            st.write(reading_note(row, available, True))
    st.caption(tr("相关原文 · 按匹配度排列，未生成 AI 答案", "Guide matches · Original Chinese, ranked by relevance"))
    for i, s in enumerate(result.sources[:3], 1):
        title, origin, date = campus_source_details(s.text)
        name = title.partition(" ")[2] or title
        if i > 1:
            with st.expander(f"[{i}] {name}"):
                st.text(excerpt(s.text))
                st.caption(f"{origin} · {date}")
            continue
        st.markdown(f'<div class="guide-hit"><strong>[{i}] {escape(name)}</strong>'
                    f'<div>{escape(excerpt(s.text))}</div><small>{escape(origin)} · {escape(date)}</small></div>',
                    unsafe_allow_html=True)


def _bus(entries, now, tr):
    import streamlit as st
    reverse = st.radio(tr("方向", "Route"), [False, True], horizontal=True,
                       format_func=lambda r: tr("龙岗 → 西丽", "Longgang → Xili") if r else tr("西丽 → 龙岗", "Xili → Longgang"))
    weekend = st.radio(tr("时刻表", "Schedule"), [False, True], index=int(now.weekday() >= 5), horizontal=True,
                       format_func=lambda w: tr("周末及节假日", "Weekends & holidays") if w else tr("工作日", "Weekdays"))
    key, times = departures(entries, weekend, reverse)
    if times:
        origin = tr("道远楼东", "Daoyuan East") if reverse else tr("3、4 栋", "Buildings 3 & 4")
        next_time = next_departure(times, now)
        st.metric(tr(f"按所选时刻表 · {origin} 下一班", f"Next from {origin} on this schedule"),
                  next_time or tr("今天已无后续班次", "No later departures"))
        if len(times) > 1 or not next_time:
            st.write(tr("全部班次　", "Departures　") + "　 · 　".join(times))
        if weekend and not reverse:
            st.warning(tr("6D 预计到站时间有冲突，请向校区办公室核实。", "Conflicting times for 6D. Confirm with the campus office."))
    else:
        st.info(tr("时刻表有变，请查看原文。", "Check the original timetable below."))
    st.caption(tr("默认按星期选择，节假日需手动切换。请以预约页为准，不显示余座。",
                  "Select holidays manually. Check the booking page for changes and seats."))
    return [key]


def _hours(entries, gym, now, tr):
    import streamlit as st
    key = "XC-SPORT-001" if gym else "XC-FOOD-001"
    lines = steps(entries.get(key, "")).splitlines()
    slots = periods(lines[0]) if lines else []
    if gym and (len(lines) < 2 or periods(lines[1]) != slots or "7B" not in lines[1] or "3 栋" not in lines[0]):
        slots = []
    if not gym and (not lines or not all(x in lines[0] for x in ("3 栋", "7A", "早餐", "午餐", "晚餐"))):
        slots = []
    if len(slots) == 3:
        st.write(tr("**3 栋、7B 栋 · 官方时段**", "**Buildings 3 & 7B · Listed hours**") if gym else
                 tr("**东区 3 栋 · 西区 7A 栋一楼**", "**East · Building 3 / West · Building 7A, 1F**"))
        for index, (start, end) in enumerate(slots):
            active = minutes(start) <= now.hour * 60 + now.minute < minutes(end)
            label = tr(["上午", "下午", "晚上"], ["Morning", "Afternoon", "Evening"]) if gym else tr(
                ["早餐", "午餐", "晚餐"], ["Breakfast", "Lunch", "Dinner"])
            st.write(f"{label[index]}　 **{start} – {end}**" + (tr("　· 当前时段", " · Current slot") if active else ""))
        if gym:
            st.caption(tr("3 栋住户记录和官方时段有出入。5 栋仅有住户记录，请看原文。",
                          "Resident reports differ for Building 3. Building 5 is resident-reported only."))
    else:
        st.text(steps(entries.get(key, "")))
    st.caption(tr("仅供计划，临时调整以现场公告为准。", "Scheduled hours only. Check posted notices for changes."))
    return [key]


def _pickup(entries, tr):
    import streamlit as st
    west = st.radio(tr("住在哪边？", "Residence"), [False, True], horizontal=True,
                    format_func=lambda w: tr("西区", "West") if w else tr("东区", "East"))
    food, parcel = "XC-FOOD-002", "XC-EXPRESS-001"
    address = re.search("「([^」]+X栋[^」]+)」", steps(entries.get(food, "")))
    locker, point = ("7B", "7C") if west else ("3", "3")
    if (address and "西区（7B/7C）可选择 7B" in steps(entries[food]) and "可选择 3 栋" in steps(entries[food])
            and "3 栋为东区收件点，7C 为西区收件点" in steps(entries.get(parcel, ""))):
        st.write(tr(f"外卖去 **{locker} 栋**，快递去 **{point} 栋**。",
                    f"Food lockers in **Building {locker}** · Parcels in **Building {point}**."))
        st.caption(tr("复制到外卖 App 搜索", "Copy into your delivery app"))
        st.code(address[1].replace("X栋", locker + "栋"), language=None, wrap_lines=True)
    else:
        for key in (food, parcel):
            st.text(steps(entries.get(key, "")))
    return [food, parcel]


def quick_access(document, tr, english):
    import streamlit as st

    @st.dialog(tr("西丽速查", "Campus guide"))
    def show(kind, title):
        entries = {p.locations[0]: p.text for p in document.passages if p.locations}
        now = datetime.now(ZoneInfo("Asia/Shanghai"))
        st.caption(f"{title}  ·  {now:%m/%d  %H:%M}  {tr('深圳时间', 'Shenzhen time')}")
        if kind == "bus":
            keys = _bus(entries, now, tr)
        elif kind in ("gym", "food"):
            keys = _hours(entries, kind == "gym", now, tr)
        elif kind == "pickup":
            keys = _pickup(entries, tr)
        elif kind == "study":
            keys = ["XC-STUDY-001", "XC-SPACE-001", "XC-SPACE-002"]
            rows = json.loads(FAQ.read_text(encoding="utf-8"))
            notes = [reading_note(row, entries, english) for row in rows if row["id"] in (28, 29, 30)]
            if len(notes) == 3 and all(notes):
                for label, note in zip(tr(["日常自习", "通宵自习", "面试与讨论"], ["Study", "Overnight", "For interviews"]), notes):
                    st.markdown(f"**{label}**")
                    st.write(note)
            else:
                for key in keys:
                    st.text(excerpt(entries.get(key, "")))
        else:
            rows = json.loads(FAQ.read_text(encoding="utf-8"))
            row = st.selectbox(tr("输入关键词或选择问题", "Type to filter questions"), rows,
                               format_func=lambda r: r["en" if english else "zh"])
            keys = row["entries"]
            note = reading_note(row, entries, english)
            if note:
                st.caption(tr("指南摘要", "Guide summary") + " · " + row["recorded"])
                st.text(note)
                if not english and row["supplement"]:
                    st.caption(row["source"])
                    st.text(row["supplement"])
            else:
                st.info(tr("原文已变更，摘要待复核。", "The sources changed. This summary needs review."))
                for key in keys:
                    st.text(excerpt(entries.get(key, "")))
        for key in keys:
            if key in entries:
                title, origin, date = campus_source_details(entries[key])
                with st.expander(tr("查看来源", "Source") + f" · {title}"):
                    st.text(entries[key])

    with st.container(key="campus-quick"):
        for col, (key, icon, zh, en) in zip(st.columns(len(ACTIONS), gap="small"), ACTIONS):
            if col.button(tr(zh, en), icon=f":material/{icon}:", key="quick_" + key, width="stretch"):
                show(key, tr(zh, en))


XILI_RELEASE = 3
