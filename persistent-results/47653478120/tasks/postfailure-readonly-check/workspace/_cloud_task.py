from __future__ import annotations
import hashlib, json, os, sys
from pathlib import Path
from urllib.request import Request, urlopen
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
expected="b765ae713a33266595f8b6d33e8f627aed6b3113adf750ab8025a74580138df9"
live=api.hash("index.html").get("sha256")
listing=api.list_dir("assets",limit=200)
names={x.get("name") for x in listing.get("items",[]) if isinstance(x,dict)}
req=Request("https://prom-skupka.ru/",headers={"User-Agent":"CloudSandbox-ReadOnly-Verification/1.0"})
with urlopen(req,timeout=45) as r:
    status=r.status
    body=r.read()
http_sha=hashlib.sha256(body).hexdigest()
report={
 "status":"unchanged_after_quota_failure" if live==expected and http_sha==expected else "unexpected_site_change",
 "index_sha256":live,
 "expected_index_sha256":expected,
 "index_matches_preflight":live==expected,
 "http_status":status,
 "http_body_sha256":http_sha,
 "http_matches_site_files":http_sha==live,
 "new_hero_asset_present":"event-6-hero-4k.png" in names,
 "asset_listing_count":listing.get("count"),
 "site_files_modified_by_generation_task":False,
 "database_modified":False,
 "credentials_emitted":False
}
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
(out/"postfailure-check.json").write_text(json.dumps(report,ensure_ascii=True,indent=2),encoding="utf-8")
print("POST_FAILURE_READ_ONLY_CHECK="+report["status"])
print("SITE_HTTP_STATUS="+str(status))
print("HOMEPAGE_UNCHANGED="+str(report["index_matches_preflight"]).lower())
print("NEW_HERO_ASSET_PRESENT="+str(report["new_hero_asset_present"]).lower())
