"""Guide-only shortcuts. Never request an embedding, a completion or a network search."""

from datetime import datetime
from html import escape
import json
import re
from zoneinfo import ZoneInfo

from campus_cards import card, lines, note, sources, switch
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


def shuttle_key(query, now):
    q = query.casefold()
    if not re.search(r"校车|班车|shuttle", q) or not re.search(
        r"几点|发车|末班|下一班|时刻|next|schedule|last|what time", q
    ):
        return None
    if re.search(r"周末|节假日|weekend|holiday", q):
        return "XC-SHUTTLE-003"
    if re.search(r"明天|后天|tomorrow|星期|周[一二三四五六日天]", q):
        return None
    if not re.search(r"工作日|weekday", q) and now.weekday() >= 5:
        return "XC-SHUTTLE-003"
    if re.search(r"龙岗\s*→\s*西丽|去西丽|回西丽|从龙岗|longgang\s*→\s*xili|from longgang|to xili", q):
        return "XC-SHUTTLE-001"
    if re.search(r"西丽\s*→\s*龙岗|去龙岗|回龙岗|从西丽|xili\s*→\s*longgang|from xili|to longgang", q):
        return "XC-SHUTTLE-002"


def focused_text(query, key, text, tr):
    if "REV-" in text:
        return ""
    q = query.casefold()
    body = steps(text)
    if key.startswith("XC-SHUTTLE-") and re.search("下一班|next|末班|last", q):
        from campus_plan import timetable

        now = datetime.now(ZoneInfo("Asia/Shanghai"))
        to_xili = re.search(
            r"龙岗\s*→\s*西丽|去西丽|回西丽|从龙岗|longgang\s*→\s*xili|from longgang|to xili", q
        )
        to_longgang = re.search(
            r"西丽\s*→\s*龙岗|去龙岗|回龙岗|从西丽|xili\s*→\s*longgang|from xili|to longgang", q
        )
        if bool(to_xili) == bool(to_longgang) or key != shuttle_key(q, now) or "6d" in q:
            return ""
        _, rows = timetable({key: text}, key.endswith("003"), bool(to_xili))
        if rows:
            times = [r[0] for r in rows]
            departure = times[-1] if re.search("末班|last", q) else next_departure(times, now)
            origin = tr("道远楼东", "Daoyuan East") if to_xili else tr("3、4 栋", "Bldgs 3 & 4")
            return (
                origin
                + " · "
                + (departure or tr("末班已过", "Last service has left"))
                + tr("（按表，余座待查）", " (scheduled, check seats)")
            )
    if key == "XC-SPORT-001" and re.search(r"健身房|gym", q):
        options = [
            ("3", r"3\s*栋|三栋|building 3", "3 栋楼下"),
            ("7B", r"7b", "7B 楼下"),
            ("5", r"5\s*栋|五栋|building 5", "5 栋小型"),
        ]
        selected = [(name, start) for name, pattern, start in options if re.search(pattern, q)]
        if len(selected) == 1 and re.search(r"几点|开放|开门|关门|hours|close|open", q):
            name, start = selected[0]
            line = next((x for x in body.splitlines() if x.startswith(start)), "")
            slots = periods(line)
            if slots and (name != "5" or "仅为住户记录" in line):
                prefix = (
                    tr("住户记录，待确认", "Resident report only")
                    if name == "5"
                    else tr("指南时段", "Guide hours")
                )
                return (
                    tr(name + " 栋", "Building " + name)
                    + " · "
                    + prefix
                    + "  "
                    + " / ".join(a + "–" + b for a, b in slots)
                )
    if key in ("XC-EXPRESS-001", "XC-FOOD-002") and re.search("取|在哪|哪里|where", q):
        west = bool(re.search(r"西区|west|7[bc]", q))
        east = bool(re.search(r"东区|east|[34] ?栋", q))
        if west == east:
            return ""
        if (
            key == "XC-EXPRESS-001"
            and re.search("快递|包裹|parcel", q)
            and "3 栋为东区收件点，7C 为西区收件点" in body
        ):
            return tr("快递收件点", "Parcel pickup") + " · " + ("7C" if west else "3")
        if (
            key == "XC-FOOD-002"
            and re.search("外卖|delivery", q)
            and "西区（7B/7C）可选择 7B" in body
            and "可选择 3 栋" in body
        ):
            return tr("外卖柜", "Food locker") + " · " + ("7B" if west else "3")
    return ""


def local_result(document, query, failed=False):
    sources = tuple(retrieve_document(document, query, source_limit=6))
    desired = shuttle_key(query, datetime.now(ZoneInfo("Asia/Shanghai")))
    if desired:
        sources = tuple(sorted(sources, key=lambda src: desired not in src.locations))
    return AnswerResult(
        "\n\n".join(excerpt(s.text) for s in sources[:3]),
        "guide",
        sources=sources,
        retrieval_query=query,
        reason_code="service_fallback" if failed else "guide_only",
    )


def show_hits(result, tr, english):
    import streamlit as st

    if result.reason_code == "service_fallback":
        st.warning(
            tr("本轮问答未完成，下面是指南原文。", "The AI request failed. Showing original guide matches.")
        )
    if not result.sources:
        st.info(
            tr("没找到对应条目，试试具体的地点或设施名。", "No match. Try a specific building or facility.")
        )
        return
    first = result.sources[0]
    focus = (
        focused_text(result.retrieval_query, first.locations[0], first.text, tr) if first.locations else ""
    )
    if focus:
        card(tr("指南速查 · 见原文 [1]", "Quick guide · See [1]"), focus)
    if english and not focus:
        available = {s.locations[0]: s.text for s in result.sources if s.locations}
        top = result.sources[0].locations[0]
        words = set(re.findall(r"[a-z]{3,}", result.retrieval_query.lower()))
        rows = [
            r
            for r in json.loads(FAQ.read_text(encoding="utf-8"))
            if r["entries"][0] == top and reading_note(r, available, True)
        ]
        if rows:
            row = max(
                rows, key=lambda r: len(words.intersection(re.findall(r"[a-z]{3,}", r["en"].lower())))
            )
            st.caption("Related FAQ · " + row["en"])
            st.write(reading_note(row, available, True))
    st.caption(
        tr(
            "相关原文 · 按匹配度排列，未生成 AI 答案",
            "Guide matches · Original Chinese, ranked by relevance",
        )
    )
    for i, s in enumerate(result.sources[:3], 1):
        title, origin, date = campus_source_details(s.text)
        name = title.partition(" ")[2] or title
        if i > 1:
            with st.expander(f"[{i}] {name}"):
                st.text(excerpt(s.text))
                st.caption(f"{origin} · {date}")
            continue
        st.markdown(
            f'<div class="guide-hit"><strong>[{i}] {escape(name)}</strong>'
            f"<div>{escape(excerpt(s.text))}</div><small>{escape(origin)} · {escape(date)}</small></div>",
            unsafe_allow_html=True,
        )


def _bus(entries, now, tr):
    import streamlit as st
    from campus_plan import timetable

    reverse = switch(
        tr("方向", "Direction"),
        tr(["西丽 → 龙岗", "龙岗 → 西丽"], ["Xili → Longgang", "Longgang → Xili"]),
        "bus_dir",
    )
    weekend = switch(
        tr("日期", "Day"),
        tr(["工作日", "周末及节假日"], ["Weekday", "Weekend / holiday"]),
        "bus_day",
        int(now.weekday() >= 5),
    )
    key, rows = timetable(entries, weekend, reverse)
    if not rows or "REV-" in entries[key]:
        note(
            tr(
                "时刻表有变动或补充。请核对下方原文，再看预约页面。",
                "Schedule under review. Check sources and the booking page.",
            )
        )
        st.text(excerpt(entries.get(key, "")))
        return [key]
    a, b = tr(("3、4 栋", "道远楼东"), ("Bldgs 3 & 4", "Daoyuan East"))
    if reverse:
        a, b = b, a
    nxt = next_departure([r[0] for r in rows], now)
    selected = next((r for r in rows if r[0] == nxt), rows[-1])
    card(
        tr(
            "按所选时刻表 · 下一班" if nxt else "按所选时刻表 · 末班已过",
            "Next scheduled departure" if nxt else "Last scheduled bus has left",
        ),
        selected[0] + "  →  " + selected[2],
        a + "     →     " + b + tr("  ·  预计抵达", "  ·  est. arrival"),
    )
    st.html(
        '<div class="xi-stops">' + "".join(f"<span>{escape(x)}</span>" for x in [a, "6D", b]) + "</div>"
    )
    st.html(
        '<div class="xi-table">'
        + "".join(
            f'<div class="{"active" if dep == nxt else ""}"><b>{dep}</b><span>{mid or tr("待核实", "Check")}</span><span>{arr}</span></div>'
            for dep, mid, arr in rows
        )
        + "</div>"
    )
    if weekend and not reverse:
        note(
            tr(
                "周末 6D 到站时间有两种记录，请向校区办公室核实。",
                "Weekend times for 6D disagree. Check with the campus office.",
            )
        )
    st.caption(
        tr(
            "节假日请手动切换。班次与余座以预约页为准。",
            "Select holidays manually. Verify times and seats when booking.",
        )
    )
    return [key, "XC-SHUTTLE-004"]


def _hours(entries, gym, now, tr):
    import streamlit as st

    key = "XC-SPORT-001" if gym else "XC-FOOD-001"
    text = entries.get(key, "")
    parts = steps(text).splitlines()
    slots = periods(parts[0]) if parts else []
    valid = (
        (len(parts) > 1 and periods(parts[1]) == slots and "7B" in parts[1] and "3 栋" in parts[0])
        if gym
        else (parts and all(x in parts[0] for x in ("3 栋", "7A", "早餐", "午餐", "晚餐")))
    )
    if not valid or len(slots) != 3 or "REV-" in text:
        note(tr("有补充资料，请核对时段。", "Review the latest notes below."))
        st.text(excerpt(text))
        return [key]
    if gym:
        selected = switch(
            tr("场馆", "Gym"),
            tr(["3 栋", "7B 栋", "5 栋"], ["Bldg 3", "Bldg 7B", "Bldg 5"]),
            "gym_location",
        )
        if selected == 2:
            report = next((x for x in parts if x.startswith("5 栋小型") and "仅为住户记录" in x), "")
            times = periods(report)
            if times:
                card(
                    tr("5 栋 · 住户记录", "Building 5 · Resident report"),
                    " – ".join(times[0]),
                    tr("小型健身房，开放时间待官方确认。", "Small gym. Hours are unconfirmed."),
                )
            note(tr("出发前请先核对楼下公告。", "Check the posted notice before visiting."))
            return [key]
    names = (
        tr(["上午", "下午", "晚上"], ["Morning", "Afternoon", "Evening"])
        if gym
        else tr(["早餐", "午餐", "晚餐"], ["Breakfast", "Lunch", "Dinner"])
    )
    area = (
        tr(
            ["3 栋楼下 · 官方时段", "7B 楼下 · 官方时段"][selected],
            ["Building 3 · Listed hours", "Building 7B · Listed hours"][selected],
        )
        if gym
        else tr("东区 3 栋  /  西区 7A 一楼", "East · Bldg 3   /   West · 7A, 1F")
    )
    stamp = now.hour * 60 + now.minute
    idx = next((i for i, (_, end) in enumerate(slots) if minutes(end) > stamp), None)
    active = idx is not None and minutes(slots[idx][0]) <= stamp
    if idx is None:
        headline = tr("今天的时段已结束", "Finished for today")
    elif active:
        headline = tr(names[idx] + "时段，至 " + slots[idx][1], names[idx] + " until " + slots[idx][1])
    else:
        headline = tr("下一场" if gym else "下一餐", "Up next") + "   " + slots[idx][0]
    card(
        tr("健身房开放安排", "Gym schedule") if gym else tr("今日供餐安排", "Dining schedule"),
        headline,
        area,
    )
    lines([(names[i], start + "  –  " + end, i == idx) for i, (start, end) in enumerate(slots)])
    if gym:
        note(
            tr(
                "3 栋住户记录与官方时段有出入，优先参考上方时段。",
                "Resident reports differ. Use the listed hours.",
            )
            if not selected
            else tr("7B 全天连续开放的说法尚未核实。", "Continuous opening at 7B is unconfirmed.")
        )
    else:
        st.caption(tr("节假日及各档口营业时间以现场为准。", "Hours may vary by stall and on holidays."))
        if idx is None:
            note(
                tr(
                    "错过晚饭了？可以叫外卖，先确认商家还在接单。",
                    "Missed dinner? Check which delivery options are still available.",
                )
            )
    return [key]


def _pickup(entries, tr):
    import streamlit as st

    west = switch(
        tr("取件区域", "Area"),
        tr(["东区 · 3 / 4", "西区 · 7B / 7C"], ["East · 3 / 4", "West · 7B / 7C"]),
        "pickup_zone",
        int(st.session_state.get("profile", {}).get("home") == "west"),
    )
    food, parcel = "XC-FOOD-002", "XC-EXPRESS-001"
    address = re.search("「([^」]+X栋[^」]+)」", steps(entries.get(food, "")))
    locker, point = ("7B", "7C") if west else ("3", "3")
    if (
        address
        and "西区（7B/7C）可选择 7B" in steps(entries[food])
        and "可选择 3 栋" in steps(entries[food])
        and "3 栋为东区收件点，7C 为西区收件点" in steps(entries.get(parcel, ""))
        and "REV-" not in entries[food] + entries[parcel]
    ):
        st.html(
            '<div class="xi-pair">'
            + "".join(
                f"<div><small>{name}</small><b>{value}</b><span>{desc}</span></div>"
                for name, value, desc in [
                    (tr("外卖", "Meals"), locker, tr("楼下外卖柜", "Food lockers")),
                    (tr("快递", "Parcels"), point, tr("快递收件点", "Parcel pickup")),
                ]
            )
            + "</div>"
        )
        st.caption(tr("复制下方定位到外卖 App", "Copy this location into your delivery app"))
        st.code(address[1].replace("X栋", locker + "栋"), language=None, wrap_lines=True)
        note(
            tr(
                "快递请填写实际宿舍楼和房间号，按取件通知前往收件点。",
                "Use your actual dorm address for parcels. Follow the pickup notice.",
            )
        )
    else:
        for k in (food, parcel):
            st.text(excerpt(entries.get(k, "")))
    return [food, parcel]


def _study(entries, tr, english):
    labels = tr(["日常自习", "通宵自习", "面试讨论"], ["Study", "Overnight", "Interviews"])
    idx = switch(tr("自习类型", "Study type"), labels, "study_type")
    row = next(r for r in json.loads(FAQ.read_text()) if r["id"] == 28 + idx)
    body = reading_note(row, entries, english)
    if body:
        card(
            labels[idx],
            tr(
                ["图书馆与共享空间", "2 栋图书馆一楼", "6A 研讨空间"],
                ["Shared spaces", "Building 2 · 1F", "6A seminar rooms"],
            )[idx],
            body,
        )
        if idx == 1:
            note(
                tr("插座位置因座位而异，别忘了带充电器。", "Power access varies by seat. Bring a charger.")
            )
    else:
        note(tr("原文已变动，请展开下方资料。", "Sources changed. Review the excerpts below."))
    return row["entries"]


def _faq(entries, tr, english):
    import streamlit as st

    rows = json.loads(FAQ.read_text(encoding="utf-8"))
    selected = st.selectbox(
        tr("筛选常见问题", "Find a question"),
        rows,
        format_func=lambda r: r["en" if english else "zh"],
        label_visibility="collapsed",
    )
    body = reading_note(selected, entries, english)
    if body:
        st.html(
            f'<div class="xi-answer"><small>{tr("指南摘要", "Guide summary")} · {selected["recorded"]}</small>'
            f"<p>{escape(body)}</p></div>"
        )
        if selected["supplement"] and not english:
            note(selected["source"] + " · " + selected["supplement"])
    else:
        note(tr("资料已更新，摘要待复核。", "The guide changed. Check the original text."))
    return selected["entries"]


def quick_access(document, tr, english):
    import streamlit as st

    with st.container(key="campus-quick"):
        for col, (key, icon, zh, en) in zip(st.columns(len(ACTIONS), gap="small"), ACTIONS):
            if not col.button(tr(zh, en), icon=f":material/{icon}:", key="quick_" + key, width="stretch"):
                continue

            @st.dialog(tr(zh, en), icon=f":material/{icon}:")
            def show(kind):
                entries = {p.locations[0]: p.text for p in document.passages if p.locations}
                now = datetime.now(ZoneInfo("Asia/Shanghai"))
                st.html(
                    f'<div class="xi-meta">XILI CAMPUS　 /　 {now:%m.%d　%H:%M} {tr("深圳时间", "Shenzhen")}</div>'
                )
                if kind == "bus":
                    keys = _bus(entries, now, tr)
                elif kind in ("gym", "food"):
                    keys = _hours(entries, kind == "gym", now, tr)
                elif kind == "pickup":
                    keys = _pickup(entries, tr)
                elif kind == "study":
                    keys = _study(entries, tr, english)
                else:
                    keys = _faq(entries, tr, english)
                sources(entries, keys, tr)

            show(key)


XILI_RELEASE = 3
