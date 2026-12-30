"""Roll up the stored daily summaries into a small dashboard for the browser."""

from collections import Counter, defaultdict
from datetime import date, timedelta

from aggregate import KINDS


def ranked(rows):
    return sorted(rows.items(), key=lambda item: (-item[1][0], -item[1][1], item[0]))


def add_backfill(snapshot, archive, catalog):
    """Extend comparable request metrics only. Analytics cannot identify human readers."""
    site = archive["site"]
    live = snapshot["trends"]
    # Prefer a logged day if the two sources overlap. Never splice a partial
    # first-day preview onto the chart of complete UTC dates.
    earlier = {day: i for i, day in enumerate(site["dates"]) if day < snapshot["first"]}
    if not earlier:
        return
    writing = []
    for article in site["writing"]:
        path = article["path"]
        if "published" in catalog.get(path, {}):
            snapshot["links"][path] = catalog[path]
            writing.append([path, [article["views"][i] for i in earlier.values()]])
    snapshot["earlier"] = {
        "dates": list(earlier),
        "visits": [site["visits"][i] for i in earlier.values()],
        "writing": writing,
    }

    end = date.fromisoformat(max(earlier) if "partial" in snapshot else live["dates"][-1])
    start = max(date.fromisoformat(min(earlier)), end - timedelta(days=364))
    if start > date.fromisoformat(max(earlier)):
        return
    dates = [(start + timedelta(days=i)).isoformat() for i in range((end - start).days + 1)]
    traffic = {"dates": dates, "estimatedThrough": max(earlier)}
    for name in ("views", "requests", "cache", "bytes"):
        if name == "cache":
            values = [round(hits * 100 / n, 1) if n else None
                      for hits, n in zip(site["hits"], site["requests"], strict=True)]
        else:
            values = site[name]
        by_date = {day: values[i] for day, i in earlier.items()}
        by_date.update(zip(live["dates"], live[name], strict=True))
        traffic[name] = [by_date.get(day) for day in dates]
    snapshot["traffic"] = traffic


def report(history, catalog):
    first, last = min(history), max(history)
    end = date.fromisoformat(last)

    def window(length):
        start = (end - timedelta(days=length - 1)).isoformat()
        return {key: history[key] for key in sorted(history) if key >= start}

    month, year = window(30), window(365)

    def totals(name):
        counts = Counter()
        for day in month.values():
            counts.update(day[name])
        return dict(sorted(counts.items(), key=lambda item: (-item[1], item[0])))

    def views(days, field):
        counts = defaultdict(lambda: [0, 0])
        for day in days.values():
            for path, (people, hits) in day[field].items():
                counts[path][0] += people
                counts[path][1] += hits
        return counts

    def pages(days, writing):
        return [[path, *counts] for path, counts in ranked(views(days, "pages"))
                if path in catalog and ("published" in catalog[path]) == writing][:15]

    def average(days, kind, metric):
        return round(sum(day["visitors"][kind][metric] for day in days.values()) / len(days))

    week = window(7)
    visitors = {
        kind: [history[last]["visitors"][kind][0],
               *[average(days, kind, 0) if len(days) == n else None
                 for days, n in ((week, 7), (month, 30), (year, 365))],
               average(month, kind, 1)]
        for kind in KINDS
    }

    writing = pages(month, True)
    all_time = pages(history, True)
    other = pages(month, False)
    ai = [[path, hits] for path, hits in totals("ai").items() if path in catalog][:15]
    articles = {path for path, *_ in writing[:6] + all_time[:6]}

    # Leave a gap on the timeline if no logs arrived for a day.
    start = max(date.fromisoformat(first), end - timedelta(days=364))
    dates = [(start + timedelta(days=i)).isoformat() for i in range((end - start).days + 1)]

    def series(metric):
        return [metric(year[key]) if key in year else None for key in dates]

    def traffic(day, kind):
        return day["visitors"][kind][0]

    humans = series(lambda day: traffic(day, "Humans"))
    bots = series(lambda day: traffic(day, "Bots") + traffic(day, "Suspicious browsers"))
    people = sum(filter(None, humans[-30:]))
    robot_count = sum(filter(None, bots[-30:]))
    trends = {
        "dates": dates,
        "humans": humans, "bots": bots,
        "views": series(lambda day: sum(hits for _, hits in day["visitors"].values())),
        "requests": series(lambda day: sum(day["cache"].values())),
        "readers": series(lambda day: traffic(day, "Feed readers")),
        "cache": series(lambda day: round(day["cache"].get("Hit", 0) * 100 / sum(day["cache"].values()), 1)),
        "p95": series(lambda day: day["p95"]),
        "bytes": series(lambda day: sum(day["bytes"].values())),
        "articles": {path: series(lambda day: day["pages"].get(path, [0])[0]) for path in sorted(articles)},
    }
    # Describe unusually busy days with the leading article and external source.
    peaks = []
    if len(year) >= 14:
        baseline = sorted(v for v in humans if v is not None)[len(year) // 2]
        for i in sorted(range(len(dates)), key=lambda i: humans[i] or 0, reverse=True):
            if (humans[i] or 0) < max(5, 2 * baseline) or len(peaks) == 6:
                break
            if any(abs(i - peak[0]) < 7 for peak in peaks):
                continue
            day = year[dates[i]]
            top = pages({dates[i]: day}, True)
            if top and top[0][1] >= humans[i] / 4:
                refs = ranked(day["refs"])
                ref = refs[0][0] if refs else None
                peaks.append([i, top[0][0], ref])

    links = {path for path, *_ in writing + all_time + other + ai}
    links.update(path for _, path, _ in peaks)
    return {
        "first": first, "days": len(history), "recent": len(month),
        "visitors": visitors, "humans": people, "bots": robot_count, "trends": trends,
        "links": {path: catalog[path] for path in sorted(links)}, "peaks": sorted(peaks),
        "writing": writing, "allTime": all_time, "pages": other,
        "referrers": [[name, *counts] for name, counts in ranked(views(month, "refs"))[:15]],
        "ai": ai, "feed": history[last]["feed"], "crawlers": totals("bots"),
        "edges": totals("edges"), "cache": totals("cache"), "bytes": totals("bytes"),
        "latency": [sum(bucket) for bucket in zip(*(day["latency"] for day in month.values()))],
    }
