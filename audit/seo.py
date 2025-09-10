import re
import requests
from urllib.parse import urlparse, urljoin
from .utils import soupify, extract_links, head

TITLE_MIN, TITLE_MAX = 10, 70
DESC_MIN, DESC_MAX = 50, 160

def _text(el):
    return (el.get_text(strip=True) if el else "").strip()

def check_meta_and_head(url, html):
    soup = soupify(html)
    title = _text(soup.find("title"))
    meta_desc_el = soup.find("meta", attrs={"name": re.compile("^description$", re.I)})
    meta_desc = (meta_desc_el.get("content") or "").strip() if meta_desc_el else ""
    canonical = soup.find("link", rel=lambda x: x and "canonical" in [r.lower() for r in (x if isinstance(x, list) else [x])])
    canonical_url = canonical.get("href") if canonical else ""
    robots_meta = soup.find("meta", attrs={"name": re.compile("^robots$", re.I)})
    robots_content = robots_meta.get("content") if robots_meta else ""

    h1s = soup.find_all("h1")
    og_title = soup.find("meta", property="og:title")
    og_desc  = soup.find("meta", property="og:description")

    return {
        "title": title,
        "meta_description": meta_desc,
        "canonical": canonical_url,
        "robots_meta": robots_content,
        "h1_count": len(h1s),
        "open_graph_present": bool(og_title or og_desc)
    }

def check_robots_and_sitemap(url):
    parsed = urlparse(url)
    base = f"{parsed.scheme}://{parsed.netloc}"
    robots_url = urljoin(base, "/robots.txt")
    site_default = urljoin(base, "/sitemap.xml")

    robots_ok, robots_text, sitemap_in_robots = False, "", ""
    try:
        r = requests.get(robots_url, timeout=10)
        robots_ok = r.status_code == 200
        robots_text = r.text.lower()
        m = re.search(r"sitemap:\s*(\S+)", robots_text)
        sitemap_in_robots = m.group(1) if m else ""
    except Exception:
        pass

    # check /sitemap.xml if robots not specifying
    sitemap_url = sitemap_in_robots or site_default
    sitemap_ok = False
    try:
        rh = head(sitemap_url)
        sitemap_ok = bool(rh and rh.status_code < 400)
    except Exception:
        pass

    return {
        "robots_url": robots_url,
        "robots_present": robots_ok,
        "sitemap_url": sitemap_url,
        "sitemap_present": sitemap_ok
    }

def evaluate_title_desc_lengths(meta):
    issues = []
    t = meta["title"]
    d = meta["meta_description"]
    if not t: issues.append("Missing <title>")
    elif not (TITLE_MIN <= len(t) <= TITLE_MAX): issues.append(f"Title length {len(t)} (should be {TITLE_MIN}-{TITLE_MAX})")
    if not d: issues.append("Missing meta description")
    elif not (DESC_MIN <= len(d) <= DESC_MAX): issues.append(f"Meta description length {len(d)} (should be {DESC_MIN}-{DESC_MAX})")
    if meta["h1_count"] == 0: issues.append("Missing <h1>")
    elif meta["h1_count"] > 1: issues.append("Multiple <h1> tags (prefer 1)")
    if "noindex" in (meta["robots_meta"] or "").lower():
        issues.append("robots meta includes 'noindex'")
    if not meta["canonical"]:
        issues.append("Missing canonical link")
    return issues

def check_broken_links_for_seo(url, html, max_links):
    links = extract_links(url, html)
    # Only internal links for SEO crawl health
    from .utils import same_domain
    internal = [l for l in links if same_domain(url, l)][:max_links]
    broken = []
    for l in internal:
        r = head(l)
        if (not r) or r.status_code >= 400:
            broken.append({"url": l, "status": r.status_code if r else None})
    return broken, len(internal)

def run_seo_checks(url, resp, html, max_links=30):
    head_meta = check_meta_and_head(url, html)
    robots = check_robots_and_sitemap(url)
    issues = evaluate_title_desc_lengths(head_meta)
    broken, checked = check_broken_links_for_seo(url, html, max_links)

    score = 100
    if issues: score -= min(40, 5 * len(issues))
    if not robots["robots_present"]: score -= 5
    if not robots["sitemap_present"]: score -= 5
    if broken: score -= min(30, 2 * len(broken))
    if not head_meta["open_graph_present"]: score -= 5  # social preview

    return {
        "score": max(0, score),
        "meta": head_meta,
        "robots_sitemap": robots,
        "issues": issues,
        "broken_links_checked": checked,
        "broken_links": broken
    }
