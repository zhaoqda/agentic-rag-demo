"""Whitelisted preferences, intent resolution and local follow-up questions."""

import re
from unicodedata import normalize

FIELDS = {
    "home": (
        "宿舍片区",
        "Residence",
        {"east": ("东区 · 3 / 4", "East · 3 / 4"), "west": ("西区 · 7B / 7C", "West · 7B / 7C")},
    ),
    "sport": ("运动偏好", "Exercise", {"weights": ("力量训练", "Weights"), "cardio": ("有氧", "Cardio")}),
    "meal": ("吃饭偏好", "Meals", {"value": ("性价比优先", "Budget"), "light": ("轻食", "Light meals")}),
    "late": ("作息", "Schedule", {"night": ("经常晚归", "Late nights")}),
}


def clean(values):
    if not isinstance(values, dict):
        return {}
    return {k: v for k, v in values.items() if k in FIELDS and isinstance(v, str) and v in FIELDS[k][2]}


def extract(text):
    q = normalize("NFKC", text).casefold()
    result = {}
    for part in re.split(r"[，。,!！;；\n]", q):
        if re.search(
            r"朋友|室友|同学|不住|不爱|不喜欢|不想|不常|不太|roommate|friend|don.t|not |[?？]", part
        ):
            continue
        for field, value, pattern in (
            (
                "home",
                "west",
                r"(?:我住|住在|住进|搬到|i live in|i stay in)\s*(?:在|building |block )?\s*(?:7[bc](?!\w*[0-9])|西区|west)",
            ),
            (
                "home",
                "east",
                r"(?:我住|住在|住进|搬到|i live in|i stay in)\s*(?:在|building |block )?\s*(?:[34](?:栋|号楼|\b)|东区|east)",
            ),
            ("sport", "weights", r"喜欢举铁|练力量|力量训练|喜欢健身|爱撸铁|lift weights|weight training"),
            ("sport", "cardio", r"爱跑步|喜欢跑步|练有氧|爱有氧|prefer cardio"),
            ("meal", "value", r"预算有限|想省钱|性价比优先|on a budget|low budget"),
            ("meal", "light", r"喜欢轻食|我吃轻食|爱吃轻食|prefer light"),
            ("late", "night", r"经常晚归|经常晚上.{0,6}才回|often get home late"),
        ):
            if re.search(pattern, part):
                result[field] = value
    return result


def contextual(query, profile, *, en=False):
    """Only append relevant coarse signals. Explicit constraints win."""
    q = query.casefold()
    tags = []

    def add(key):
        if key in profile:
            value = FIELDS[key][2][profile[key]][int(en)]
            tags.append(
                value.split(" · ")[0]
                if key != "home"
                else (
                    {"west": "West residential area", "east": "East residential area"}[profile[key]]
                    if en
                    else value[:2]
                )
            )

    if re.search(
        r"快递|外卖|上车|乘车点|食堂|取餐|取件|parcel|delivery|board|canteen", q
    ) and not re.search(r"[37][bc]|[34] ?栋|东区|西区|\beast\b|\bwest\b|龙岗|longgang", q):
        add("home")
    if re.search(r"健身|运动|work out|gym", q) and not re.search(
        r"有氧|力量|举铁|weights|cardio|几点|hours", q
    ):
        add("sport")
    if re.search(r"吃什|吃点|吃饭|推荐.*餐|what.*eat|dinner", q) and not re.search(
        r"贵|便宜|轻食|cheap|light", q
    ):
        add("meal")
    if re.search(r"宵夜|夜宵|晚上吃|late dinner", q):
        add("late")
    suffix = (" (Preference: " if en else "（偏好：") + " / ".join(tags) + (")" if en else "）")
    return query + suffix if tags and len(query + suffix) <= 400 else query


def clarify(q, profile, en):
    def tr(a, b):
        return b if en else a

    q = q.casefold()
    if len(q) > 125:
        return None
    if (
        re.search(r"健身房|\bgym\b", q)
        and re.search(r"几点|关门|营业|开放|开门|hours|close|open", q)
        and not re.search(r"\d+\s*[a-z]?\s*栋|三栋|五栋|七栋|7b|building\s+\d+|龙岗|longgang|附近|周边|nearby|全部|校外|各|分别|所有|all |off.campus|商业", q)
    ):
        return tr("想查哪间健身房？", "Which gym?"), tr(
            ["3 栋", "7B 栋", "5 栋", "全部对比"], ["Building 3", "Building 7B", "Building 5", "All gyms"]
        )
    if re.fullmatch(r"(我)?(想|要|想要)?(去|回)学校[啊呀呢?？。!！]*|(?:i want to )?go to school[.?]?", q):
        return tr("你想去哪个校区？", "Which campus?"), tr(
            ["龙岗校区", "西丽校区"], ["Longgang campus", "Xili campus"]
        )
    if (
        re.search(r"校车|班车|shuttle", q)
        and re.search(r"几点|末班|发车|下一班|last|next|what time", q)
        and not re.search(r"到|去|往|回|→|from |to |双向", q)
    ):
        return tr("从哪边出发？", "Which way?"), tr(
            ["西丽 → 龙岗", "龙岗 → 西丽"], ["Xili → Longgang", "Longgang → Xili"]
        )
    if (
        re.search(r"快递|外卖|取件|parcel|delivery", q)
        and re.search(r"哪里|在哪|哪栋|怎么填|哪儿|where", q)
        and not re.search(r"东区|西区|[37][bc]|[34] ?栋|east|west|附近|周边|两边|都在", q)
        and not profile.get("home")
    ):
        return tr("住在哪个片区？", "Which area?"), tr(
            ["东区 · 3 / 4", "西区 · 7B / 7C"], ["East · 3 / 4", "West · 7B / 7C"]
        )
    return None


def contextual_followup(q, last):
    if len(q) > 32 or not re.search(
        r"^(那|它|这里|这边|还有|and |what about|how about|周末呢|多少钱|几点呢)", q.casefold()
    ):
        return q
    for pattern, topic in [
        (r"班车|校车|shuttle", "校车"),
        (r"健身房|gym", "健身房"),
        (r"图书馆|library", "图书馆"),
        (r"食堂|canteen|dining", "食堂"),
        (r"快递|parcel", "快递"),
        (r"外卖|delivery", "外卖"),
    ]:
        if re.search(pattern, last, re.I) and not re.search(
            r"食堂|图书馆|快递|外卖|校车|健身房|gym|library|shuttle|canteen", q, re.I
        ):
            detail = re.search(r"7[BbCc]|[35] ?栋|Building [35]|西丽 → 龙岗|龙岗 → 西丽|东区|西区", last)
            return topic + " " + (detail[0] if detail else "") + " " + q
    return q


XILI_RELEASE = 3
