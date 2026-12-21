"""Local web UI and CLI. Binds to 127.0.0.1 only; nothing leaves your machine.

  python -m tenant_drift_doctor.app                  # UI on http://127.0.0.1:8000
  python -m tenant_drift_doctor.app FILE -o out.html # CLI, writes one HTML file
"""
import argparse
import sys
from datetime import date
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .parser import ExportError, parse_export
from .report import render_report
from .rules import run_rules

SAMPLE = Path(__file__).resolve().parent.parent / "data" / "sample_tenant.json"
MAX_BYTES = 10 * 1024 * 1024

PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Tenant Drift Doctor</title>
<style>body{font:15px system-ui,sans-serif;max-width:900px;margin:2rem auto;padding:0 1rem}
iframe{width:100%;height:75vh;border:1px solid #ddd;margin-top:1rem;display:none}
button,input{margin:.3rem .3rem .3rem 0}#err{color:#b71c1c}</style></head><body>
<h1>Tenant Drift Doctor</h1>
<p>Upload a SharePoint / M365 tenant export (JSON or CSV). Processing stays on this machine.</p>
<input type="file" id="f" accept=".json,.csv"><button id="go">Analyze</button>
<button id="demo">Run demo (synthetic data)</button><button id="dl" disabled>Download report</button>
<p id="err"></p><iframe id="out"></iframe>
<script>
var last="";
async function run(url,body,name){
  document.getElementById('err').textContent='';
  var r=await fetch(url,{method:'POST',body:body});var t=await r.text();
  if(!r.ok){document.getElementById('err').textContent=t;return}
  last=t;var o=document.getElementById('out');o.style.display='block';o.srcdoc=t;
  document.getElementById('dl').disabled=false}
document.getElementById('go').onclick=async function(){
  var f=document.getElementById('f').files[0];if(!f){document.getElementById('err').textContent='Choose a file first.';return}
  run('/analyze?name='+encodeURIComponent(f.name),await f.text())};
document.getElementById('demo').onclick=function(){run('/demo','')};
document.getElementById('dl').onclick=function(){
  var a=document.createElement('a');a.href=URL.createObjectURL(new Blob([last],{type:'text/html'}));
  a.download='tenant-drift-report.html';a.click()};
</script></body></html>"""


def build_report(text, filename):
    sites = parse_export(text, filename)
    today = date.today()
    return render_report(run_rules(sites, today), len(sites), today)


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="text/html; charset=utf-8"):
        data = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if urlparse(self.path).path == "/":
            self._send(200, PAGE)
        else:
            self._send(404, "Not found", "text/plain")

    def do_POST(self):
        url = urlparse(self.path)
        try:
            if url.path == "/demo":
                self._send(200, build_report(SAMPLE.read_text(encoding="utf-8"), SAMPLE.name))
            elif url.path == "/analyze":
                n = int(self.headers.get("Content-Length", 0))
                if n > MAX_BYTES:
                    return self._send(413, "File too large (10 MB max).", "text/plain")
                name = parse_qs(url.query).get("name", [""])[0]
                self._send(200, build_report(self.rfile.read(n).decode("utf-8-sig"), name))
            else:
                self._send(404, "Not found", "text/plain")
        except (ExportError, UnicodeDecodeError) as e:
            self._send(400, f"Could not read export: {e}", "text/plain")

    def log_message(self, *a):
        pass


def main(argv=None):
    ap = argparse.ArgumentParser(description="Tenant Drift Doctor")
    ap.add_argument("file", nargs="?", help="export file (.json or .csv); omit to start the UI")
    ap.add_argument("-o", "--out", default="tenant-drift-report.html")
    ap.add_argument("--port", type=int, default=8000)
    a = ap.parse_args(argv)
    if a.file:
        try:
            html = build_report(Path(a.file).read_text(encoding="utf-8-sig"), a.file)
        except (ExportError, OSError) as e:
            sys.exit(f"Error: {e}")
        Path(a.out).write_text(html, encoding="utf-8")
        print(f"Wrote {a.out}")
        return
    print(f"Open http://127.0.0.1:{a.port}  (Ctrl+C to stop)")
    HTTPServer(("127.0.0.1", a.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
