"""User-invoked actions. The model never selects a network endpoint or writes a profile."""

from datetime import timedelta, time
import os
import re
import streamlit as st

from campus_cards import card, lines, note, sources, switch
from campus_live import maps, fresh, snapshot, outdoor_tip
from campus_personal import FIELDS, clean, extract, clarify
from campus_plan import now_sz, parse_trip, plan, calendar_file, metro_backup
from campus_quick import periods, steps, minutes

_JS = """
export default function({data,setStateValue}) {
 if(!data || data.action==='idle') return;
 const key = 'xili.preferences.v1';
 try {
   if(data.action==='clear') localStorage.removeItem(key);
   if(data.action==='save') localStorage.setItem(key,JSON.stringify(data.profile));
   const saved = localStorage.getItem(key);
   if(data.action==='load' && !saved) return;
   setStateValue('synced', {id:data.id,profile:JSON.parse(saved||'{}')});
 } catch {setStateValue('synced',{id:data.id,error:true})}
}
"""


def memory_sync(tr):
    s = st.session_state
    s.setdefault("profile", {})
    s.setdefault("mem_op", {"id": 0, "action": "load"})
    with st.sidebar:
        component = st.components.v2.component("xili_saved_choices", js=_JS)
        value = component(data=s.mem_op, key="xili_preferences", height=1, on_synced_change=lambda: None)
        synced = value.synced
        if isinstance(synced, dict) and synced.get("id") == s.mem_op["id"]:
            s.mem_op = {
                "id": s.mem_op["id"],
                "action": "idle",
                "request": s.mem_op.get("request", s.mem_op.get("action")),
            }
            if synced.get("error"):
                st.caption(
                    tr(
                        "浏览器存储不可用。只能在本次会话使用偏好，请在浏览器中清理站点数据。",
                        "Storage unavailable. Session only. Clear site data in your browser if needed.",
                    )
                )
            elif s.get("mem_seen") != synced["id"]:
                s.mem_seen = synced["id"]
                saved = clean(synced.get("profile"))
                s.persist = bool(saved)
                if s.mem_op["request"] == "load":
                    s.profile = saved


def _save(profile, persist):
    s = st.session_state
    s.profile = clean(profile)
    s.persist = persist and bool(s.profile)
    s.mem_op = {
        "id": s.mem_op["id"] + 1,
        "action": "save" if s.persist else "clear",
        "profile": s.profile if s.persist else {},
    }
    s.pop("proposed", None)
    s.pop("pickup_zone", None)
    s.pop("preview_flow", None)
    st.rerun()


def _profile(tr, en):
    s = st.session_state
    values = {**s.profile, **s.get("proposed", {})}
    if s.get("proposed"):
        note(
            tr("从刚才的描述中识别出这些偏好，确认后才会使用。", "Review these suggestions before saving.")
        )
    st.caption(
        tr(
            "只记这些选项。相关偏好会参与检索和模型问答，明确指定的地点优先。请勿填写房号。",
            "Only these choices are saved. Relevant preferences can accompany AI questions. Explicit locations win.",
        )
    )
    picked = {}
    for k, field in FIELDS.items():
        opts = ["", *field[2]]
        picked[k] = st.selectbox(
            field[int(en)],
            opts,
            index=opts.index(values.get(k, "")),
            format_func=lambda v, f=field: f[2][v][int(en)] if v else tr("不指定", "No preference"),
            key="pref_" + k,
        )
    persist = st.checkbox(
        tr("在此浏览器记住，下次打开时恢复", "Remember in this browser"), value=s.get("persist", False)
    )
    st.caption(
        tr(
            "共享设备请勿勾选。清除偏好不会删除已有对话。",
            "Avoid on shared devices. Deleting preferences does not erase chat.",
        )
    )
    if st.button(tr("保存偏好", "Save choices"), type="primary", width="stretch"):
        _save(picked, persist)
    if st.button(tr("清除所有偏好", "Forget all choices"), width="stretch"):
        _save({}, False)


def _fetch(tr, now):
    s = st.session_state
    amap = bool(os.getenv("AMAP_WEB_KEY", "").strip())
    st.caption(
        tr(
            "仅发送西丽公共区域坐标至 Open-Meteo，"
            + ("并向高德查道路和商户。" if amap else "未配置高德服务，可打开地图查路线。"),
            "Uses public Xili coordinates with Open-Meteo. "
            + ("Amap supplies road and listing data." if amap else "Use map links for routes."),
        )
    )
    if st.button(
        tr("更新周边数据", "Refresh area data"), icon=":material/refresh:", key="live_sync", width="stretch"
    ):
        with st.spinner(tr("正在更新…", "Updating…")):
            s.nearby = snapshot(now, amap)
    return s.nearby if fresh(s.get("nearby"), now) else {}


def _local(entries, tr, now, kind):
    s = st.session_state
    area = s.profile.get("home")
    data = _fetch(tr, now)
    obs = data.get("weather")
    if obs:
        card(
            tr("西丽附近 · 天气估算", "Xili area · Estimate"),
            f"{obs['temp']:g} °C",
            outdoor_tip(data, now, None, tr),
        )
        st.caption(f"{obs['time']:%m-%d %H:%M} · [Open-Meteo](https://open-meteo.com/)")
    elif data:
        note(tr("暂时拿不到有效天气数据。请稍后刷新。", "Weather unavailable. Refresh later."))
    elif s.get("nearby"):
        note(tr("缓存已过期，请刷新。", "Snapshot expired. Refresh to update."))
    text = entries.get("XC-FOOD-001", "")
    slots = periods(steps(text))
    if len(slots) == 3 and "REV-" not in text:
        n = now.hour * 60 + now.minute
        active = next(((a, b) for a, b in slots if minutes(a) <= n < minutes(b)), None)
        loc = tr(
            "西区 7A 一楼"
            if area == "west"
            else "东区 3 栋"
            if area == "east"
            else "东区 3 栋 / 西区 7A 一楼",
            "West · 7A" if area == "west" else "East · 3" if area == "east" else "East · 3 / West · 7A",
        )
        if active:
            detail = tr("按指南供应至 ", "Listed until ") + active[1]
            detail += {
                "light": tr(" · 可看看环球轻食", " · Consider light meals"),
                "value": tr(" · 比较小碗菜和面食的价格", " · Compare noodles and small plates"),
            }.get(s.profile.get("meal"), "")
            title = loc
        else:
            title = tr("已过饭点，先查外卖", "Outside meal hours")
            detail = tr("下单前确认还在营业。", "Check hours before ordering.")
            if area:
                detail += tr(" 取餐柜在 ", " Locker · ") + ("7B" if area == "west" else "3")
        card(tr(f"深圳 {now:%H:%M} · 食堂", f"Shenzhen {now:%H:%M} · Dining"), title, detail)
    if data.get("road"):
        st.caption(tr("高德 · 留仙大道路况", "Amap · Liuxian Ave") + f" · {data['at']:%H:%M}")
        st.text(data["road"])
    if data.get("places"):
        st.caption(tr("高德商户 · 公示时间不代表实时营业", "Amap listings · Check before visiting"))
        for name, address, hours in data["places"]:
            st.link_button(name, maps(name))
            st.text(address + " " + hours)
    if data and "road" in data and (not data["road"] or not data.get("places")):
        st.caption(tr("部分高德数据不可用。", "Some Amap results unavailable."))
    for label, query in [
        (tr("长岭陂附近餐饮", "Food near Changlingpi"), "长岭陂地铁站 美食"),
        (tr("长岭陂地铁站 A2 口", "Changlingpi A2"), "长岭陂地铁站A2口"),
    ]:
        st.link_button(label + " ↗", maps(query), width="stretch")
    sources(entries, ["XC-FOOD-001", "XC-FOOD-002", "XC-FOOD-005"], tr)


def _planner(entries, tr, now, setup):
    s = st.session_state
    reverse = switch(
        tr("出发地", "Route"),
        tr(["西丽 → 龙岗", "龙岗 → 西丽"], ["Xili → Longgang", "Longgang → Xili"]),
        "plan_route",
        int(setup.get("reverse", False)),
    )
    c1, c2 = st.columns(2)
    day = c1.date_input(
        tr("出发日期", "Travel date"),
        setup.get("day", now.date() + timedelta(days=1)),
        min_value=now.date(),
        key="plan_day",
    )
    target = c2.time_input(
        tr("最迟到达目的地", "Arrive by"), setup.get("target") or time(9), step=300, key="plan_target"
    )
    if setup and not setup.get("target"):
        st.caption(tr("未识别到到达时间，请手动选择。", "Set the arrival time above."))
    weekend = switch(
        tr("选择班次表", "Schedule"),
        tr(["工作日", "周末及节假日"], ["Weekday", "Weekend / holiday"]),
        "sched_" + day.isoformat(),
        int(day.weekday() >= 5),
    )
    if not reverse:
        meal = st.checkbox(
            tr("先在西丽吃早餐 · 15 分钟", "Breakfast at Xili · 15 min"),
            value=setup.get("breakfast", True),
            key="plan_eat",
        )
    else:
        meal = False
    with st.expander(tr("调整步行与准备时间", "Adjust walking and prep time")):
        walk = st.slider(tr("步行到始发站（分钟）", "Walk to first stop (min)"), 1, 60, 10)
        prep = st.slider(tr("起床后准备（分钟）", "Get ready (min)"), 5, 90, 20, 5)
        buffer = st.slider(tr("到站后预留（分钟）", "Time after arrival (min)"), 0, 90, 15, 5)
    p = plan(
        entries,
        now,
        day,
        target,
        reverse=reverse,
        breakfast=meal,
        weekend=weekend,
        walk=walk,
        prep=prep,
        buffer=buffer,
    )
    if p.events:
        timing = dict(p.events)
        loc = tr("道远楼东", "Daoyuan East") if reverse else tr("3、4 栋", "Bldgs 3 & 4")
        labels = tr(
            dict(
                wake="起床",
                eat="早餐",
                leave="步行出发",
                depart=loc + " 乘车",
                arrive="预计到站",
                target="目标时间",
            ),
            dict(
                wake="Wake up",
                eat="Breakfast",
                leave="Start walking",
                depart="Board · " + loc,
                arrive="Est. arrival",
                target="Arrive by",
            ),
        )
        card(
            tr("建议班次 · 需自行预约", "Suggested bus · Booking required"),
            timing["depart"].strftime("%H:%M") + "  →  " + timing["arrive"].strftime("%H:%M"),
            tr(
                f"预计步行 {walk} 分钟，提前 5 分钟候车。",
                f"Allow {walk} minutes on foot and 5 minutes to board.",
            ),
        )
        if p.breakfast_skipped:
            note(
                tr(
                    "食堂时段或剩余时间不够，建议提前准备早餐。",
                    "No time for a canteen breakfast. Pack something in advance.",
                )
            )
        if "wake" not in timing:
            note(tr("准备时间不足，只适合已准备好出门的情况。", "Only works if you are already ready."))
        lines([(labels[code], at.strftime("%H:%M"), code == "depart") for code, at in p.events])
        st.download_button(
            tr("下载日历行程", "Download calendar event"),
            calendar_file(p, reverse, now).encode(),
            "xili-trip.ics",
            "text/calendar",
            width="stretch",
            on_click="ignore",
        )
    else:
        note(
            {
                "late": tr("所选时刻表没有能按时到达的班次。", "No suitable shuttle for this deadline."),
                "verify": tr("时刻表待核实，暂不推算。", "Check the revised timetable before planning."),
                "past": tr("目标时间已过，请调整日期或时间。", "The deadline has passed."),
            }[p.reason]
        )
    if p.reason != "past":
        with st.expander(
            tr("备选路线 · 地铁 / 打车", "Alternative · Metro or taxi"), expanded=not p.events
        ):
            fallback = None if reverse else metro_backup(entries, day, target, buffer)
            if fallback:
                depart, duration = fallback
                st.write(
                    tr(
                        f"5 号线换 14 号线 · 指南估算全程约 {duration} 分钟。",
                        f"Line 5 to Line 14 · The guide estimates {duration} minutes.",
                    )
                )
                if depart > now:
                    st.caption(
                        tr(
                            f"预留 {buffer} 分钟，建议 {depart:%H:%M} 前出发。请先核实首末班和实际耗时。",
                            f"With {buffer} min to spare, leave by {depart:%H:%M}. Verify service and travel times.",
                        )
                    )
                else:
                    note(tr("按指南估算，地铁可能来不及。", "The metro may be too late."))
            else:
                st.caption(tr("请先查换乘和实际耗时。", "Check connections and travel times first."))
            dest = "深圳大学城国际校区一期" if reverse else "香港中文大学深圳道远楼"
            st.link_button(
                tr("在高德查看目的地", "Destination on Amap") + " ↗", maps(dest), width="stretch"
            )
    if weekend and not reverse:
        note(
            tr("6D 时间存在冲突，按 3、4 栋始发计算。", "Conflicting 6D times. Plan from Buildings 3 & 4.")
        )
    st.caption(
        tr(
            "节假日手动选表。到站为估算，未查询余座。",
            "Select holidays manually. Times are estimates. Seats unverified.",
        )
    )
    with st.expander(tr("查天气与路况", "Weather and traffic")):
        data = _fetch(tr, now)
        if data:
            tip = outdoor_tip(data, now, dict(p.events).get("leave"), tr)
            st.write(tip or tr("暂无对应时段的天气数据。", "No forecast for this time."))
            st.caption("[Open-Meteo](https://open-meteo.com/)")
            if data.get("road"):
                st.text(tr("当前留仙大道路况 · ", "Liuxian Ave now · ") + data["road"])
    sources(
        entries,
        [p.key, "XC-SHUTTLE-004"]
        + (["XC-FOOD-001"] if meal else [])
        + ([] if reverse or p.reason == "past" else ["XC-TRAFFIC-001"]),
        tr,
    )


def tool_panel(doc, tr, en):
    s = st.session_state
    if s.pop("notice_success", False):
        st.success(s.review_test)
    entries = {p.locations[0]: p.text for p in doc.passages if p.locations}
    tools = [
        ("trip", "route", tr("规划行程", "Plan trip")),
        ("near", "partly_cloudy_day", tr("此刻西丽", "Nearby")),
        ("mem", "tune", tr("我的偏好", "Profile")),
        ("scan", "document_scanner", tr("读公告", "Notices")),
    ]
    with st.container(key="xili-tools"):
        for col, (code, icon, label) in zip(st.columns(4), tools):
            if col.button(label, icon=f":material/{icon}:", key="open_" + code, width="stretch"):
                if code == "trip":
                    s.pop("plan_setup", None)
                s.show_tool = code
    active = s.pop("show_tool", None)
    if not active:
        return
    _, icon, title = next(row for row in tools if row[0] == active)

    @st.dialog(title, icon=f":material/{icon}:", on_dismiss="rerun")
    def view():
        now = now_sz()
        if active == "trip":
            _planner(entries, tr, now, s.get("plan_setup", {}))
        elif active == "near":
            _local(entries, tr, now, active)
        elif active == "mem":
            _profile(tr, en)
        else:
            from campus_notices import notice_dialog

            notice_dialog(doc, tr, en)

    view()


def route(query, profile, en, tr, last=""):
    """Deterministic tools are resolved before any request or model approval."""
    s = st.session_state
    candidate = {k: v for k, v in extract(query).items() if profile.get(k) != v}
    if candidate:
        s.proposed = candidate
    if candidate and not re.search(
        r"[?？]|请问|怎么|哪里|在哪|几点|推荐|如何|what|where|when", query, re.I
    ):
        s.show_tool = "mem"
        st.rerun()
    trip = parse_trip(query, now_sz())
    if trip:
        s.plan_setup = trip
        s.show_tool = "trip"
        st.rerun()
    if re.search(
        r"现在.*(吃|餐|天气|下雨)|天气怎么样|要带伞|今天.*下雨|吃什么.*现在|weather (now|today)|eat (now|right now)",
        query,
        re.I,
    ) and not re.search("龙岗|longgang", query, re.I):
        s.show_tool = "near"
        st.rerun()
    info = clarify(query, profile, en)
    if info:
        s.clarifying = (query, *info)
        st.rerun()


def pending_choice(tr):
    s = st.session_state
    if "proposed" in s and st.button(
        tr("确认识别到的个人偏好", "Review suggested preferences"), key="review_pref"
    ):
        s.show_tool = "mem"
        st.rerun()
    if "clarifying" not in s:
        return None
    question, prompt, choices = s.clarifying
    with st.container(border=True):
        st.caption(question)
        st.write(prompt)
        for col, choice in zip(st.columns(len(choices)), choices):
            if col.button(choice, key="clarify_" + choice, width="stretch"):
                s.pop("clarifying")
                return question + " · " + choice
        if st.button(tr("取消追问", "Cancel"), key="cancel_clarify"):
            s.pop("clarifying")
            st.rerun()
    return None


XILI_RELEASE = 3
