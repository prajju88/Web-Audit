import datetime as dt
import html
import os

def _badge(score):
    if score >= 90: return "🟢 Excellent"
    if score >= 75: return "🟡 Good"
    if score >= 60: return "🟠 Fair"
    return "🔴 Needs work"

def assemble_report(url, security, performance, seo, accessibility):
    # weighted overall score (tweak as needed)
    overall = round(
        0.35 * security["score"] +
        0.30 * performance["score"] +
        0.20 * seo["score"] +
        0.15 * accessibility["score"]
    )

    return {
        "target": url,
        "timestamp": dt.datetime.utcnow().isoformat() + "Z",
        "overall_score": overall,
        "overall_badge": _badge(overall),
        "security": security,
        "performance": performance,
        "seo": seo,
        "accessibility": accessibility
    }

def save_html_report(report: dict) -> str:
    url = report["target"]
    now = dt.datetime.utcnow().strftime("%Y%m%d-%H%M%S")
    safe_name = url.replace("https://", "").replace("http://", "").replace("/", "_")
    path = os.path.join("reports", f"audit_{safe_name}_{now}.html")

    def section(title, data):
        import json
        pretty = html.escape(json.dumps(data, indent=2))
        return f"""
        <section>
            <h2>{title}</h2>
            <pre>{pretty}</pre>
        </section>
        """

    html_doc = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Audit Report – {html.escape(url)}</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
 body {{ font-family: ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, "Helvetica Neue", Arial; margin: 24px; }}
 header {{ display:flex; justify-content:space-between; align-items:center; }}
 .score {{ font-size: 28px; font-weight: 700; }}
 section {{ margin-top: 24px; padding: 16px; border: 1px solid #eee; border-radius: 12px; }}
 pre {{ white-space: pre-wrap; word-break: break-word; background:#fafafa; padding:12px; border-radius:8px; }}
 .pill {{ display:inline-block; padding:6px 10px; border-radius:999px; background:#f1f5f9; font-weight:600 }}
</style>
</head>
<body>
<header>
  <div>
    <div class="pill">Website Audit Report</div>
    <h1>{html.escape(url)}</h1>
    <div>Generated: {html.escape(report["timestamp"])}</div>
  </div>
  <div class="score">{report["overall_score"]} – {_badge(report["overall_score"])}</div>
</header>

{section("Security", report["security"])}
{section("Performance", report["performance"])}
{section("SEO", report["seo"])}
{section("Accessibility", report["accessibility"])}

<footer style="margin-top:32px;color:#555">
  <p>Note: This is a passive audit. Always test only with permission.</p>
</footer>
</body>
</html>
"""
    with open(path, "w", encoding="utf-8") as f:
        f.write(html_doc)
    return path
