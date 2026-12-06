from __future__ import annotations
import hashlib, json, os, re, sys
from pathlib import Path
from urllib.request import Request, urlopen

sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api = SiteFilesApiClient.from_environment()
out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True, exist_ok=True)

source_url = "https://promskupka.ru/images/event_6.jpg"
req = Request(source_url, headers={"User-Agent": "CloudSandbox-Image-Preparation/1.0"})
with urlopen(req, timeout=45) as response:
    source_status = response.status
    source_final_url = response.geturl()
    source_content_type = response.headers.get("Content-Type", "")
    source_bytes = response.read(25 * 1024 * 1024 + 1)

if source_status != 200 or not source_content_type.lower().startswith("image/"):
    raise RuntimeError("The user-supplied source image URL did not return an image with HTTP 200.")
if len(source_bytes) > 25 * 1024 * 1024:
    raise RuntimeError("The source image exceeds the 25 MiB preparation limit.")
if not source_bytes.startswith(b"\xff\xd8\xff"):
    raise RuntimeError("The source image response is not a JPEG file.")

source_path = out / "event_6-source.jpg"
source_path.write_bytes(source_bytes)

try:
    from PIL import Image
except ImportError:
    import subprocess
    subprocess.check_call([sys.executable, "-m", "pip", "install", "--quiet", "Pillow", "--disable-pip-version-check"])
    from PIL import Image

with Image.open(source_path) as im:
    im.verify()
with Image.open(source_path) as im:
    width, height = im.size
    mode = im.mode

site_bytes = api.read_bytes("index.html")
site_hash = hashlib.sha256(site_bytes).hexdigest()
site_text = site_bytes.decode("utf-8-sig")
hero_match = re.search(r"\.hero\s*\{([^}]*)\}", site_text, re.S)
if not hero_match:
    raise RuntimeError('The deployed homepage does not contain a ".hero" CSS rule.')
hero_css = re.sub(r"\s+", " ", hero_match.group(1)).strip()
hero_element = bool(re.search(r'<[^>]+class=["\'][^"\']*\bhero\b', site_text))
if not hero_element:
    raise RuntimeError('The deployed homepage does not contain an element with class="hero".')

site_req = Request("https://prom-skupka.ru/", headers={"User-Agent": "CloudSandbox-Site-Verification/1.0"})
with urlopen(site_req, timeout=45) as response:
    site_http_status = response.status
    site_content_type = response.headers.get("Content-Type", "")
    site_final_url = response.geturl()
    site_http_sha = hashlib.sha256(response.read()).hexdigest()

report = {
    "status": "preflight_success",
    "target_site_domain": "prom-skupka.ru",
    "source_image_url": source_url,
    "source_image_final_url": source_final_url,
    "source_image_http_status": source_status,
    "source_image_content_type": source_content_type,
    "source_image_bytes": len(source_bytes),
    "source_image_sha256": hashlib.sha256(source_bytes).hexdigest(),
    "source_image_width": width,
    "source_image_height": height,
    "source_image_mode": mode,
    "live_site_http_status": site_http_status,
    "live_site_final_url": site_final_url,
    "live_site_content_type": site_content_type,
    "live_site_body_matches_site_files_read": site_http_sha == site_hash,
    "live_index_bytes": len(site_bytes),
    "live_index_sha256": site_hash,
    "hero_rule_found": True,
    "hero_element_found": True,
    "hero_css": hero_css,
    "crazyrouter_api_key_present_in_runner_environment": bool(os.environ.get("CRAZYROUTER_API_KEY", "").strip()),
    "site_handler_version": "checked by preflight task",
    "database_modified": False,
    "site_files_modified": False,
    "credentials_emitted": False
}
(out / "hero-preflight.json").write_text(json.dumps(report, ensure_ascii=True, indent=2), encoding="utf-8")
print("HERO_PREFLIGHT=SUCCESS")
print("SOURCE_IMAGE_DIMENSIONS=" + str(width) + "x" + str(height))
print("LIVE_SITE_HTTP=" + str(site_http_status))
print("HERO_RULE_FOUND=true")
print("CRAZYROUTER_API_KEY_PRESENT=" + str(report["crazyrouter_api_key_present_in_runner_environment"]).lower())
print("SITE_FILES_MODIFIED=false")
print("DATABASE_MODIFIED=false")
