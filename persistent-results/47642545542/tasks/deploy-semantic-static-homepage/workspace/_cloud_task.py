from __future__ import annotations
import base64, hashlib, io, json, os, re, subprocess, sys
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlparse

sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api = SiteFilesApiClient.from_environment()
artifacts = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
artifacts.mkdir(parents=True, exist_ok=True)
work = Path("generated-assets")
work.mkdir(parents=True, exist_ok=True)

EXPECTED_OLD_SHA = "e16601a6adc498dcc99e8bc5cb59cbd543d5c5dfa315520a9c66554751539816"
SITE_URL = "https://prom-skupka.ru/"
BACKUP_NAME = "old-index.html"

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def http_get(url: str):
    req = Request(url, headers={"User-Agent": "CloudSandbox-Site-Verification/1.0"})
    with urlopen(req, timeout=35) as response:
        return response.status, response.geturl(), response.headers.get("Content-Type", ""), response.read()

# Re-check the live target so that no concurrent update can be overwritten.
live_hash = api.hash("index.html").get("sha256")
if live_hash != EXPECTED_OLD_SHA:
    raise RuntimeError("Live homepage SHA-256 changed after preflight; refusing to overwrite.")
old_html = api.read_bytes("index.html")
if sha256(old_html) != EXPECTED_OLD_SHA:
    raise RuntimeError("Live homepage read-back SHA-256 does not match the preflight snapshot.")
(artifacts / BACKUP_NAME).write_bytes(old_html)

# Normalize the input file after the Windows checkout and validate it as a real HTML document.
html_path = Path("input/index.html")
if not html_path.is_file():
    raise RuntimeError("Repository HTML input was not materialized.")
html_bytes = html_path.read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n")
html_text = html_bytes.decode("utf-8")
required_tokens = [
    "<!doctype html>", "<html lang=", "<header", "<main", "<h1",
    'id="equipment"', 'id="process"', 'id="advantages"', 'id="contacts"',
    'href="tel:+79152925564"', 'href="mailto:zakaz@promskupka.ru"',
    'src="/assets/hero-industrial.jpg"'
]
for token in required_tokens:
    if token not in html_text:
        raise RuntimeError("HTML validation failed: required semantic markup is missing.")
if "<script" in html_text.lower() or "data:image/" in html_text.lower():
    raise RuntimeError("HTML must contain DOM text and separate image files, not scripts or a screenshot data URI.")
image_refs = re.findall(r'src="/assets/([^"]+)"', html_text)
if len(image_refs) != 5 or len(set(image_refs)) != 5:
    raise RuntimeError("Expected five distinct standalone image references in the HTML.")
expected_names = {
    "hero-industrial.jpg",
    "chiller-machines.jpg",
    "industrial-refrigeration-units.jpg",
    "compressor-aggregates.jpg",
    "industrial-condensers.jpg",
}
if set(image_refs) != expected_names:
    raise RuntimeError("The page image references do not match the photo files prepared by this task.")

# Extract the original equipment photographs from the image-only areas of the previous composite.
# The resulting JPEG files are independent image assets; all headings and captions remain HTML text.
match = re.search(rb"data:image/jpeg;base64,([A-Za-z0-9+/=]+)", old_html)
if not match:
    raise RuntimeError("The previous homepage snapshot does not contain its embedded JPEG source.")
source_image_bytes = base64.b64decode(match.group(1), validate=True)

try:
    from PIL import Image
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "--quiet", "Pillow", "--disable-pip-version-check"])
    from PIL import Image

source_image = Image.open(io.BytesIO(source_image_bytes)).convert("RGB")
source_w, source_h = source_image.size
if source_w < 1024 or source_h < 1536:
    raise RuntimeError("The source illustration dimensions differ from the inspected homepage.")
# Coordinates are relative to the inspected 1024 x 1536 artwork and exclude all typography/captions.
crop_boxes = {
    "hero-industrial.jpg": (480, 110, 1024, 380),
    "chiller-machines.jpg": (25, 704, 256, 883),
    "industrial-refrigeration-units.jpg": (273, 704, 503, 883),
    "compressor-aggregates.jpg": (522, 704, 752, 883),
    "industrial-condensers.jpg": (768, 704, 999, 883),
}
image_results = {}
for name, box in crop_boxes.items():
    scaled = (
        round(box[0] * source_w / 1024),
        round(box[1] * source_h / 1536),
        round(box[2] * source_w / 1024),
        round(box[3] * source_h / 1536),
    )
    photo = source_image.crop(scaled)
    if photo.width < 150 or photo.height < 130:
        raise RuntimeError("A photo crop is unexpectedly small: " + name)
    local_path = work / name
    photo.save(local_path, format="JPEG", quality=91, optimize=True, progressive=True)
    photo_bytes = local_path.read_bytes()
    check = Image.open(io.BytesIO(photo_bytes))
    check.verify()
    artifact_photo = artifacts / name
    artifact_photo.write_bytes(photo_bytes)
    image_results[name] = {
        "bytes": len(photo_bytes),
        "sha256": sha256(photo_bytes),
        "width": photo.width,
        "height": photo.height,
    }

favicon_svg = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
    '<rect width="64" height="64" rx="16" fill="#073b70"/>'
    '<g stroke="#55c9f5" stroke-width="4" stroke-linecap="round" fill="none">'
    '<path d="M32 9v46M12 20l40 24M12 44l40-24M25 14l7 7 7-7M25 50l7-7 7 7"/>'
    '</g><path d="M43 7a27 27 0 0 1 14 23" stroke="#ff9a19" stroke-width="4" stroke-linecap="round" fill="none"/>'
    '</svg>'
)
favicon_path = work / "favicon.svg"
favicon_path.write_text(favicon_svg, encoding="utf-8")
favicon_bytes = favicon_path.read_bytes()

# Refuse to overwrite any pre-existing asset; this task creates only the five new images and favicon.
site_asset_paths = ["assets/" + name for name in sorted(image_results)] + ["assets/favicon.svg"]
for target in site_asset_paths:
    if api.exists(target):
        raise RuntimeError("Refusing to overwrite an existing site asset: " + target)

# Back up and verify the current homepage in the persistent task artifacts before changing the site.
if sha256((artifacts / BACKUP_NAME).read_bytes()) != live_hash:
    raise RuntimeError("The rollback copy is incomplete.")

uploaded_assets = {}
for name in sorted(image_results):
    target = "assets/" + name
    result = api.upload_file(target, work / name, overwrite=False, create_parents=True)
    remote_sha = api.hash(target).get("sha256")
    if remote_sha != image_results[name]["sha256"]:
        raise RuntimeError("Remote asset hash mismatch: " + target)
    uploaded_assets[target] = {"sha256": remote_sha, "bytes": image_results[name]["bytes"]}

api.upload_file("assets/favicon.svg", favicon_path, overwrite=False, create_parents=True)
favicon_sha = sha256(favicon_bytes)
if api.hash("assets/favicon.svg").get("sha256") != favicon_sha:
    raise RuntimeError("Remote favicon hash mismatch.")

# Replace only the homepage, guarded by its preflight SHA-256.
new_html_path = work / "index.html"
new_html_path.write_bytes(html_bytes)
new_html_sha = sha256(html_bytes)
api.upload_file(
    "index.html",
    new_html_path,
    overwrite=True,
    expected_target_sha256=live_hash,
    create_parents=False,
)
published = True

try:
    status, final_url, content_type, response_body = http_get(SITE_URL)
    if status != 200:
        raise RuntimeError("Homepage HTTP status is not 200.")
    if urlparse(final_url).hostname != "prom-skupka.ru":
        raise RuntimeError("Homepage redirected to an unexpected host.")
    if sha256(response_body) != new_html_sha:
        raise RuntimeError("Live homepage response does not match the uploaded HTML.")
    if b"<h1" not in response_body or b"data:image/" in response_body:
        raise RuntimeError("Live homepage does not contain the expected semantic HTML.")

    verified_urls = {}
    for target, expected in uploaded_assets.items():
        url = SITE_URL.rstrip("/") + "/" + target
        a_status, a_final, a_type, a_body = http_get(url)
        if a_status != 200 or sha256(a_body) != expected["sha256"]:
            raise RuntimeError("HTTP verification failed for " + target)
        verified_urls[target] = {
            "status_code": a_status,
            "content_type": a_type,
            "sha256": sha256(a_body),
            "bytes": len(a_body),
        }
    fv_status, fv_final, fv_type, fv_body = http_get(SITE_URL.rstrip("/") + "/assets/favicon.svg")
    if fv_status != 200 or sha256(fv_body) != favicon_sha:
        raise RuntimeError("HTTP verification failed for favicon.svg")
except Exception:
    # Restore the previous homepage if a live HTTP check fails after the HTML upload.
    current_sha = api.hash("index.html").get("sha256")
    if current_sha == new_html_sha:
        api.upload_file(
            "index.html",
            io.BytesIO(old_html),
            overwrite=True,
            expected_target_sha256=new_html_sha,
            create_parents=False,
        )
    raise

report = {
    "status": "published_and_http_verified",
    "site_domain": "prom-skupka.ru",
    "homepage": {
        "path": "index.html",
        "bytes": len(html_bytes),
        "sha256": new_html_sha,
        "http_status": status,
        "http_content_type": content_type,
        "http_body_matches_uploaded_html": True,
        "final_url": final_url,
    },
    "photos": image_results,
    "uploaded_assets": uploaded_assets,
    "http_asset_checks": verified_urls,
    "favicon": {"path": "assets/favicon.svg", "sha256": favicon_sha, "http_status": fv_status},
    "backup": {"artifact": BACKUP_NAME, "sha256": live_hash, "bytes": len(old_html)},
    "semantic_html": True,
    "separate_photo_files": True,
    "inline_image_data_uri": False,
    "runtime_javascript": False,
    "database_modified": False,
    "credentials_emitted": False,
    "site_files_modified": True,
}
(artifacts / "homepage-deployment.json").write_text(json.dumps(report, ensure_ascii=True, indent=2), encoding="utf-8")
print("HOMEPAGE_DEPLOYMENT=SUCCESS")
print("HTML_SHA256=" + new_html_sha)
print("HTML_BYTES=" + str(len(html_bytes)))
print("PHOTO_FILES=" + str(len(image_results)))
print("HTTP_STATUS=" + str(status))
print("DATABASE_MODIFIED=false")
print("BACKUP_ARTIFACT=old-index.html")
