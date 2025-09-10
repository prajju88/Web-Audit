import re
import time
import requests
import validators
from urllib.parse import urlparse, urljoin
from bs4 import BeautifulSoup

REQUEST_TIMEOUT = 15

def normalize_url(url: str) -> str:
    if not re.match(r"^https?://", url):
        url = "https://" + url
    return url

def same_domain(a: str, b: str) -> bool:
    pa = urlparse(a)
    pb = urlparse(b)
    return pa.hostname == pb.hostname

def fetch_html(url: str):
    if not validators.url(url):
        return {"error": f"Invalid URL: {url}"}
    try:
        start = time.time()
        resp = requests.get(url, timeout=REQUEST_TIMEOUT, headers={"User-Agent": "WebsiteAuditBot/1.0"})
        elapsed = time.time() - start
        return {
            "url": resp.url,
            "status_code": resp.status_code,
            "elapsed": elapsed,
            "response": resp,
            "html": resp.text
        }
    except requests.exceptions.RequestException as e:
        return {"error": f"Request failed: {e}"}

def soupify(html: str) -> BeautifulSoup:
    return BeautifulSoup(html, "lxml")

def extract_links(url: str, html: str):
    soup = soupify(html)
    links = set()
    for a in soup.find_all("a", href=True):
        href = a.get("href").strip()
        if href.startswith("#") or href.startswith("mailto:") or href.startswith("tel:"):
            continue
        absolute = urljoin(url, href)
        links.add(absolute)
    return list(links)

def head(url):
    try:
        return requests.head(url, allow_redirects=True, timeout=REQUEST_TIMEOUT,
                             headers={"User-Agent": "WebsiteAuditBot/1.0"})
    except requests.RequestException:
        return None
