import asyncio
import aiohttp
import requests
from urllib.parse import urljoin, urlparse
from .utils import soupify, extract_links, head

MAX_CONCURRENCY = 10
TIMEOUT = aiohttp.ClientTimeout(total=15)

def _collect_assets(url, html):
    soup = soupify(html)
    assets = set()
    domain = urlparse(url).netloc

    # JS
    for s in soup.find_all("script", src=True):
        assets.add(urljoin(url, s["src"]))
    # CSS
    for l in soup.find_all("link", rel=True, href=True):
        rel = " ".join(l.get("rel", [])).lower()
        if "stylesheet" in rel:
            assets.add(urljoin(url, l["href"]))
    # Images
    for img in soup.find_all("img", src=True):
        assets.add(urljoin(url, img["src"]))

    external = [a for a in assets if urlparse(a).netloc and urlparse(a).netloc != domain]
    return list(assets), external

async def _fetch_size(session, url):
    try:
        async with session.head(url, allow_redirects=True) as r:
            if r.status == 405:  # some servers disallow HEAD
                async with session.get(url) as rg:
                    data = await rg.read()
                    return url, len(data), rg.status
            cl = r.headers.get("Content-Length")
            size = int(cl) if cl else None
            return url, size, r.status
    except Exception:
        return url, None, None

async def _sizes(urls):
    sem = asyncio.Semaphore(MAX_CONCURRENCY)
    async with aiohttp.ClientSession(timeout=TIMEOUT, headers={"User-Agent":"WebsiteAuditBot/1.0"}) as session:
        async def bound(u):
            async with sem:
                return await _fetch_size(session, u)
        return await asyncio.gather(*[bound(u) for u in urls])

def run_performance_checks(url, resp, html, max_links=30):
    # base timing/size
    ttfb = resp.elapsed.total_seconds()
    raw_size = len(resp.content)
    encoding = resp.headers.get("Content-Encoding", "").lower()
    cache = resp.headers.get("Cache-Control", "")
    etag = resp.headers.get("ETag")

    # assets
    assets, external_assets = _collect_assets(url, html)

    # check image/asset sizes (async)
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    sizes = loop.run_until_complete(_sizes(assets))
    loop.close()

    large_assets = []
    total_assets_size = 0
    for u, s, status in sizes:
        if isinstance(s, int):
            total_assets_size += s
            if s > 1_000_000:  # > 1 MB
                large_assets.append({"url": u, "bytes": s, "status": status})

    # broken internal links (limited)
    from .utils import extract_links, same_domain
    links = extract_links(url, html)
    internal_links = [l for l in links if same_domain(url, l)][:max_links]
    broken = []
    for l in internal_links:
        r = head(l)
        if (not r) or r.status_code >= 400:
            broken.append({"url": l, "status": r.status_code if r else None})

    # heuristics -> score
    score = 100
    if ttfb > 1.0: score -= 10
    if raw_size > 1_500_000: score -= 10
    if large_assets: score -= min(20, 4 * len(large_assets))
    if "gzip" not in encoding and "br" not in encoding: score -= 10
    if not cache and not etag: score -= 5
    if len(external_assets) > 20: score -= 5
    if broken: score -= min(20, 2 * len(broken))

    return {
        "score": max(0, score),
        "ttfb_seconds": ttfb,
        "html_bytes": raw_size,
        "total_assets_bytes_known": total_assets_size,
        "assets_count": len(assets),
        "external_assets_count": len(external_assets),
        "uses_compression": ("gzip" in encoding) or ("br" in encoding),
        "cache_control": cache,
        "etag": bool(etag),
        "large_assets_over_1mb": large_assets,
        "broken_internal_links_checked": len(internal_links),
        "broken_internal_links": broken,
    }
