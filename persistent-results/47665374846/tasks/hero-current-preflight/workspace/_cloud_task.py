from __future__ import annotations
import hashlib, json, os, re, sys
from pathlib import Path
from urllib.request import Request, urlopen
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api=SiteFilesApiClient.from_environment()
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True,exist_ok=True)
source_url="https://promskupka.ru/images/event_6.jpg"
req=Request(source_url,headers={"User-Agent":"CloudSandbox-Image-Preparation/1.0"})
with urlopen(req,timeout=60) as r:
    source_status=r.status
    source_type=r.headers.get("Content-Type","")
    source_final=r.geturl()
    source_bytes=r.read(25*1024*1024+1)
if source_status!=200 or not source_type.lower().startswith("image/jpeg") or not source_bytes.startswith(b"\xff\xd8\xff"):
    raise RuntimeError("The source event_6.jpg is not available as a JPEG.")
if len(source_bytes)>25*1024*1024:
    raise RuntimeError("Source image exceeds the allowed size.")
(out/"event_6-source.jpg").write_bytes(source_bytes)

try:
    from PIL import Image
except ImportError:
    import subprocess
    subprocess.check_call([sys.executable,"-m","pip","install","--quiet","Pillow","--disable-pip-version-check"])
    from PIL import Image
with Image.open(out/"event_6-source.jpg") as im:
    source_size=im.size
    im.verify()

live_hash=api.hash("index.html").get("sha256")
live_html=api.read_bytes("index.html")
actual_hash=hashlib.sha256(live_html).hexdigest()
if live_hash!=actual_hash:
    raise RuntimeError("Site Handler index.html hash does not match downloaded bytes.")
(out/"existing-index.html").write_bytes(live_html)
html=live_html.decode("utf-8-sig")
hero_match=re.search(r"\.hero\s*\{([^}]*)\}",html,re.S)
if not hero_match:
    raise RuntimeError('No .hero CSS selector found.')
if not re.search(r'<[^>]+class=["\'][^"\']*\bhero\b',html):
    raise RuntimeError('No HTML element with class="hero" found.')

assets=api.list_dir("assets",limit=500)
asset_names={x.get("name") for x in assets.get("items",[]) if isinstance(x,dict)}
if "event-6-hero-4k.png" in asset_names:
    raise RuntimeError("The destination hero image path already exists; refusing to overwrite it.")

req=Request("https://prom-skupka.ru/",headers={"User-Agent":"CloudSandbox-Site-Verification/1.0"})
with urlopen(req,timeout=45) as r:
    site_status=r.status
    site_content_type=r.headers.get("Content-Type","")
    site_final=r.geturl()
    site_body=r.read()
site_http_hash=hashlib.sha256(site_body).hexdigest()
if site_http_hash!=actual_hash:
    raise RuntimeError("Public site HTML response differs from Site Handler content.")
if site_status!=200:
    raise RuntimeError("The live site does not return HTTP 200.")

report={
 "status":"preflight_success",
 "site_domain":"prom-skupka.ru",
 "source_image_url":source_url,
 "source_image_final_url":source_final,
 "source_image_http_status":source_status,
 "source_image_content_type":source_type,
 "source_image_bytes":len(source_bytes),
 "source_image_sha256":hashlib.sha256(source_bytes).hexdigest(),
 "source_image_dimensions":[source_size[0],source_size[1]],
 "live_index_bytes":len(live_html),
 "live_index_sha256":actual_hash,
 "live_site_http_status":site_status,
 "live_site_final_url":site_final,
 "live_site_content_type":site_content_type,
 "live_http_body_matches_site_files":True,
 "hero_css":re.sub(r"\s+"," ",hero_match.group(1)).strip(),
 "hero_element_found":True,
 "asset_directory_count":assets.get("count"),
 "new_hero_asset_absent":True,
 "crazyrouter_api_key_present":bool(os.environ.get("CRAZYROUTER_API_KEY","").strip()),
 "site_files_modified":False,
 "database_modified":False,
 "credentials_emitted":False
}
(out/"hero-preflight.json").write_text(json.dumps(report,ensure_ascii=True,indent=2),encoding="utf-8")
print("HERO_PREFLIGHT=SUCCESS")
print("SOURCE_IMAGE_DIMENSIONS="+str(source_size[0])+"x"+str(source_size[1]))
print("LIVE_SITE_HTTP="+str(site_status))
print("NEW_HERO_ASSET_ABSENT=true")
print("CRAZYROUTER_KEY_PRESENT="+str(report["crazyrouter_api_key_present"]).lower())
