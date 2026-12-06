from __future__ import annotations
import hashlib, json, os, re, sys
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api = SiteFilesApiClient.from_environment()
handler = api.handler_capabilities()
ping = api.ping()
caps = api.capabilities(refresh=True)
features = caps.get("features", {}) if isinstance(caps, dict) else {}
page = api.read_bytes("index.html")
html = page.decode("utf-8-sig")
def extract(pattern, label):
    match = re.search(pattern, html, flags=re.I|re.S)
    return match.group(0) if match else None
result = {
    "status":"success",
    "handler_version":((handler.get("capabilities") or {}).get("handler") or {}).get("version"),
    "site_files_api_reachable":isinstance(ping,dict),
    "database_configured":features.get("database") is True,
    "features":sorted(k for k,v in features.items() if v is True),
    "index":{
        "bytes":len(page),
        "sha256":hashlib.sha256(page).hexdigest(),
        "has_cta_banner":'class="banner"' in html,
        "has_equipment_catalog":'id="equipment"' in html,
        "has_nomenclature_section":'id="nomenclature"' in html,
        "banner_markup":extract(r'<section class="banner">.*?</section>',"banner"),
        "equipment_end_to_before_process":extract(r'<section class="section white" id="equipment">.*?</section>\s*<section class="banner">.*?</section>\s*(?:<section[^>]*id="nomenclature".*?</section>\s*)?<section class="section process"', "equipment-banner-process"),
        "banner_css":extract(r'\.banner\{.*?\}\.banner-inner\{.*?\}\.banner h2\{.*?\}\.banner p\{.*?\}\.banner \.btn\{.*?\}',"banner-css")
    },
    "database_modified":False,
    "site_files_modified":False
}
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True,exist_ok=True)
(out/"site-preflight-and-cta-audit.json").write_text(json.dumps(result,ensure_ascii=True,indent=2),encoding="utf-8")
(out/"index-snapshot.html").write_bytes(page)
print("CTA_NOMENCLATURE_AUDIT=SUCCESS")
print(json.dumps(result,ensure_ascii=True,indent=2))
