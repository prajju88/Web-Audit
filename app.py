from flask import Flask, request, jsonify
from audit.utils import normalize_url, fetch_html
from audit.security import run_security_checks
from audit.performance import run_performance_checks
from audit.seo import run_seo_checks
from audit.accessibility import run_accessibility_checks
from audit.report import assemble_report, save_html_report
import os

app = Flask(__name__)
os.makedirs("reports", exist_ok=True)

@app.get("/")
def index():
    return jsonify({
        "message": "Website Audit API",
        "usage": "POST /audit  { 'url': 'https://...', 'max_links': 30 }"
    })

@app.post("/audit")
def audit():
    data = request.get_json(force=True, silent=True) or {}
    url = data.get("url", "").strip()
    max_links = int(data.get("max_links", 30))  # internal link checks limit
    if not url:
        return jsonify({"error": "Missing 'url'"}), 400

    try:
        url = normalize_url(url)
        # Fetch once (used by multiple modules)
        page = fetch_html(url)
        if page.get("error"):
            return jsonify(page), 400

        html = page["html"]
        resp = page["response"]

        security = run_security_checks(url, resp, html)
        performance = run_performance_checks(url, resp, html, max_links=max_links)
        seo = run_seo_checks(url, resp, html, max_links=max_links)
        accessibility = run_accessibility_checks(url, resp, html)

        report = assemble_report(url, security, performance, seo, accessibility)
        path = save_html_report(report)
        report["report_path"] = path  # local file path for your machine

        return jsonify(report)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == "__main__":
    # Debug on for development; switch off for prod
    app.run(debug=True)
