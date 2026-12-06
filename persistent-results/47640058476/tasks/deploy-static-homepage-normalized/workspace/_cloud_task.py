from __future__ import annotations
import hashlib, json, os, sys, tempfile, urllib.request
from pathlib import Path
from urllib.parse import urlparse
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

SITE_URL = "https://prom-skupka.ru/"
EXPECTED_SHA256 = "9798434b479948ade94b0c7d2d08ec30cd2d62c5efb1c822762fb53e192cafb1"
SOURCE = Path("input/index.html")

def main() -> int:
    if not SOURCE.is_file():
        raise FileNotFoundError(f"Task input is missing: {SOURCE}")
    raw = SOURCE.read_bytes()
    # Windows checkout may convert repository LF line endings to CRLF.
    # Normalize before computing the deployment checksum and before upload.
    normalized = raw.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    local_sha = hashlib.sha256(normalized).hexdigest()
    if local_sha != EXPECTED_SHA256:
        raise RuntimeError(f"Input SHA-256 mismatch after newline normalization: expected {EXPECTED_SHA256}, got {local_sha}")
    if b"<!doctype html>" not in normalized[:256].lower():
        raise RuntimeError("The homepage input is not a valid HTML document.")
    if b"max-width: 1920px" not in normalized or b"data:image/jpeg;base64," not in normalized:
        raise RuntimeError("The homepage input is missing the 1920px layout limit or embedded visual.")

    api = SiteFilesApiClient.from_environment()
    capabilities = api.capabilities(refresh=True)
    features = capabilities.get("features", {})
    if not isinstance(features, dict) or features.get("resumable_upload") is not True:
        raise RuntimeError("The connected Site Handler does not advertise resumable_upload.")
    if api.exists("index.html"):
        raise RuntimeError("Root index.html now exists; refusing to overwrite an existing homepage.")

    with tempfile.TemporaryDirectory(prefix="prom-skupka-homepage-") as temp_dir:
        normalized_path = Path(temp_dir) / "index.html"
        normalized_path.write_bytes(normalized)
        upload = api.upload_file(
            "index.html",
            normalized_path,
            overwrite=False,
            create_parents=False,
        )

    remote = api.hash("index.html")
    remote_sha = remote.get("sha256")
    if remote_sha != EXPECTED_SHA256:
        raise RuntimeError(f"Uploaded file hash mismatch: expected {EXPECTED_SHA256}, got {remote_sha}")

    http = {
        "checked": False,
        "status_code": None,
        "final_url": None,
        "content_type": None,
        "body_sha256": None,
        "body_matches_uploaded_file": False,
        "final_host_is_requested_domain": False,
        "error": None,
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
                "body_matches_uploaded_file": body_sha == EXPECTED_SHA256,
                "final_host_is_requested_domain": final_host in {"prom-skupka.ru", "www.prom-skupka.ru"},
            })
    except Exception as exc:
        http["error"] = f"{type(exc).__name__}: {str(exc)[:500]}"

    result = {
        "status": "uploaded_and_verified" if http["body_matches_uploaded_file"] and http["final_host_is_requested_domain"] else "uploaded_http_verification_incomplete",
        "site_domain": "prom-skupka.ru",
        "site_file": "index.html",
        "source_bytes_after_newline_normalization": len(normalized),
        "source_sha256": EXPECTED_SHA256,
        "upload_committed": upload.get("committed") is True,
        "remote_bytes": remote.get("bytes"),
        "remote_sha256": remote_sha,
        "http_verification": http,
        "site_files_modified": True,
        "database_modified": False,
        "credentials_emitted": False,
        "backup_created": False,
        "backup_reason": "index.html was confirmed absent before deployment; this was a new file, not an overwrite.",
    }
    out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
    out.mkdir(parents=True, exist_ok=True)
    (out / "homepage-deployment.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print("HOMEPAGE_UPLOAD_COMMITTED=" + str(upload.get("committed") is True))
    print("HOMEPAGE_REMOTE_SHA256_MATCH=" + str(remote_sha == EXPECTED_SHA256))
    print("HOMEPAGE_HTTP_BODY_MATCH=" + str(http["body_matches_uploaded_file"]))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if result["status"] != "uploaded_and_verified":
        raise RuntimeError("Homepage file was uploaded, but HTTP delivery could not yet be verified; inspect homepage-deployment.json.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
