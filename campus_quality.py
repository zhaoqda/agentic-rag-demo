"""Team-safe aggregate counts and pre-approval retrieval regressions."""

from collections import Counter
import re

# Only these keys and counts may cross a session boundary.
TOPICS = {
    "bus": ("校车出行", "Shuttle", r"校车|班车|穿梭巴士|shuttle|campus bus"),
    "housing": ("住宿水电", "Housing", r"宿舍|住宿|水费|电费|热水|门禁|公寓|dorm|curfew|utilities"),
    "laundry": ("洗衣烘干", "Laundry", r"洗衣|烘干|laundry|dryer"),
    "food": ("餐饮与外卖", "Meals", r"食堂|饭堂|外卖|餐厅|吃饭|canteen|food|dining"),
    "sport": ("运动场馆", "Sports", r"健身|体育|打球|羽毛球|gym|sport|work out"),
    "health": ("医疗服务", "Clinic", r"医务室|医院|社康|买药|clinic|hospital"),
    "study": ("自习与预约", "Study", r"图书馆|自习|面试|研讨|library|study|interview"),
    "network": ("网络服务", "Network", r"上网|校园网|网络|wi-?fi|internet"),
    "printing": ("打印服务", "Printing", r"打印|复印|扫描|print|scan"),
    "shopping": ("购物", "Shopping", r"水果|超市|日用品|groceries|grocery"),
    "other": ("其他待核对", "Other", r".*"),
}


def topic(text):
    return next(k for k, (_, _, pattern) in TOPICS.items() if re.search(pattern, text, re.I))


def normalized_question(text):
    from unicodedata import normalize

    q = normalize("NFKC", text).casefold().strip()
    q = re.sub(r"^(?:请问一下|请问|想问一下|麻烦问下|请帮我查一下)[, ]*", "", q)
    q = re.sub(r"[\s?？。!！]+", "", q)
    for before, after in (
        ("穿梭巴士", "校车"),
        ("班车", "校车"),
        ("饭堂", "食堂"),
        ("如何", "怎么"),
        ("在哪儿", "在哪里"),
    ):
        q = q.replace(before, after)
    return q


def tally(tasks):
    result = Counter()
    for t in tasks:
        if not t.check:
            result[topic(t.query)] += t.count
    return result


def validate_counts(obj):
    if not isinstance(obj, dict) or any(
        k not in TOPICS or type(v) is not int or not 1 <= v <= 100000 for k, v in obj.items()
    ):
        raise ValueError("Expected public topic counts")
    return Counter(obj)


def priority(key, n):
    return n * {"health": 3, "bus": 2, "housing": 2}.get(key, 1)


def _coverage(doc):
    from evaluation.campus_accuracy_retrieval import CASES as original
    from evaluation.xili_scenarios import CASES
    from rag_core import retrieve_document
    from campus_knowledge import temporary_index

    missing = set()
    with temporary_index([p.text for p in doc.passages]):
        for question, refs in [*original, *[(q, ids.split()) for q, ids in CASES]]:
            hits = {s.locations[0] for s in retrieve_document(doc, question, source_limit=6)}
            for key in set(refs) - hits:
                missing.add((question, key))
    return missing


def gate(document, updates, addition):
    """Compare snapshots without ever putting session data in the shared index."""
    from campus_sources import assemble
    from documents import read_document

    data, _ = assemble(updates=[*updates, addition])
    candidate = read_document(data, "guide.html")
    return candidate, _coverage(candidate) - _coverage(document)


def report_ui(tasks, tr, en):
    import streamlit as st
    import json

    current = tally(tasks)
    with st.expander(tr("知识缺口排行", "Knowledge gaps")):
        st.caption(
            tr(
                "按主题合并同类问法。医疗权重 3，校车与住宿权重 2，其余 1。仅汇总分类和次数。",
                "Groups similar topics. Clinic ×3, shuttle and housing ×2. Only category counts are shared.",
            )
        )
        st.download_button(
            tr("导出匿名计数", "Export counts"), json.dumps(current), "xili-gaps.json", "application/json"
        )
        total = current.copy()
        files = st.file_uploader(
            tr("合并队友的统计", "Merge team counts"),
            type="json",
            accept_multiple_files=True,
            key="topic_files",
            max_upload_size=1,
        )
        seen = set()
        for file in files:
            raw = file.getvalue()
            if raw in seen:
                continue
            seen.add(raw)
            try:
                total.update(validate_counts(json.loads(raw)))
            except (ValueError, TypeError, RecursionError):
                st.caption(tr("已跳过格式不符的文件。", "Skipped invalid data."))
        if not total:
            st.caption(tr("暂时没有待处理的提问。", "No open questions."))
        for key, n in sorted(total.items(), key=lambda item: -priority(*item)):
            st.write(f"{TOPICS[key][int(en)]}　× {n}")
            st.progress(priority(key, n) / max(priority(k, v) for k, v in total.items()))


XILI_RELEASE = 3
