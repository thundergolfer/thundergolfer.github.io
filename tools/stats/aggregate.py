"""Reduce Cloudflare HTTP request logs to anonymous, per-UTC-day counts."""

import re
from bisect import bisect_right
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from math import ceil
from urllib.parse import unquote, urlsplit

HOST = "thundergolfer.com"
KINDS = ("Humans", "Feed readers", "Bots", "Suspicious browsers")
FEEDS = re.compile(
    r"feedly|inoreader|feedbin|newsblur|feedfetcher|feedreader|feedparser|"
    r"feedbro|netnewswire|miniflux|theoldreader|reeder|bazqux|"
    r"newsboat|rssowl|tiny tiny rss|(?:feed|rss|atom)[ /_-]?(?:bot|reader|crawler)|"
    r"freshrss|yoleoreader|feeder/|fiery feeds|liferea|vienna/|feedwrangler", re.I
)
ASSISTANTS = ("ChatGPT-User", "Claude-User", "Perplexity-User", "Claude-Code", "Claude Code")
BOTS = ASSISTANTS + (
    "GPTBot", "OAI-SearchBot", "ClaudeBot", "Claude-SearchBot", "anthropic-ai",
    "PerplexityBot", "GoogleOther", "Googlebot", "Google-InspectionTool", "bingbot",
    "Applebot", "DuckDuckBot", "YandexBot", "Baiduspider", "CCBot", "Bytespider",
    "Amazonbot", "AhrefsBot", "SemrushBot", "MJ12bot", "PetalBot", "DotBot",
    "meta-externalagent", "meta-webindexer", "facebookexternalhit", "Twitterbot",
    "LinkedInBot", "Slackbot", "Discordbot", "TelegramBot", "WhatsApp",
    "HeadlessChrome", "python-requests", "python-httpx", "Go-http-client",
    "curl", "Wget", "okhttp", "node-fetch", "axios", "libwww-perl",
)
BOT_NAMES = {name.lower(): name for name in BOTS}
BOT_PATTERN = re.compile("|".join(map(re.escape, BOTS)), re.I | re.ASCII)
BROWSER = re.compile(r"^Mozilla/5\.0 .*(?:Chrome|Firefox|Safari|FxiOS|CriOS|Edg|Gecko)/", re.I)
REFERRERS = {
    "news.ycombinator.com": "Hacker News", "lobste.rs": "Lobsters",
    "google.com": "Google", "google.co.uk": "Google", "google.com.au": "Google",
    "google.ca": "Google", "google.de": "Google", "bing.com": "Bing",
    "duckduckgo.com": "DuckDuckGo", "kagi.com": "Kagi", "search.brave.com": "Brave",
    "github.com": "GitHub", "reddit.com": "Reddit", "t.co": "Twitter",
    "twitter.com": "Twitter", "x.com": "Twitter", "bsky.app": "Bluesky",
    "linkedin.com": "LinkedIn", "lnkd.in": "LinkedIn", "facebook.com": "Facebook",
    "modal.com": "Modal", "canva.dev": "Canva", "substack.com": "Substack",
    "lesswrong.com": "LessWrong", "effectivealtruism.org": "Effective Altruism",
    "feedly.com": "Feedly", "inoreader.com": "Inoreader", "chatgpt.com": "ChatGPT",
    "perplexity.ai": "Perplexity", "claude.ai": "Claude", "gemini.google.com": "Gemini",
}
CACHE = {
    "hit": "Hit", "stream_hit": "Hit", "miss": "Miss", "revalidated": "Revalidated",
    "dynamic": "Dynamic", "bypass": "Bypass", "expired": "Expired", "stale": "Stale",
    "updating": "Updating", "ignored": "Ignored", "deferred": "Deferred",
}
BUCKETS = (10, 50, 100, 200, 500)


def canonical(path):
    """Match Pages' extensionless URLs, .html files and directory indexes."""
    return unquote(path.split("?", 1)[0]).removesuffix("/index.html").removesuffix(".html").rstrip("/") or "/"


def source(value):
    # Never publish arbitrary hosts, paths, search terms or authentication info.
    try:
        ref = urlsplit(value)
        host = ref.hostname
    except ValueError:
        return None
    if ref.scheme not in ("http", "https") or not host or host == HOST or host.endswith("." + HOST):
        return None
    while host:
        if host in REFERRERS:
            return REFERRERS[host]
        host = host.partition(".")[2]
    return "Other sites"


def identify(ua):
    if feed := FEEDS.search(ua):
        return "Feed readers", feed[0].lower()
    if bot := BOT_PATTERN.search(ua):
        return "Bots", BOT_NAMES[bot[0].lower()]
    if not ua:
        return "Bots", "No user agent"
    if re.search(r"bot\b|spider|crawler|scraper|headless|preview|monitoring", ua, re.I):
        return "Bots", "Other crawlers"
    if BROWSER.search(ua):
        return "Suspicious browsers", None
    return "Bots", "Other scripts"


def file_type(path, content_type):
    if path == "/feed.xml":
        return "RSS"
    if content_type.startswith("image/"):
        return "Images"
    if content_type.startswith("font/") or path.endswith((".woff", ".woff2", ".ttf")):
        return "Fonts"
    if "javascript" in content_type or "text/css" in content_type:
        return "CSS and JavaScript"
    if "text/html" in content_type:
        return "Pages"
    if content_type.startswith(("audio/", "video/")):
        return "Audio and video"
    return "Other"


@dataclass
class Visitor:
    kind: str
    name: str | None
    requests: int = 0
    modern: bool = False
    asset: bool = False
    feed: bool = False
    pages: Counter = field(default_factory=Counter)
    refs: Counter = field(default_factory=Counter)
    edges: Counter = field(default_factory=Counter)


def add_views(totals, counts):
    for key, views in counts.items():
        totals[key][0] += 1
        totals[key][1] += views


class Day:
    def __init__(self, catalog):
        self.paths = {canonical(path): path for path in catalog}
        self.visitors = {}
        self.rays = set()
        self.cache = Counter()
        self.data = Counter()
        self.times = []
        self.subscribers = Counter()

    def add(self, row):
        # Logpush may deliver the same request twice.
        ray = row.get("RayID")
        if ray:
            if ray in self.rays:
                return
            self.rays.add(ray)
        path = canonical(row.get("ClientRequestPath") or row["ClientRequestURI"])
        kind = file_type(path, (row["EdgeResponseContentType"] or "").lower())
        self.data[kind] += row["EdgeResponseBytes"]
        self.cache[CACHE.get(row["CacheCacheStatus"], "Other")] += 1
        ms = row.get("EdgeTimeToFirstByteMs")
        if ms is not None and ms >= 0:
            self.times.append(ms)

        ua = row["ClientRequestUserAgent"] or ""
        key = (row["ClientIP"], ua)
        if not key[0]:
            raise ValueError("Logpush must include ClientIP to count visitors")
        if key not in self.visitors:
            self.visitors[key] = Visitor(*identify(ua))
        visitor = self.visitors[key]
        visitor.requests += 1
        if row["ClientRequestMethod"] != "GET" or row["EdgeResponseStatus"] not in (200, 206, 304):
            return
        visitor.modern |= row["ClientRequestProtocol"] in ("HTTP/2", "HTTP/2.0", "HTTP/3", "HTTP/3.0")
        visitor.asset |= kind in ("Images", "Fonts", "CSS and JavaScript") or (
            path.startswith(("/css/", "/images/", "/js/")) and row["EdgeResponseStatus"] == 304
        )
        if kind == "RSS" and visitor.kind == "Feed readers":
            visitor.feed = True
            if match := re.search(r"\b([0-9]{1,8}) subscribers?\b", ua, re.I):
                self.subscribers[visitor.name] = max(self.subscribers[visitor.name], int(match[1]))
        if url := self.paths.get(path):
            visitor.pages[url] += 1
            if name := source(row["ClientRequestReferer"] or ""):
                visitor.refs[name] += 1
            edge = row["EdgeColoCode"] or ""
            visitor.edges[edge if re.fullmatch("[A-Z]{3}", edge) else "Unknown"] += 1

    def summary(self):
        visitors = {kind: [0, 0] for kind in KINDS}
        pages = defaultdict(lambda: [0, 0])
        refs = defaultdict(lambda: [0, 0])
        edges, bots, ai = Counter(), Counter(), Counter()
        readers = 0
        for visitor in self.visitors.values():
            views = visitor.pages.total()
            kind = visitor.kind
            if kind == "Suspicious browsers" and visitor.asset and visitor.modern and 0 < views <= 50:
                kind = "Humans"
                add_views(pages, visitor.pages)
                add_views(refs, visitor.refs)
                edges[visitor.edges.most_common(1)[0][0]] += 1
            elif kind == "Bots":
                bots[visitor.name] += visitor.requests
                if visitor.name in ASSISTANTS:
                    ai.update(visitor.pages)
            elif visitor.feed and visitor.name not in self.subscribers:
                readers += 1
            visitors[kind][0] += 1
            visitors[kind][1] += views

        times = sorted(self.times)
        latency = [0] * (len(BUCKETS) + 1)
        for ms in times:
            latency[bisect_right(BUCKETS, ms)] += 1
        return {
            "visitors": visitors, "pages": pages, "refs": refs, "edges": edges,
            "bots": bots, "ai": ai, "feed": [self.subscribers.total(), readers],
            "cache": self.cache, "bytes": self.data, "latency": latency,
            "p95": times[ceil(len(times) * .95) - 1] if times else None,
        }
