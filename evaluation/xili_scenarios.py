"""Offline paraphrase probes. No model calls or answer quality claims."""
from pathlib import Path
import sys
import statistics
from time import perf_counter
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from campus_sources import assemble
from documents import read_document
from rag_core import retrieve_document

CASES = [
    ("7C拿外卖和收包裹各去哪一栋", "XC-FOOD-002 XC-EXPRESS-001"),
    ("西区取件点是7B还是7C", "XC-EXPRESS-001"),
    ("西区的外卖放哪儿了", "XC-FOOD-002"),
    ("赶不上回龙岗的大巴，最近地铁在哪", "XC-TRAFFIC-001"),
    ("周日从西丽出发到6D是几点", "XC-SHUTTLE-003"),
    ("明天工作日回龙岗最后一趟", "XC-SHUTTLE-002"),
    ("哪里能熬夜背书", "XC-STUDY-001"),
    ("哪里可以打视频面试", "XC-SPACE-002"),
    ("我想打成绩证明", "XC-PRINT-003"),
    ("打印机扫描是不是免费的", "XC-PRINT-002"),
    ("晚上回宿舍太晚怎么办", "XC-DORM-002"),
    ("宿舍床多大要装帘子", "XC-DORM-001"),
    ("宿舍洗澡没余额了", "XC-DORM-004"),
    ("热水坏了去哪修", "XC-FIX-001 XC-DORM-004"),
    ("宿舍能烧开水吗", "XC-DORM-003"),
    ("晚饭供应到几点呀", "XC-FOOD-001"),
    ("想撸铁，有没有深蹲架", "XC-SPORT-001"),
    ("想在附近办健身卡", "SZ-SPORT-001"),
    ("Where do I pick up my package at 7C?", "XC-EXPRESS-001"),
    ("Is the library open overnight?", "XC-STUDY-001"),
    ("How late can I have dinner?", "XC-FOOD-001"),
    ("Can I print my transcript?", "XC-PRINT-003"),
    ("Where can I scan a document?", "XC-PRINT-002"),
    ("How do I connect to the wifi?", "XC-NET-001"),
    ("What's the closest subway stop?", "XC-TRAFFIC-001"),
    ("Where do I get my food delivery?", "XC-FOOD-002"),
    ("Is there a squat rack?", "XC-SPORT-001"),
    ("Where can I book an interview room?", "XC-SPACE-002"),
    ("Can I bring a visitor into my dorm?", "XC-DORM-007"),
    ("Where are the dryers?", "XC-LAUNDRY-001"),
]


def run():
    doc = read_document(assemble()[0], "guide.html")
    elapsed, scores = [], [0, 0]
    for question, refs in CASES:
        start = perf_counter()
        hits = [s.locations[0] for s in retrieve_document(doc, question, source_limit=6)]
        elapsed.append((perf_counter() - start) * 1000)
        for index, size in enumerate((3, 6)):
            scores[index] += set(refs.split()).issubset(hits[:size])
        if not set(refs.split()).issubset(hits[:3]):
            print(question, hits[:3])
    print("All required entries among first 3/6 of 6:", scores, "of", len(CASES))
    print("Median local retrieval (ms):", round(statistics.median(elapsed), 2))


if __name__ == "__main__":
    run()
