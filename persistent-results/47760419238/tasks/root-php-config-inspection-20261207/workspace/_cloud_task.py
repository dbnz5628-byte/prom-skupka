import json, os, sys
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
art=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); art.mkdir(parents=True,exist_ok=True)
out={}
for p in ["php-site-preview/app/config/site.php","php-site-preview/app/bootstrap.php","php-site-preview/index.php","php-site-preview/.htaccess"]:
    b=api.read_bytes(p)
    out[p]={"bytes":len(b),"text":b.decode("utf-8")}
(art/"preview-entry-config.json").write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({p:{"bytes":v["bytes"],"text":v["text"]} for p,v in out.items()},ensure_ascii=False,indent=2))
