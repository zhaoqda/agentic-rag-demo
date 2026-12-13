"""Parallel, explainable lexical cues for the local guide and MCP.

Keep the original question for generation, the critic and public search.
"""
import re
from unicodedata import normalize

# Alternative expressions map to terms, never to answers or document IDs.
CUES = (
    (r"book.*(?:shuttle|campus bus)|(?:shuttle|campus bus).*reserv|预约.*(?:校车|班车)|(?:校车|班车).*预约", "怎么预约校车 西丽线预约及乘车"),
    (r"外卖|food delivery|takeout|takeaway|meal locker", "外卖柜 外卖定位"),
    (r"包裹|收件|快递|\b(?:packages?|parcels?|courier)\b", "快递 取件"),
    (r"早饭|午饭|晚饭|开饭|饭点|\b(?:breakfast|lunch|dinner|mealtimes?)\b", "食堂 营业时间 早餐 午餐 晚餐"),
    (r"地铁站|\b(?:subway|metro|mtr)\b", "地铁站 长岭陂"),
    (r"访客|朋友来|\b(?:guests?|visitors?|visiting)\b", "访客 探访 公寓"),
    (r"烘衣|洗衣|\b(?:washers?|dryers?|laundry)\b", "洗衣房 烘干机 洗衣机"),
    (r"烧开水|煮饭|电煮锅|cook(?:ing|er)?\b|kettle|wattage", "违禁物品 电热壶 烹饪"),
    (r"熬夜|通宵|晚上.*自习|自习.*晚上|背书|overnight|all.nighter", "通宵自习 图书馆"),
    (r"晚归|回宿舍太晚|回寝|夜不归宿|curfew|late entry", "门禁 归宿"),
    (r"成绩证明|成绩单|transcripts?", "自助成绩打印机 成绩表"),
    (r"\b(?:wi-?fi|router|ethernet)\b", "宿舍 无线网络 WiFi"),
    (r"\b(?:interviews?|discussion room)\b", "面试 研讨室预约"),
    (r"\b(?:workout|gym|squat|bench press|weights)\b", "健身房"),
    (r"\b(?:shuttle|campus bus)\b|校巴|大巴", "穿梭巴士 校车"),
    (r"\b(?:maintenance|repairs?)\b", "物业 报修"),
    (r"\b(?:library|study space)\b", "图书馆 自习"),
    (r"\b(?:scan|scanning|photocopy)\b", "云打印 扫描"),
)


def normalize_query(query):
    return normalize("NFKC", query).strip().casefold()


def keyword_hints(query):
    text = normalize_query(query)
    if re.search(r"龙岗|longgang|西校区", text) and not re.search(
            r"校车|班车|大巴|地铁|穿梭|shuttle|bus|subway|metro", text):
        return []
    hints = []
    if re.search(r"周[六日天末]|星期[六日天]|假日|weekend|saturday|sunday|holiday", text) and re.search(
            r"校车|班车|穿梭|6d|出发|shuttle|bus", text):
        hints.append("周末及法定节假日 周末有校车吗")
    for pattern, hint in CUES:
        if re.search(pattern, text):
            hints.append(hint)
    return hints[:3]


XILI_RELEASE = 3
