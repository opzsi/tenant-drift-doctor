"""Render findings as one self-contained HTML file (no external assets)."""
from collections import Counter
from html import escape

from .rules import SEVERITIES

CSS = """
body{font:15px/1.5 system-ui,sans-serif;max-width:900px;margin:2rem auto;padding:0 1rem;color:#1b1b1b}
h1{margin-bottom:.2rem}.sub{color:#555}h2{margin-top:2rem;border-bottom:2px solid #ddd}
.f{border:1px solid #ddd;border-left:6px solid #888;border-radius:6px;padding:.8rem 1rem;margin:1rem 0}
.High{border-left-color:#c62828}.Medium{border-left-color:#ef6c00}.Low{border-left-color:#1565c0}
.site{color:#555;font-size:13px;word-break:break-all}
pre{background:#101820;color:#e6edf3;padding:.7rem;border-radius:6px;overflow:auto;white-space:pre-wrap}
button{cursor:pointer}.warn{background:#fff8e1;border:1px solid #ffe082;padding:.5rem .8rem;border-radius:6px}
"""
JS = """document.addEventListener('click',function(e){var b=e.target;if(b.dataset.copy!==undefined){
var t=b.parentNode.querySelector('pre').innerText;navigator.clipboard.writeText(t).then(function(){b.textContent='Copied'})}})"""


def render_report(findings, site_count, today):
    counts = Counter(f.severity for f in findings)
    parts = [f"<h1>Tenant Drift Doctor report</h1>",
             f"<p class='sub'>{site_count} sites scanned on {today.isoformat()}. "
             + ", ".join(f"{counts.get(s, 0)} {s}" for s in SEVERITIES) + ".</p>",
             "<p class='warn'>Fixes are text only. Read each one, test on a non-production site first, "
             "then run it yourself. Nothing here was run for you.</p>"]
    for sev in SEVERITIES:
        group = [f for f in findings if f.severity == sev]
        if not group:
            continue
        parts.append(f"<h2>{sev} ({len(group)})</h2>")
        for f in group:
            parts.append(
                f"<div class='f {sev}'><strong>{escape(f.rule)}</strong>"
                f"<div class='site'>{escape(f.site_title)} - {escape(f.site_url)}</div>"
                f"<p><b>Evidence:</b> {escape(f.evidence)}</p>"
                f"<p><b>Why it matters:</b> {escape(f.why)}</p>"
                f"<b>Fix (PnP PowerShell):</b><button data-copy style='float:right'>Copy</button>"
                f"<pre>{escape(f.fix)}</pre></div>")
    if not findings:
        parts.append("<p>No findings.</p>")
    return ("<!doctype html><html lang='en'><head><meta charset='utf-8'><title>Tenant Drift Doctor report</title>"
            f"<style>{CSS}</style></head><body>{''.join(parts)}<script>{JS}</script></body></html>")
