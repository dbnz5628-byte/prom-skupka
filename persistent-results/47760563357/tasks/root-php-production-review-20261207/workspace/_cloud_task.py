import json, os, sys
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
art=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); art.mkdir(parents=True,exist_ok=True)
paths=["php-site-preview/app/views/header.php","php-site-preview/app/views/footer.php","php-site-preview/app/config/pages.php","php-site-preview/app/views/content-page.php"]
out={p:api.read_bytes(p).decode("utf-8") for p in paths}
(art/"preview-production-review.json").write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding="utf-8")
for p,s in out.items():
 print("\n--- "+p+" ---\n"+s[:12000])
