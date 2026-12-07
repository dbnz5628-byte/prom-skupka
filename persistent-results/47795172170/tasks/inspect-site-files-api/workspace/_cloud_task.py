from __future__ import annotations
import inspect, json, os, sys
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api = SiteFilesApiClient.from_environment()
items = []
for name in dir(api):
    if name.startswith("_"):
        continue
    value = getattr(api, name)
    if callable(value):
        try:
            signature = str(inspect.signature(value))
        except Exception:
            signature = "(signature unavailable)"
        items.append({"name": name, "signature": signature})
result = {"methods": items}
out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True, exist_ok=True)
(out / "site-files-api-methods.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(result, ensure_ascii=False, indent=2))
print("TASK_FINISHED")
