from urllib.parse import urlparse, urljoin
import re
import requests
from .utils import soupify

SECURITY_HEADERS = [
    "Strict-Transport-Security",   # HSTS
    "Content-Security-Policy",     # CSP
    "X-Frame-Options",             # Clickjacking
    "X-Content-Type-Options",      # MIME sniffing
    "Referrer-Policy",             # Leak protection
    "Permissions-Policy"           # Feature policy
]

LIB_VERSION_PATTERNS = {
    r"jquery[-\.](\d+\.\d+\.\d+)": ("jQuery", "3.5.0"),
    r"bootstrap[-\.](\d+\.\d+\.\d+)": ("Bootstrap", "4.5.0")
}

def version_is_outdated(found: str, minimum: str) -> bool:
    def parts(v): return [int(x) for x in re.findall(r"\d+", v)]
    f, m = parts(found), parts(minimum)
    # pad
    while len(f) < 3: f.append(0)
    while len(m) < 3: m.append(0)
    return f < m

def check_https(url, resp):
    scheme = urlparse(resp.url).scheme
    return {
        "uses_https": scheme == "https",
        "redirected_to_https": scheme == "https" and resp.history != []
    }

def check_security_headers(resp):
    present, missing = {}, []
    for h in SECURITY_HEADERS:
        if h in resp.headers:
            present[h] = resp.headers.get(h)
        else:
            missing.append(h)
    return {"present": present, "missing": missing}

def check_cookie_flags(resp):
    cookies = resp.headers.get("Set-Cookie", "")
    issues = []
    if not cookies:
        return {"cookies_detected": False, "issues": []}
    cookies_lower = cookies.lower()
    if "secure" not in cookies_lower:
        issues.append("Missing 'Secure' flag")
    if "httponly" not in cookies_lower:
        issues.append("Missing 'HttpOnly' flag")
    if "samesite" not in cookies_lower:
        issues.append("Missing 'SameSite' attribute")
    return {"cookies_detected": True, "issues": issues}

def detect_outdated_libs(html):
    outdated = []
    for pattern, (name, minver) in LIB_VERSION_PATTERNS.items():
        m = re.search(pattern, html, re.I)
        if m:
            found = m.group(1)
            if version_is_outdated(found, minver):
                outdated.append(f"{name} {found} < {minver} (update recommended)")
    return outdated

def check_forms_security(url, html):
    soup = soupify(html)
    issues = []
    parsed = urlparse(url)
    is_https = parsed.scheme == "https"

    for form in soup.find_all("form"):
        method = (form.get("method") or "get").lower()
        action = (form.get("action") or "").strip()
        if action:
            dest = urljoin(url, action)
            if urlparse(dest).scheme != "https":
                issues.append(f"Form with action '{action}' is not submitted over HTTPS")
        if method == "get":
            # look for password fields sent via GET
            if form.find("input", {"type": "password"}):
                issues.append("Password field submitted via GET (consider POST over HTTPS)")
        if not is_https and form.find("input", {"type": "password"}):
            issues.append("Login/password field present on non-HTTPS page")
    return issues

def run_security_checks(url, resp, html):
    https_info = check_https(url, resp)
    headers_info = check_security_headers(resp)
    cookies_info = check_cookie_flags(resp)
    outdated_libs = detect_outdated_libs(html)
    forms_issues = check_forms_security(url, html)
    server_header = resp.headers.get("Server")

    # simple score out of 100
    score = 100
    if not https_info["uses_https"]:
        score -= 25
    if headers_info["missing"]:
        score -= min(40, 8 * len(headers_info["missing"]))
    if cookies_info["issues"]:
        score -= 10
    if outdated_libs:
        score -= 10
    if forms_issues:
        score -= 15

    return {
        "score": max(0, score),
        "https": https_info,
        "security_headers": headers_info,
        "cookies": cookies_info,
        "outdated_libraries": outdated_libs,
        "forms_issues": forms_issues,
        "server_header_leak": server_header or ""
    }
