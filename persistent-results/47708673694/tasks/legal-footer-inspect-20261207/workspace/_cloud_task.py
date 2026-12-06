
from __future__ import annotations
import hashlib, json, os, re, sys
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api = SiteFilesApiClient.from_environment()
raw = api.read_bytes("index.html")
html = raw.decode("utf-8-sig")
out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True, exist_ok=True)
(out / "index-source.html").write_bytes(raw)
needles = [
    '<footer class="footer site-footer"',
    '<div class="footer-layout">',
    '<div class="footer-bottom-line">',
    '</footer>',
]
matches = {needle: html.find(needle) for needle in needles}
if any(pos < 0 for pos in matches.values()):
    raise RuntimeError("The expected footer structure was not found.")
footer_start = matches[needles[0]]
footer_end = matches['</footer>'] + len('</footer>')
footer = html[footer_start:footer_end]
css_positions = {}
for selector in (".footer-layout{", ".footer-bottom-line{", ".footer-brand-link{", ".footer-nav{", "@media(max-width:"):
    css_positions[selector] = html.find(selector)
report = {
    "status": "success",
    "index_sha256": hashlib.sha256(raw).hexdigest(),
    "index_bytes": len(raw),
    "footer_excerpt": footer,
    "css_excerpt": html[max(0, css_positions[".footer-layout{"]-200):min(len(html), css_positions["@media(max-width:"]+2500)],
    "css_positions": css_positions,
    "existing_legal_mentions": [m.group(0) for m in re.finditer(r".{0,80}(?:политик|персональн(?:ые|ых)|пользовательск(?:ое|ого) соглаш|cookie|куки|согласие).{0,120}", footer, flags=re.I)],
    "database_modified": False,
    "site_files_modified": False
}
(out / "site-footer-inspection.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print("FOOTER_INSPECTION=SUCCESS")
print(json.dumps({k:v for k,v in report.items() if k != "footer_excerpt" and k != "css_excerpt"}, ensure_ascii=False, indent=2))
