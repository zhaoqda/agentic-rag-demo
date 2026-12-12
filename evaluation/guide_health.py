"""Offline release check for guide freshness, FAQ revisions and timetable parsing."""
from datetime import datetime, date
from zoneinfo import ZoneInfo
import json

from campus_faq import FAQ, reading_note
from campus_knowledge import campus_source_details, parse_guide
from campus_quick import departures, periods, steps
from campus_sources import assemble


def audit(today=None, max_days=90):
    today = today or datetime.now(ZoneInfo("Asia/Shanghai")).date()
    html, checks = assemble()
    entries = {e.entry_id: e.text for e in parse_guide(html.decode("utf-8"))}
    rows = json.loads(FAQ.read_text(encoding="utf-8"))
    errors, review = [], []
    for key, text in entries.items():
        title, origin, stamp = campus_source_details(text)
        if not origin:
            review.append([key, "Missing attribution"])
        try:
            age = (today - date.fromisoformat(stamp)).days
        except ValueError:
            review.append([key, "No parseable verification date"])
        else:
            if age > max_days or age < 0:
                review.append([key, f"Check date {stamp}"])
    for row in rows:
        if not all(reading_note(row, entries, en) for en in (False, True)):
            errors.append([row["id"], "Recheck FAQ against current evidence"])
    for weekend in (True, False):
        for reverse in (True, False):
            key, times = departures(entries, weekend, reverse)
            if not times:
                errors.append([key, "No departures parsed"])
    for key in ("XC-FOOD-001", "XC-SPORT-001"):
        body = steps(entries.get(key, "")).splitlines()
        if not body or len(periods(body[0])) != 3:
            errors.append([key, "Opening periods need review"])
    return dict(as_of=today.isoformat(), entries=len(entries), faqs=len(rows), errors=errors,
                review=review, conflicts=[[c.entry, c.field] for c in checks if c.conflict])


if __name__ == "__main__":
    report = audit()
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise SystemExit(int(bool(report["errors"])))
