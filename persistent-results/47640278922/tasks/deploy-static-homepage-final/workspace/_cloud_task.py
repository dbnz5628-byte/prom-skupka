from __future__ import annotations
import base64, hashlib, json, os, sys, tempfile, urllib.request
from pathlib import Path
from urllib.parse import urlparse
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

SITE_URL = "https://prom-skupka.ru/"
EXPECTED_HTML_SHA256 = "e16601a6adc498dcc99e8bc5cb59cbd543d5c5dfa315520a9c66554751539816"
EXPECTED_IMAGE_SHA256 = "d86ebf1503a23dd73bb4c5ce56e5910c02e84365a0b1943ede0e3b0dddb8d2cc"
SOURCE = Path("input/index.html")

def main() -> int:
    if not SOURCE.is_file():
        raise FileNotFoundError(f"Task input is missing: {SOURCE}")
    raw = SOURCE.read_bytes()
    normalized = raw.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    html_sha = hashlib.sha256(normalized).hexdigest()
    if html_sha != EXPECTED_HTML_SHA256:
        raise RuntimeError(f"Normalized HTML SHA-256 mismatch: expected {EXPECTED_HTML_SHA256}, got {html_sha}")
    if b"<!doctype html>" not in normalized[:256].lower():
        raise RuntimeError("The homepage input is not a valid HTML document.")
    if b"max-width: 1920px" not in normalized:
        raise RuntimeError("The homepage is missing its 1920px content-width limit.")
    marker = b"data:image/jpeg;base64,"
    start = normalized.find(marker)
    if start < 0:
        raise RuntimeError("The homepage is missing its embedded JPEG image.")
    payload = normalized[start + len(marker):].split(b'"', 1)[0].strip()
    image = base64.b64decode(payload, validate=True)
    image_sha = hashlib.sha256(image).hexdigest()
    if image_sha != EXPECTED_IMAGE_SHA256 or not image.startswith(b"\xff\xd8\xff"):
        raise RuntimeError(f"Embedded JPEG integrity check failed: {image_sha}")

    api = SiteFilesApiClient.from_environment()
    features = api.capabilities(refresh=True).get("features", {})
    if not isinstance(features, dict) or features.get("resumable_upload") is not True:
        raise RuntimeError("The connected Site Handler does not advertise resumable_upload.")
    if api.exists("index.html"):
        raise RuntimeError("Root index.html now exists; refusing to overwrite an existing homepage.")

    with tempfile.TemporaryDirectory(prefix="prom-skupka-homepage-") as temp_dir:
        normalized_path = Path(temp_dir) / "index.html"
        normalized_path.write_bytes(normalized)
        upload = api.upload_file("index.html", normalized_path, overwrite=False, create_parents=False)

    remote = api.hash("index.html")
    remote_sha = remote.get("sha256")
    if remote_sha != EXPECTED_HTML_SHA256:
        raise RuntimeError(f"Uploaded file hash mismatch: expected {EXPECTED_HTML_SHA256}, got {remote_sha}")

    http = {
        "checked": False, "status_code": None, "final_url": None, "content_type": None,
        "body_sha256": None, "body_matches_uploaded_file": False,
        "final_host_is_requested_domain": False, "error": None,
    }
    try:
        request = urllib.request.Request(
            SITE_URL,
            headers={"User-Agent": "CloudSandbox-Homepage-Verification/1.0", "Accept-Encoding": "identity"},
            method="GET",
        )
        with urllib.request.urlopen(request, timeout=30) as response:
            body = response.read(2_000_000)
            final_url = response.geturl()
            final_host = (urlparse(final_url).hostname or "").lower()
            body_sha = hashlib.sha256(body).hexdigest()
            http.update({
                "checked": True,
                "status_code": getattr(response, "status", None),
                "final_url": final_url,
                "content_type": response.headers.get("Content-Type"),
                "body_sha256": body_sha,
                "body_matches_uploaded_file": body_sha == EXPECTED_HTML_SHA256,
                "final_host_is_requested_domain": final_host in {"prom-skupka.ru", "www.prom-skupka.ru"},
            })
    except Exception as exc:
        http["error"] = f"{type(exc).__name__}: {str(exc)[:500]}"

    verified = (
        http["checked"] and http["status_code"] == 200 and
        http["body_matches_uploaded_file"] and http["final_host_is_requested_domain"]
    )
    result = {
        "status": "uploaded_and_http_verified" if verified else "uploaded_site_files_verified_http_pending",
        "site_domain": "prom-skupka.ru",
        "site_file": "index.html",
        "source_bytes_after_normalization": len(normalized),
        "html_sha256": EXPECTED_HTML_SHA256,
        "embedded_image_bytes": len(image),
        "embedded_image_sha256": image_sha,
        "upload_committed": upload.get("committed") is True,
        "remote_bytes": remote.get("bytes"),
        "remote_sha256": remote_sha,
        "http_verification": http,
        "site_files_modified": True,
        "database_modified": False,
        "credentials_emitted": False,
        "backup_created": False,
        "backup_reason": "index.html did not exist before deployment; this is a new root homepage file.",
    }
    out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
    out.mkdir(parents=True, exist_ok=True)
    (out / "homepage-deployment.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print("HOMEPAGE_UPLOAD_COMMITTED=" + str(upload.get("committed") is True))
    print("HOMEPAGE_HTML_SHA256_MATCH=" + str(remote_sha == EXPECTED_HTML_SHA256))
    print("HOMEPAGE_EMBEDDED_IMAGE_SHA256_MATCH=" + str(image_sha == EXPECTED_IMAGE_SHA256))
    print("HOMEPAGE_HTTP_VERIFIED=" + str(verified))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
