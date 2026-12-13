"""Optional public data. Requests use a fixed area and never contain chat or profile data."""

from datetime import datetime, timedelta
from urllib.parse import urlencode
import os
import requests

from campus_plan import SZ


def maps(term):
    return "https://uri.amap.com/search?" + urlencode(
        {"keyword": term, "city": "深圳", "src": "xili-help-desk"}
    )


def _read(url, params):
    r = requests.get(url, params=params, timeout=(4, 8), allow_redirects=False)
    if r.status_code != 200:
        raise ValueError("Provider unavailable")
    payload = r.json()
    if not isinstance(payload, dict):
        raise ValueError("Bad response")
    return payload


def weather(now):
    data = _read(
        "https://api.open-meteo.com/v1/forecast",
        dict(
            latitude=22.59,
            longitude=114.01,
            current="temperature_2m,precipitation,weather_code",
            hourly="precipitation_probability",
            forecast_days=4,
            timezone="Asia/Shanghai",
        ),
    )
    current = data["current"]
    stamp = datetime.fromisoformat(current["time"]).replace(tzinfo=SZ)
    if not -timedelta(minutes=15) <= now - stamp <= timedelta(minutes=90):
        raise ValueError("Old forecast")
    temp, rain = float(current["temperature_2m"]), float(current["precipitation"])
    if not -60 <= temp <= 65 or not 0 <= rain <= 500:
        raise ValueError("Invalid weather")
    h = data.get("hourly", {})
    return dict(
        time=stamp,
        temp=temp,
        rain=rain,
        probabilities={
            t: p
            for t, p in zip(h.get("time", []), h.get("precipitation_probability", []))
            if isinstance(t, str) and type(p) in (float, int) and 0 <= p <= 100
        },
    )


def amap(path, **kwargs):
    key = os.environ.get("AMAP_WEB_KEY", "").strip()
    if not key:
        return {}
    result = _read("https://restapi.amap.com/" + path, dict(key=key, **kwargs))
    if result.get("status") != "1":
        raise ValueError("Amap unavailable")
    return result


def road():
    row = amap("v3/traffic/status/road", name="留仙大道", adcode="440300")
    return str(row.get("trafficinfo", {}).get("description") or "")[:180]


def places():
    # Do not treat published hours as a live open/closed guarantee.
    rows = amap(
        "v5/place/text",
        keywords="长岭陂 美食",
        region="深圳市",
        city_limit="true",
        show_fields="business",
        page_size=4,
    ).get("pois", [])
    return [
        (
            p["name"][:70],
            str(p.get("address") or "")[:110],
            str((p.get("business") or {}).get("opentime_today") or "")[:80],
        )
        for p in rows
        if isinstance(p, dict) and isinstance(p.get("name"), str) and p["name"]
    ]


def snapshot(now, with_maps):
    result = {"at": now}
    for field, call in [("weather", lambda: weather(now)), ("road", road), ("places", places)]:
        if field != "weather" and not with_maps:
            continue
        try:
            result[field] = call()
        except (ValueError, KeyError, TypeError, AttributeError, requests.RequestException):
            result[field] = None
    return result


def fresh(data, now):
    return bool(data and timedelta() <= now - data["at"] < timedelta(minutes=15))


def outdoor_tip(data, now, departure, tr):
    if not fresh(data, now) or not data.get("weather"):
        return ""
    obs = data["weather"]
    if departure is not None:
        prob = obs["probabilities"].get(departure.strftime("%Y-%m-%dT%H:00"))
        if prob is None:
            return ""
        return tr(
            f"出发时段降水概率 {prob:g}%，" + ("建议带伞。" if prob >= 40 else "出发前再看天气。"),
            f"Rain probability at departure: {prob:g}%. "
            + ("Pack an umbrella." if prob >= 40 else "Check again before leaving."),
        )
    if obs["rain"] > 0:
        return tr(
            "西丽附近有降水，出门带伞，吃饭可优先选近处或外卖。",
            "Rain nearby. Take an umbrella or consider delivery.",
        )
    return tr("附近当前时段未报降水。", "No precipitation in the current interval.")


XILI_RELEASE = 3
