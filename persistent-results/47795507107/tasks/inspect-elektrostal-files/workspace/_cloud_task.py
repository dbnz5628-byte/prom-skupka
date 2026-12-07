from __future__ import annotations
import json, os, sys
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api = SiteFilesApiClient.from_environment()
result = {
  "elektrostal": api.list_dir("elektrostal", limit=200, cursor=0),
  "aprelevka": api.list_dir("aprelevka", limit=200, cursor=0),
  "assets_equipment_gallery": api.list_dir("assets/equipment-gallery", limit=200, cursor=0),
  "assets_root": api.list_dir("assets", limit=200, cursor=0),
}
out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True, exist_ok=True)
(out / "city-and-gallery-inventory.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
for name, data in result.items():
    print("\\n### " + name)
    print(json.dumps(data, ensure_ascii=False, indent=2)[:12000])
print("TASK_FINISHED")
