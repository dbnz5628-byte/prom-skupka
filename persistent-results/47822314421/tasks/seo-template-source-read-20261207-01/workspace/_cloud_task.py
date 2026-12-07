from __future__ import annotations
import json, os, sys
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
paths=[
 ".htaccess","robots.txt","sitemap.xml","index.php","index.html",
 "app/.htaccess","app/bootstrap.php","app/config/site.php","app/config/pages.php",
 "app/config/cities.php","app/views/header.php","app/views/footer.php",
 "app/views/content-page.php","app/views/homepage-legacy-content.php",
 "app/views/homepage-legacy-scripts.php",
 "app/views/partials/equipment-detail.php","app/views/partials/equipment-index-content.php",
 "app/views/partials/services-content.php","app/views/partials/prices-content.php",
 "app/views/partials/gallery-content.php","app/views/partials/geography-content.php",
 "about/index.php","equipment/index.php","equipment/chillers/index.php",
 "services/index.php","prices/index.php","gallery/index.php","geography/index.php",
 "contacts/index.php","privacy-policy/index.php","personal-data-consent/index.php","site-owner-info/index.php",
 "php-site-preview/index.php","php-site-preview/app/views/header.php","php-site-preview/app/views/content-page.php"
]
out={}
for p in paths:
 try:
  b=api.read_bytes(p)
  out[p]={"size":len(b),"text":b.decode("utf-8-sig",errors="replace")[:220000]}
 except Exception as e:
  out[p]={"error":type(e).__name__+": "+str(e)[:250]}
art=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); art.mkdir(parents=True,exist_ok=True)
(art/"seo-template-source-read.json").write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding="utf-8")
summary={p:({"size":x.get("size"),"error":x.get("error")} if "text" in x else x) for p,x in out.items()}
print(json.dumps(summary,ensure_ascii=False,indent=2))
