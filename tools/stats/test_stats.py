import gzip
import json
import sys
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from aggregate import Day, HOST
from report import add_backfill, report
from update import collect, main, utc_date

CATALOG = {"/": {"title": "Home"}, "/blog/test/": {"title": "Test", "published": "2026-01-01"}}
BROWSER = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/143.0 Safari/537.36"


def request(path="/blog/test/", ua=BROWSER, **extra):
    row = dict(
        ClientIP="192.0.2.42", ClientRequestUserAgent=ua, ClientRequestMethod="GET",
        ClientRequestPath=path, ClientRequestProtocol="HTTP/2", ClientRequestSource="eyeball",
        ClientRequestHost=HOST, ClientRequestReferer="https://news.ycombinator.com/item?id=private",
        EdgeResponseStatus=200, EdgeResponseContentType="text/html", EdgeColoCode="EWR",
        EdgeTimeToFirstByteMs=35, EdgeResponseBytes=231, CacheCacheStatus="hit",
        EdgeStartTimestamp="2026-01-01T00:00:00Z",
    )
    row.update(extra)
    return row


class TestStats(unittest.TestCase):
    def test_human_requires_asset_and_counts_once(self):
        day = Day(CATALOG)
        day.add(request("/blog/test.html?token=secret", RayID="one"))
        day.add(request("/blog/test.html?token=secret", RayID="one"))
        day.add(request("/blog/test/index.html", ClientRequestReferer="https://thundergolfer.com/"))
        day.add(request("/private/file.txt"))
        self.assertEqual(day.summary()["visitors"]["Suspicious browsers"], [1, 2])
        day.add(request("/css/style.css", EdgeResponseContentType="text/css"))
        day.add(request("/", EdgeResponseStatus=404))
        day.add(request("/", ClientRequestMethod="HEAD"))
        results = day.summary()
        self.assertEqual(results["visitors"]["Humans"], [1, 2])
        self.assertEqual(results["pages"], {"/blog/test/": [1, 2]})
        self.assertEqual(results["edges"], {"EWR": 1})
        self.assertEqual(results["refs"], {"Hacker News": [1, 1]})
        self.assertEqual(results["cache"], {"Hit": 6})
        for forbidden in ["private", "secret", "192.0.2.42", BROWSER]:
            self.assertNotIn(forbidden, json.dumps(results))

    def test_suspicious_and_referrers(self):
        day = Day(CATALOG)
        for i, n in enumerate([1, 50, 51]):
            for _ in range(n):
                day.add(request(ClientIP=str(i), ClientRequestProtocol="HTTP/1.1" if not i else "HTTP/3",
                                ClientRequestReferer="https://someone.private.test/profile"))
            day.add(request("/images/cat.jpg", ClientIP=str(i), ClientRequestProtocol="HTTP/1.1",
                            EdgeResponseContentType="image/jpeg"))
        results = day.summary()
        self.assertEqual(results["visitors"]["Humans"], [1, 50])
        self.assertEqual(results["visitors"]["Suspicious browsers"], [2, 52])
        self.assertEqual(results["refs"], {"Other sites": [1, 50]})

    def test_bot_assistant_and_rss(self):
        day = Day(CATALOG)
        for ua in ["Feedly/1.0 (14 subscribers)", "Feedly/1.0 (12 subscribers)", "NetNewsWire/6"]:
            for _ in range(2):
                day.add(request("/feed.xml", ua, EdgeResponseStatus=304))
        for ua in ["curl/1", BROWSER + " ChatGPT-User/1.0", "GPTBot/1.0", "stranger private"]:
            day.add(request(ua=ua))
        result = day.summary()
        self.assertEqual(result["feed"], [14, 1])
        self.assertEqual(result["visitors"]["Feed readers"], [3, 0])
        self.assertEqual(result["visitors"]["Bots"], [4, 4])
        self.assertEqual(result["ai"], {"/blog/test/": 1})
        self.assertNotIn("stranger", json.dumps(result))
        self.assertFalse(result["pages"])

    def test_cache_time_and_bytes(self):
        day = Day(CATALOG)
        for ms in [0, 10, 50, 100, 200, 500] + [12] * 14:
            day.add(request(EdgeTimeToFirstByteMs=ms, EdgeResponseBytes=12))
        result = day.summary()
        self.assertEqual(result["p95"], 200)
        self.assertEqual(result["latency"], [1, 15, 1, 1, 1, 1])
        self.assertEqual(result["bytes"], {"Pages": 240})

    def test_utc_and_host_filter(self):
        start = date(2026, 1, 1)
        self.assertEqual(utc_date(1767225600000000000), start)
        self.assertEqual(utc_date(1767225600), start)
        rows = [request(), request(ClientRequestHost="unrelated.example"), request(ClientRequestSource="purge"),
                request(EdgeStartTimestamp="2026-01-01T00:01:00+02:00"),
                request(EdgeStartTimestamp="2026-01-02T00:00:00Z")]
        files = [gzip.compress('\n'.join(map(json.dumps, rows)).encode())]
        summary = collect(files, CATALOG, start, start + timedelta(days=1))
        self.assertEqual(list(summary), ["2026-01-01"])
        self.assertEqual(summary["2026-01-01"]["cache"], {"Hit": 1})

    def test_rolling_periods_and_gaps(self):
        day = Day(CATALOG)
        day.add(request())
        day.add(request("/css/test.css", EdgeResponseContentType="text/css"))
        start = date(2025, 12, 31)
        history = {(start + timedelta(days=i)).isoformat(): day.summary() for i in range(366) if i != 355}
        result = report(history, CATALOG)
        self.assertEqual(result["visitors"]["Humans"], [1, 1, None, None, 1])
        self.assertEqual(result["writing"], [["/blog/test/", 29, 29]])
        self.assertEqual(result["allTime"], [["/blog/test/", 365, 365]])
        self.assertEqual(len(result["trends"]["dates"]), 365)
        self.assertIsNone(result["trends"]["humans"][-11])
        self.assertEqual(result["trends"]["cache"][-1], 100)
        self.assertEqual(result["trends"]["articles"]["/blog/test/"][-1], 1)

    def test_backfill_keeps_log_counts_and_gaps(self):
        day = Day(CATALOG)
        day.add(request())
        day.add(request("/css/site.css", EdgeResponseContentType="text/css"))
        data = report({"2026-01-03": day.summary(), "2026-01-05": day.summary()}, CATALOG)
        archive = {"site": {
            "dates": ["2026-01-01", "2026-01-03"], "views": [30, 99],
            "requests": [100, 120], "hits": [27, 90], "bytes": [3000, 9000],
            "visits": [20, 70], "writing": [
                {"path": "/blog/test/", "views": [5, 33]},
                {"path": "/hidden/", "views": [25, 66]},
            ],
        }}
        add_backfill(data, archive, CATALOG)
        self.assertEqual(data["traffic"]["views"], [30, None, 1, None, 1])
        self.assertEqual(data["traffic"]["requests"], [100, None, 2, None, 2])
        self.assertEqual(data["traffic"]["cache"], [27, None, 100, None, 100])
        self.assertEqual(data["traffic"]["estimatedThrough"], "2026-01-01")
        self.assertEqual(data["earlier"]["writing"], [["/blog/test/", [5]]])
        self.assertNotIn("/hidden/", json.dumps(data))
        self.assertEqual(data["trends"]["humans"], [1, None, 1])
        self.assertEqual(data["writing"], [["/blog/test/", 2, 2]])
        self.assertEqual(data["visitors"]["Humans"], [1, None, None, None, 1])

    def test_first_delivery_and_rollover(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            output = root / "data"
            logs = root / "logs"
            logs.mkdir()
            (logs / "test.txt.gz").write_bytes(gzip.compress(b"Cloudflare validation"))
            catalog = root / "catalog.json"
            catalog.write_text(json.dumps(CATALOG))
            args = ["update", "--catalog", str(catalog), "--output", str(output), "--logs", str(logs)]

            def run():
                with patch.object(sys, "argv", args):
                    main()
                return json.loads((output / "report.json").read_text())

            today = datetime.now(timezone.utc).date()
            output.mkdir()
            past = [(today - timedelta(days=i)).isoformat() for i in (3, 2)]
            archive = json.dumps({"site": {
                "dates": past, "views": [1, 9], "visits": [1, 7], "requests": [1, 10],
                "bytes": [22, 99], "hits": [0, 8], "writing": [],
            }})
            (output / "cloudflare.json").write_text(archive)
            for i in range(2):
                timestamp = (today - timedelta(days=i)).isoformat() + "T00:00:01Z"
                row = request(EdgeStartTimestamp=timestamp)
                (logs / f"part-{i}.log.gz").write_bytes(gzip.compress(json.dumps(row).encode()))
                data = run()
                self.assertEqual("partial" in data, i == 0)
                self.assertEqual(len((output / "history.jsonl").read_text().splitlines()), i)
                self.assertEqual(data["traffic"]["views"], [1, 9] if i == 0 else [1, 9, 1])
                self.assertEqual((output / "cloudflare.json").read_text(), archive)
            self.assertEqual(data["first"], (today - timedelta(days=1)).isoformat())
            self.assertEqual(data, run())
