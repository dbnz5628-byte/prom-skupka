from __future__ import annotations
import base64, hashlib, io, json, os, re, sys, time, urllib.error
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlparse

sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

API_BASE = "https://api.crazyrouter.com/v1"
GENERATE_ENDPOINT = API_BASE + "/images/generations"
MODEL = "gpt-image-2.5-flare"
TARGET_SITE = "https://prom-skupka.ru/"
SOURCE_IMAGE = "https://promskupka.ru/images/event_6.jpg"
EXPECTED_OLD_HTML_SHA = "b765ae713a33266595f8b6d33e8f627aed6b3113adf750ab8025a74580138df9"
ASSET_PATH = "assets/event-6-hero-4k.png"
ASSET_URL = TARGET_SITE.rstrip("/") + "/" + ASSET_PATH
REQUESTED_SIZE = "3840x2160"

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def get_url(url: str, timeout: int = 120):
    req = Request(url, headers={"User-Agent": "CloudSandbox-Hero-Asset/1.0"})
    with urlopen(req, timeout=timeout) as response:
        return response.status, response.geturl(), response.headers.get("Content-Type", ""), response.read()

api = SiteFilesApiClient.from_environment()
artifacts = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
artifacts.mkdir(parents=True, exist_ok=True)
work = Path("hero-generation")
work.mkdir(parents=True, exist_ok=True)

# The credential is injected by the repository workflow from Actions Secrets.
api_key = os.environ.get("CRAZYROUTER_API_KEY", "").strip()
if not api_key:
    raise RuntimeError("CRAZYROUTER_API_KEY is not available in the sandbox runner environment.")

# Guard against overwriting a concurrently changed homepage.
current_html_hash = api.hash("index.html").get("sha256")
if current_html_hash != EXPECTED_OLD_HTML_SHA:
    raise RuntimeError("Live index.html changed after read-only preflight; refusing to overwrite.")
old_html = api.read_bytes("index.html")
if sha256(old_html) != EXPECTED_OLD_HTML_SHA:
    raise RuntimeError("Live index.html bytes do not match the preflight SHA-256.")
(artifacts / "old-index.html").write_bytes(old_html)

# Preserve the original image as a task artifact and re-check its dimensions before generation.
source_status, source_final, source_type, source_bytes = get_url(SOURCE_IMAGE, timeout=60)
if source_status != 200 or not source_type.lower().startswith("image/jpeg"):
    raise RuntimeError("The reference image URL did not return a JPEG with HTTP 200.")
if not source_bytes.startswith(b"\xff\xd8\xff"):
    raise RuntimeError("The reference image response is not a JPEG file.")
(artifacts / "event_6-source.jpg").write_bytes(source_bytes)

try:
    from PIL import Image
except ImportError:
    import subprocess
    subprocess.check_call([sys.executable, "-m", "pip", "install", "--quiet", "Pillow", "--disable-pip-version-check"])
    from PIL import Image

with Image.open(io.BytesIO(source_bytes)) as original:
    source_size = original.size
    original.verify()
if source_size != (500, 400):
    raise RuntimeError("The source image changed after preflight; refusing to use an unexpected reference.")

# The source picture is a small, dark, 500x400 photograph of large blue industrial
# refrigeration vessels, circular bolted end covers, steel pipework, fittings,
# and a crowded mechanical room. Generate a photorealistic panoramic re-render
# based on that visible subject; the reference URL is not sent as an API image input.
prompt = (
    "Create a premium ultra-photorealistic industrial photography image for the hero background "
    "of a Russian industrial refrigeration equipment buyback website. Recreate the subject matter "
    "of a real industrial machine room containing very large deep-blue painted horizontal "
    "shell-and-tube refrigeration vessels and pressure cylinders, with prominent round domed "
    "front end covers, circular bolted flanges, short connecting pipe sections, steel manifolds, "
    "valves, gauges and heavy industrial pipework. Keep the distinctive blue cylindrical vessels "
    "as the main subject, but improve the original dark low-resolution reference scene into a "
    "bright, professionally photographed, clean and sharply detailed industrial facility. "
    "Wide panoramic 16:9 landscape framing for a full-width website hero background. "
    "Compose the largest blue vessels and pipework in the RIGHT half and right-center of the frame; "
    "leave the LEFT third less busy with darker softly defocused industrial architecture and "
    "subtle blue-toned shadow detail so website text can be placed there under a color gradient. "
    "Show realistic painted metal surface texture, accurate circular bolted flanges, convincing "
    "industrial scale, natural reflections, fine pipework details, balanced cool daylight and "
    "cinematic but credible commercial industrial photography. The scene must look like a real "
    "photograph of industrial refrigeration equipment, not a 3D render, drawing, collage or website. "
    "No people, no signs, no labels, no writing, no letters, no numbers, no logos, no watermarks, "
    "no user-interface elements. Keep the machinery structurally plausible and crisp at 4K size."
)

payload = {
    "model": MODEL,
    "prompt": prompt,
    "n": 1,
    "size": REQUESTED_SIZE,
    "quality": "max",
    "output_format": "png",
    "background": "opaque"
}
request_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")
req = Request(
    GENERATE_ENDPOINT,
    data=request_bytes,
    headers={
        "Authorization": "Bearer " + api_key,
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "CloudSandbox-Crazyrouter-Image-Generation/1.0"
    },
    method="POST"
)

last_http_error = None
for api_attempt in range(2):
    try:
        with urlopen(req, timeout=900) as response:
            api_status = response.status
            api_content_type = response.headers.get("Content-Type", "")
            response_body = response.read(100 * 1024 * 1024 + 1)
        last_http_error = None
        break
    except urllib.error.HTTPError as exc:
        error_body = exc.read(4000).decode("utf-8", "replace")
        safe_body = error_body.replace(api_key, "[REDACTED]")
        if exc.code == 408 and api_attempt == 0:
            time.sleep(20)
            last_http_error = (exc.code, safe_body)
            continue
        raise RuntimeError("Crazyrouter image generation failed with HTTP " + str(exc.code) + ": " + safe_body) from None
    except Exception as exc:
        raise RuntimeError("Crazyrouter image generation request failed: " + type(exc).__name__ + ": " + str(exc).replace(api_key, "[REDACTED]")) from None
if last_http_error is not None:
    raise RuntimeError("Crazyrouter upstream timed out twice with HTTP " + str(last_http_error[0]) + ": " + last_http_error[1])

if api_status != 200:
    raise RuntimeError("Crazyrouter image generation returned unexpected HTTP status " + str(api_status))
if len(response_body) > 10 * 1024 * 1024:
    raise RuntimeError("Crazyrouter API JSON response exceeded the 10 MiB response limit.")
try:
    api_response = json.loads(response_body.decode("utf-8"))
except Exception:
    raise RuntimeError("Crazyrouter returned a non-JSON response.") from None

data = api_response.get("data") if isinstance(api_response, dict) else None
if not isinstance(data, list) or not data or not isinstance(data[0], dict):
    safe = json.dumps(api_response, ensure_ascii=True)[:3000].replace(api_key, "[REDACTED]")
    raise RuntimeError("Crazyrouter response does not contain data[0]: " + safe)
item = data[0]
if isinstance(item.get("url"), str) and item["url"].startswith("https://"):
    generated_url = item["url"]
    gen_status, gen_final_url, gen_content_type, generated_bytes = get_url(generated_url, timeout=180)
    if gen_status != 200:
        raise RuntimeError("Generated image download returned HTTP " + str(gen_status))
elif isinstance(item.get("b64_json"), str):
    try:
        generated_bytes = base64.b64decode(item["b64_json"], validate=True)
    except Exception:
        raise RuntimeError("Crazyrouter returned invalid base64 image data.") from None
    gen_final_url = None
    gen_content_type = "image/png"
else:
    raise RuntimeError("Crazyrouter response contains neither a downloadable HTTPS url nor b64_json.")

if not generated_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
    raise RuntimeError("Crazyrouter output is not a PNG image.")
generated_path = work / "event-6-hero-4k.png"
generated_path.write_bytes(generated_bytes)
with Image.open(generated_path) as image:
    output_size = image.size
    output_mode = image.mode
    image.verify()
if output_size != (3840, 2160):
    raise RuntimeError("Crazyrouter generated " + str(output_size) + " instead of the requested 3840x2160; refusing to publish.")
image_sha = sha256(generated_bytes)
(artifacts / "event-6-hero-4k.png").write_bytes(generated_bytes)

# Confirm that the new public path is not already occupied; upload as a new asset only.
api.upload_file(ASSET_PATH, generated_path, overwrite=False, create_parents=True)
remote_asset_hash = api.hash(ASSET_PATH).get("sha256")
if remote_asset_hash != image_sha:
    raise RuntimeError("The uploaded hero image SHA-256 does not match the generated PNG.")

# Change only the .hero background, the hero grid width and the now-obsolete inline hero figure.
html = old_html.decode("utf-8-sig")
old_hero_background = "padding:48px 0;background:linear-gradient(120deg,#f8fcff,#e8f5fd 60%,#d7effc)"
new_hero_background = (
    "padding:48px 0;background-color:#edf7fd;"
    "background-image:linear-gradient(90deg,rgba(237,247,253,1) 0%,"
    "rgba(237,247,253,.98) 24%,rgba(237,247,253,.91) 39%,"
    "rgba(237,247,253,.72) 54%,rgba(237,247,253,.36) 70%,"
    "rgba(237,247,253,.10) 86%,rgba(237,247,253,0) 100%),"
    "url('/assets/event-6-hero-4k.png');"
    "background-size:cover,cover;background-position:center,right center;"
    "background-repeat:no-repeat"
)
if html.count(old_hero_background) != 1:
    raise RuntimeError("Expected .hero background style was not found exactly once.")
html = html.replace(old_hero_background, new_hero_background, 1)

old_grid = ".hero-grid{display:grid;grid-template-columns:.94fr 1.06fr;gap:40px;align-items:center}"
new_grid = ".hero-grid{display:grid;grid-template-columns:minmax(0,680px);gap:40px;align-items:center;min-height:440px}"
if html.count(old_grid) != 1:
    raise RuntimeError("Expected .hero-grid rule was not found exactly once.")
html = html.replace(old_grid, new_grid, 1)

hero_photo_pattern = re.compile(r'<figure class="hero-photo">.*?</figure>', re.S)
html, removed_count = hero_photo_pattern.subn("", html, count=1)
if removed_count != 1:
    raise RuntimeError("Expected the old inline .hero-photo figure was not found exactly once.")

# Strengthen the color cover on narrow screens while retaining the image on the right.
mobile_rule = "@media(max-width:760px){.wrap{width:calc(100% - 32px)}"
mobile_replacement = (
    "@media(max-width:760px){.hero{background-image:"
    "linear-gradient(90deg,rgba(237,247,253,.99) 0%,rgba(237,247,253,.95) 48%,"
    "rgba(237,247,253,.74) 100%),url('/assets/event-6-hero-4k.png');"
    "background-position:center,right center}"
    ".wrap{width:calc(100% - 32px)}"
)
if html.count(mobile_rule) != 1:
    raise RuntimeError("Expected mobile CSS media rule was not found exactly once.")
html = html.replace(mobile_rule, mobile_replacement, 1)

if 'class="hero"' not in html or "url('/assets/event-6-hero-4k.png')" not in html:
    raise RuntimeError("The updated HTML does not reference the new hero background.")
if '<figure class="hero-photo">' in html:
    raise RuntimeError("The previous inline hero photo remains in the markup.")
if re.search(r'data:image/', html, re.I):
    raise RuntimeError("The page unexpectedly contains an inline data image.")
new_html_bytes = html.encode("utf-8")
new_html_sha = sha256(new_html_bytes)
new_html_path = work / "index.html"
new_html_path.write_bytes(new_html_bytes)

# Replace the current homepage with a SHA-guarded update; rollback if live verification fails.
api.upload_file(
    "index.html",
    new_html_path,
    overwrite=True,
    expected_target_sha256=EXPECTED_OLD_HTML_SHA,
    create_parents=False,
)
try:
    status, final_url, content_type, response_html = get_url(TARGET_SITE, timeout=60)
    if status != 200 or sha256(response_html) != new_html_sha:
        raise RuntimeError("The public homepage response does not match the uploaded HTML.")
    if urlparse(final_url).hostname != "prom-skupka.ru":
        raise RuntimeError("The homepage redirected to an unexpected domain.")
    page_text = response_html.decode("utf-8", "replace")
    if "url('/assets/event-6-hero-4k.png')" not in page_text or 'class="hero"' not in page_text:
        raise RuntimeError("The live HTML does not contain the new .hero background rule.")

    asset_status, asset_final_url, asset_type, asset_body = get_url(ASSET_URL, timeout=90)
    if asset_status != 200 or sha256(asset_body) != image_sha:
        raise RuntimeError("The live hero background image failed HTTP or SHA-256 verification.")
    if not asset_type.lower().startswith("image/png"):
        raise RuntimeError("The live hero background asset is not served as image/png.")
except Exception:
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
    "status": "generated_and_published_http_verified",
    "site_domain": "prom-skupka.ru",
    "source_image": {
        "url": SOURCE_IMAGE,
        "bytes": len(source_bytes),
        "sha256": sha256(source_bytes),
        "dimensions": [source_size[0], source_size[1]]
    },
    "crazyrouter": {
        "endpoint": GENERATE_ENDPOINT,
        "model": MODEL,
        "http_status": api_status,
        "requested_size": REQUESTED_SIZE,
        "requested_quality": "max",
        "output_format": "png",
        "output_dimensions": [output_size[0], output_size[1]],
        "output_mode": output_mode,
        "output_bytes": len(generated_bytes),
        "output_sha256": image_sha,
        "response_content_type": api_content_type,
        "image_download_content_type": gen_content_type,
        "image_download_final_url": gen_final_url
    },
    "published_asset": {
        "path": ASSET_PATH,
        "url": ASSET_URL,
        "http_status": asset_status,
        "content_type": asset_type,
        "bytes": len(asset_body),
        "sha256": sha256(asset_body),
        "matches_generated_png": True
    },
    "homepage": {
        "path": "index.html",
        "bytes": len(new_html_bytes),
        "sha256": new_html_sha,
        "http_status": status,
        "content_type": content_type,
        "final_url": final_url,
        "matches_uploaded_html": True,
        "class_hero_background_updated": True,
        "left_color_gradient_to_right_photo": True,
        "old_inline_hero_image_removed": True
    },
    "backup": {
        "artifact": "old-index.html",
        "bytes": len(old_html),
        "sha256": EXPECTED_OLD_HTML_SHA
    },
    "database_modified": False,
    "credentials_emitted": False,
    "site_files_modified": True
}
(artifacts / "hero-deployment.json").write_text(json.dumps(report, ensure_ascii=True, indent=2), encoding="utf-8")
print("CRAZYROUTER_IMAGE_GENERATION=SUCCESS")
print("GENERATED_IMAGE_DIMENSIONS=" + str(output_size[0]) + "x" + str(output_size[1]))
print("IMAGE_BYTES=" + str(len(generated_bytes)))
print("HOMEPAGE_HTTP_STATUS=" + str(status))
print("BACKGROUND_IMAGE_HTTP_STATUS=" + str(asset_status))
print("DATABASE_MODIFIED=false")
print("API_KEY_PRINTED=false")
