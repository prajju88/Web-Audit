from .utils import soupify

def run_accessibility_checks(url, resp, html):
    soup = soupify(html)
    issues = []

    html_tag = soup.find("html")
    lang = html_tag.get("lang") if html_tag else None
    if not lang:
        issues.append("Missing lang attribute on <html>")

    # Images with alt
    imgs = soup.find_all("img")
    missing_alt = [img.get("src") for img in imgs if not img.get("alt")]
    if missing_alt:
        issues.append(f"{len(missing_alt)} image(s) missing alt text")

    # Inputs have labels or aria-label
    inputs = [i for i in soup.find_all("input") if (i.get("type") or "").lower() not in ["hidden", "submit", "button", "image"]]
    labeled = 0
    for i in inputs:
        has_label = False
        if i.get("aria-label") or i.get("aria-labelledby"):
            has_label = True
        if i.get("id"):
            lid = soup.find("label", attrs={"for": i.get("id")})
            has_label = has_label or bool(lid)
        if i.find_parent("label"):
            has_label = True
        if has_label:
            labeled += 1
    if inputs and labeled < len(inputs):
        issues.append(f"{len(inputs) - labeled} input(s) without label/aria-label")

    # Headings logical presence
    h1 = soup.find_all("h1")
    if not h1:
        issues.append("No <h1> heading found (also affects SEO)")

    # Mobile viewport
    viewport = soup.find("meta", attrs={"name":"viewport"})
    if not viewport:
        issues.append("Missing meta viewport (mobile accessibility)")

    # Semantic landmarks (nav/main)
    if not soup.find("nav"):
        issues.append("No <nav> landmark found")
    if not soup.find("main"):
        issues.append("No <main> landmark found")

    score = 100
    if issues:
        score -= min(60, 6 * len(issues))

    return {
        "score": max(0, score),
        "issues": issues,
        "counts": {
            "images_total": len(imgs),
            "images_missing_alt": len(missing_alt),
            "inputs_total": len(inputs),
            "inputs_unlabeled": (len(inputs) - labeled)
        }
    }
