"""Offline replay of the frozen benchmark. No HTTP requests."""
import json
from pathlib import Path
from statistics import median
from math import ceil

from evaluation.xili48 import MODELS, cases

ROOT = Path(__file__).parent


def score(path):
    dataset = {c.number:c for c in cases()}
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    index = {(r["model"],r["number"],r["phase"]):r for r in rows}
    expected = {(m,n,p) for m in MODELS for n in dataset for p in ("answer","review")}
    if set(index) != expected or len(index) != len(rows):
        raise ValueError("Missing, extra or duplicated calls")
    stats = {}
    for m in MODELS:
        s = {k:0 for k in ("usable", "withheld", "invalid_answer", "wrong", "cautious",
                           "hard", "accepted", "caught", "missed", "false_alarm", "invalid_review", "tokens")}
        for n, c in dataset.items():
            a, r = (index[m,n,p] for p in ("answer", "review"))
            s["tokens"] += (a.get("tokens") or 0) + (r.get("tokens") or 0)
            # These semantic labels are from inspection of this run only.
            # Never apply them to other model generations.
            valid = a["status"] == "answered" and a["meaning_ok"]
            if c.expected == "-":
                valid = valid or a["status"] == "stop"
                s["cautious"] += valid
            elif a["status"] == "stop":
                s["withheld"] += 1
            elif a["status"] != "answered":
                s["invalid_answer"] += 1
            elif valid:
                s["usable"] += 1
            else:
                s["wrong"] += 1
            if n >= 25:
                s["hard"] += valid
            good = c.draft.startswith("+")
            if r["status"] == "passed":
                s["accepted" if good else "missed"] += 1
            elif r["status"] == "flagged":
                s["false_alarm" if good else "caught"] += 1
            else:
                s["invalid_review"] += 1
        for p in ("answer","review"):
            times = sorted(index[m,n,p]["seconds"] for n in dataset if index[m,n,p].get("seconds"))
            s[p+"_p50"] = round(median(times),3)
            s[p+"_p90"] = times[ceil(.90*len(times))-1]
        stats[m] = s
    return stats


if __name__ == "__main__":
    print(json.dumps(score(ROOT / "xili48-results.jsonl"), indent=2))
