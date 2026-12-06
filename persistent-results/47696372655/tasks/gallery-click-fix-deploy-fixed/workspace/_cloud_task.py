from __future__ import annotations
import hashlib, json, os, sys
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

EXPECTED_SHA = "0fb5e66bf6c8bcbffcc242cd4c3e9f3c830a43da36f2129c36e8d088eb5eee23"

def replace_once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise RuntimeError(f"Expected exactly one {label} fragment; found {count}.")
    return text.replace(old, new, 1)

def main():
    out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
    out.mkdir(parents=True, exist_ok=True)
    api = SiteFilesApiClient.from_environment()
    handler = api.handler_capabilities()
    ping = api.ping()
    caps = api.capabilities(refresh=True)
    features = caps.get("features", {}) if isinstance(caps, dict) else {}
    if not isinstance(ping, dict):
        raise RuntimeError("Site Files API is unreachable; no update attempted.")
    if not isinstance(features, dict) or features.get("resumable_upload") is not True:
        raise RuntimeError("Resumable upload is not available; no update attempted.")

    raw = api.read_bytes("index.html")
    before_sha = hashlib.sha256(raw).hexdigest()
    (out / "index-before.html").write_bytes(raw)
    if before_sha != EXPECTED_SHA:
        raise RuntimeError(f"Live index SHA mismatch: expected {EXPECTED_SHA}, got {before_sha}. No update attempted.")
    text = raw.decode("utf-8-sig")
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    text = replace_once(
        text,
        "var pointer=null,startX=0,startY=0,baseX=0,dragMoved=false;",
        "var pointer=null,startX=0,startY=0,baseX=0,dragMoved=false,pointerCaptured=false;",
        "main carousel pointer state"
    )
    text = replace_once(
        text,
        "    pointer=event.pointerId;startX=event.clientX;startY=event.clientY;\n    baseX=-current*stepSize();dragMoved=false;",
        "pointer=event.pointerId;startX=event.clientX;startY=event.clientY;\n    baseX=-current*stepSize();dragMoved=false;pointerCaptured=false;",
        "main carousel pointer-down state"
    )
    text = replace_once(
        text,
        "    try{viewport.setPointerCapture(event.pointerId);}catch(ignore){}\n",
        "",
        "eager pointer capture"
    )
    text = replace_once(
        text,
        "      dragMoved=true;\n      event.preventDefault();",
        "      dragMoved=true;\n      if(!pointerCaptured){try{viewport.setPointerCapture(event.pointerId);pointerCaptured=true;}catch(ignore){}}\n      event.preventDefault();",
        "deferred pointer capture"
    )
    text = replace_once(
        text,
        "    pointer=null;\n    viewport.classList.remove('is-dragging');",
        "    pointer=null;pointerCaptured=false;\n    viewport.classList.remove('is-dragging');",
        "main carousel pointer release"
    )
    text = replace_once(
        text,
        "  root.querySelectorAll('.area-city-link').forEach(function(link){",
        "  document.querySelectorAll('.area-city-link').forEach(function(link){",
        "city placeholder link listener scope"
    )

    checks = {
        "eager_capture_removed": "try{viewport.setPointerCapture(event.pointerId);}catch(ignore){}" not in text,
        "capture_deferred": "if(!pointerCaptured){try{viewport.setPointerCapture(event.pointerId);pointerCaptured=true;}catch(ignore){}}" in text,
        "city_link_listener_is_global": "document.querySelectorAll('.area-city-link')" in text,
        "gallery_slides": text.count('class="gallery-slide"') == 18,
        "city_links": text.count('class="area-city-link"') == 76,
    }
    if not all(checks.values()):
        raise RuntimeError(f"Post-edit source integrity checks failed: {checks}")

    staged = out / "index-after.html"
    staged.write_text(text, encoding="utf-8", newline="\n")
    staged_bytes = staged.read_bytes()
    target_sha = hashlib.sha256(staged_bytes).hexdigest()
    upload = api.upload_file(
        "index.html",
        staged,
        overwrite=True,
        expected_target_sha256=EXPECTED_SHA,
    )
    server_hash = api.hash("index.html")
    readback = api.read_bytes("index.html")
    readback_sha = hashlib.sha256(readback).hexdigest()
    if readback_sha != target_sha or server_hash.get("sha256") != target_sha:
        raise RuntimeError(f"Index deployment verification failed: target={target_sha}, raw={readback_sha}, api={server_hash.get('sha256')}.")
    (out / "index-published.html").write_bytes(readback)

    deploy = {
        "status": "published_and_hash_verified",
        "file": "index.html",
        "before_sha256": before_sha,
        "after_sha256": target_sha,
        "after_bytes": len(readback),
        "backup": upload.get("backup") or upload.get("backup_id") or upload.get("backup_path"),
        "upload_committed": upload.get("committed"),
        "changes": [
            "Main slider pointer capture is deferred until a horizontal drag begins",
            "Ordinary clicks on photo slides are no longer retargeted away from the slide button",
            "City placeholder click prevention is bound at document level"
        ],
        "database_modified": False
    }
    (out / "gallery-click-fix-deployment.json").write_text(json.dumps(deploy, ensure_ascii=False, indent=2), encoding="utf-8")
    print("GALLERY_CLICK_FIX_DEPLOYMENT=SUCCESS")
    print(json.dumps(deploy, ensure_ascii=False, indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
