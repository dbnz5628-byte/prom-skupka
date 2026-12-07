import json, os, sys
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient, SiteHandlerError

api = SiteFilesApiClient.from_environment()
paths = [
 "contacts/index.php",
 "geography/index.php",
 "app/config/pages.php",
 "app/views/content-page.php",
 "app/views/partials/service-area.php",
 "app/views/partials/quote-modal.php",
 "app/views/footer.php",
 "app/views/header.php",
 "assets/css/site.css",
 "assets/js/mail-forms.js",
]
files = {}
missing = []
for path in paths:
    try:
        raw = api.read_bytes(path)
        files[path] = raw.decode("utf-8-sig")
    except Exception as exc:
        missing.append({"path": path, "error": type(exc).__name__})
listing = {}
for path in ["app/views/partials", "assets/css", "assets/js"]:
    try:
        listing[path] = api.list_dir(path, limit=500).get("items", [])
    except Exception as exc:
        listing[path] = [{"error":type(exc).__name__}]
result = {"status":"success","files":files,"missing":missing,"directory_listing":listing}
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True,exist_ok=True)
(out/"page-source-bundle.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
for path,text in files.items():
    print(f"--- {path} ({len(text)} chars) ---")
    print(text)
print("MISSING:",json.dumps(missing,ensure_ascii=False))
print("DIRECTORIES:",json.dumps(listing,ensure_ascii=False))
