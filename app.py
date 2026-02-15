from flask import Flask, render_template, request, jsonify, send_file
import urllib.parse
import os
import google.generativeai as genai
import requests
import io
import time
import exifread
from fpdf import FPDF
from concurrent.futures import ThreadPoolExecutor

app = Flask(__name__)

# --- Simplified Search Categories ---
DORKS = {
    "cloud": {
        "name": "Cloud Storage & Files",
        "description": "Find public folders in AWS S3, Google Drive, and more.",
        "queries": [
            "site:s3.amazonaws.com '{target}'",
            "site:blob.core.windows.net '{target}'",
            "site:googleapis.com '{target}'",
            "site:drive.google.com '{target}'",
            "site:onedrive.live.com '{target}'"
        ]
    },
    "technical": {
        "name": "Technical Errors",
        "description": "Identify website pages with potential technical or database errors.",
        "queries": [
            "site:{target} inurl:index.php?id=",
            "site:{target} inurl:product.php?id=",
            "site:{target} inurl:page.php?id=",
            "site:{target} intext:'sql syntax' OR intext:'mysql_fetch_array()'",
            "site:{target} inurl:show.php?id="
        ]
    },
    "pages": {
        "name": "Subdomains & Pages",
        "description": "Discover hidden parts of the website like api, dev, or test sites.",
        "queries": [
            "site:*.{target} -www",
            "site:*.{target} -www -shop -share",
            "site:*.*.{target}",
            "site:*.{target} (inurl:dev OR inurl:test OR inurl:api)"
        ]
    },
    "leaks": {
        "name": "Public Information Leaks",
        "description": "Search for exposed code or keys in public archives like GitHub.",
        "queries": [
            "site:github.com '{target}' .env",
            "site:github.com '{target}' config.php",
            "site:pastebin.com '{target}'",
            "site:github.com '{target}' API_KEY"
        ]
    }
}

# --- AI Search Logic ---
def get_ai_dorks(target, api_key):
    try:
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel('gemini-1.5-flash')
        prompt = f"As a helpful security assistant, generate 8 precise Google Dork queries for searching information about '{target}'. Focus on finding exposed files or subdomains. Output only the queries, one per line."
        response = model.generate_content(prompt)
        return [q.strip() for q in response.text.split('\n') if q.strip()]
    except: return []

# --- Passive Domain Mapping ---
def get_subdomains(target):
    try:
        res = requests.get(f"https://crt.sh/?q={target}&output=json", timeout=10)
        if res.status_code == 200:
            return list(set([e['name_value'].split('\n')[0] for e in res.json() if '*' not in e['name_value']]))[:15]
    except: pass
    return []

# --- PDF Reporting ---
class SimpleReport(FPDF):
    def header(self):
        self.set_font('Arial', 'B', 16)
        self.set_text_color(79, 70, 229) # Indigo
        self.cell(0, 15, 'Search Intelligence Report', 0, 1, 'C')
        self.ln(5)

# --- Routes ---
@app.route('/')
def index():
    return render_template('index.html', categories=DORKS)

@app.route('/generate', methods=['POST'])
def generate():
    data = request.json
    target = data.get('target', '').strip()
    category = data.get('category', '')
    api_key = data.get('api_key', '').strip()
    engine = data.get('engine', 'google')

    queries = []
    if category == "ai" and api_key:
        queries = get_ai_dorks(target, api_key)
    elif category == "all":
        for cat in DORKS.values():
            queries.extend([q.format(target=target) for q in cat['queries']])
    elif category in DORKS:
        queries = [q.format(target=target) for q in DORKS[category]['queries']]
    else:
        queries = [f"site:{target} {category}"]

    base_urls = {
        "google": "https://www.google.com/search?q=",
        "bing": "https://www.bing.com/search?q=",
        "github": "https://github.com/search?q=",
        "pastebin": "https://pastebin.com/search?q="
    }
    base_url = base_urls.get(engine, base_urls['google'])

    results = [{"query": q, "url": f"{base_url}{urllib.parse.quote(q)}"} for q in queries]
    return jsonify({"target": target, "results": results})

@app.route('/get-attack-map', methods=['POST'])
def get_attack_map():
    target = request.json.get('target')
    subs = get_subdomains(target)
    nodes = [{"id": target, "type": "root", "label": target}]
    links = [{"source": target, "target": sub} for sub in subs]
    for sub in subs: nodes.append({"id": sub, "type": "sub", "label": sub})
    return jsonify({"nodes": nodes, "links": links})

@app.route('/rip-meta', methods=['POST'])
def rip_meta():
    url = request.json.get('url')
    try:
        res = requests.get(url, timeout=10)
        meta = exifread.process_file(io.BytesIO(res.content)) if url.lower().endswith('.jpg') else {}
        return jsonify({"success": True, "metadata": {str(k): str(v) for k, v in meta.items()}})
    except: return jsonify({"success": False})

@app.route('/check-bucket', methods=['POST'])
def check_bucket():
    url = request.json.get('url')
    try:
        res = requests.get(url, timeout=5)
        is_public = "<ListBucketResult" in res.text
        return jsonify({"status": "PUBLIC" if is_public else "PRIVATE"})
    except: return jsonify({"status": "ERROR"})

@app.route('/generate-report', methods=['POST'])
def generate_report():
    data = request.json
    target = data.get('target', 'Search')
    results = data.get('results', [])
    
    pdf = SimpleReport()
    pdf.add_page()
    pdf.set_font("Arial", size=12)
    pdf.cell(0, 10, txt=f"Website: {target}", ln=1)
    pdf.cell(0, 10, txt=f"Date: {time.ctime()}", ln=1)
    pdf.ln(10)
    
    pdf.set_font("Arial", 'B', 12)
    pdf.cell(0, 10, 'Search Findings:', ln=1)
    pdf.set_font("Arial", size=10)
    
    for i, res in enumerate(results[:30]):
        pdf.multi_cell(0, 8, txt=f"{i+1}. {res['query']}", border=0)
        pdf.set_text_color(79, 70, 229)
        pdf.multi_cell(0, 8, txt=f"   Link: {res['url'][:80]}...", border=0)
        pdf.set_text_color(0, 0, 0)
        pdf.ln(2)
        
    buf = io.BytesIO()
    pdf.output(buf)
    buf.seek(0)
    return send_file(buf, mimetype='application/pdf', as_attachment=True, download_name=f"Report_{target}.pdf")

if __name__ == '__main__':
    app.run(debug=True, port=5000)
