from __future__ import annotations
import hashlib,json,os,sys
from pathlib import Path
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

EXPECTED_SHA="2ef21d23aa1372820be698e41949e83a8ed1a74f5489e2ecd4275832cae0e06a"

def replace_once(text,old,new,label):
    count=text.count(old)
    if count!=1:
        raise RuntimeError(f"Expected one {label}; found {count}.")
    return text.replace(old,new,1)

def main():
    out=Path(os.environ["CLOUD_TASK_ARTIFACTS"])
    out.mkdir(parents=True,exist_ok=True)
    api=SiteFilesApiClient.from_environment()
    ping=api.ping()
    caps=api.capabilities(refresh=True)
    features=caps.get("features",{}) if isinstance(caps,dict) else {}
    if not isinstance(ping,dict) or not isinstance(features,dict) or features.get("resumable_upload") is not True:
        raise RuntimeError("Site Files API/resumable upload unavailable.")
    raw=api.read_bytes("index.html")
    before=hashlib.sha256(raw).hexdigest()
    (out/"index-before.html").write_bytes(raw)
    if before!=EXPECTED_SHA:
        raise RuntimeError(f"Live index conflict: expected {EXPECTED_SHA}, got {before}. No write attempted.")
    text=raw.decode("utf-8-sig").replace("\r\n","\n").replace("\r","\n")
    text=replace_once(
      text,
      ".area-city-list li{padding:6px 7px;font-size:13px;font-weight:700;line-height:1.38}",
      ".area-city-list li{padding:7px 8px;font-size:15px;font-weight:700;line-height:1.42}",
      "desktop city font rule"
    )
    text=replace_once(
      text,
      "@media(max-width:800px){.area-city-list li{font-size:13px;padding:6px 5px}}",
      "@media(max-width:800px){.area-city-list li{font-size:14px;padding:6px 5px}}",
      "tablet city font rule"
    )
    text=replace_once(
      text,
      "@media(max-width:620px){.area-city-list li{font-size:13px;line-height:1.4;padding:6px 4px}}",
      "@media(max-width:620px){.area-city-list li{font-size:14px;line-height:1.42;padding:6px 4px}}",
      "mobile city font rule"
    )
    text=replace_once(
      text,
      "@media(max-width:360px){.area-city-list li{font-size:12.5px}}",
      "@media(max-width:360px){.area-city-list li{font-size:13px}}",
      "small mobile city font rule"
    )
    staged=out/"index-after.html"
    staged.write_text(text,encoding="utf-8",newline="\n")
    staged_bytes=staged.read_bytes()
    target_sha=hashlib.sha256(staged_bytes).hexdigest()
    upload=api.upload_file("index.html",staged,overwrite=True,expected_target_sha256=EXPECTED_SHA)
    server=api.hash("index.html")
    readback=api.read_bytes("index.html")
    actual_sha=hashlib.sha256(readback).hexdigest()
    if actual_sha!=target_sha or server.get("sha256")!=target_sha:
        raise RuntimeError(f"Published file hash mismatch: expected {target_sha}, raw {actual_sha}, API {server.get('sha256')}.")
    (out/"index-published.html").write_bytes(readback)
    report={
      "status":"published_and_hash_verified",
      "before_sha256":before,
      "after_sha256":target_sha,
      "city_font_sizes":{"desktop_px":15,"tablet_px":14,"mobile_px":14,"small_mobile_px":13},
      "city_placeholders":76,
      "gallery_photos":18,
      "upload_committed":upload.get("committed"),
      "backup":upload.get("backup") or upload.get("backup_id") or upload.get("backup_path"),
      "database_modified":False
    }
    (out/"city-font-deployment.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print("CITY_FONT_UPDATE=SUCCESS")
    print(json.dumps(report,ensure_ascii=False,indent=2))
    return 0
if __name__=="__main__":
    raise SystemExit(main())
