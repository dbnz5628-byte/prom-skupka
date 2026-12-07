import json, os, sys
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api = SiteFilesApiClient.from_environment()
root = api.list_dir("", limit=1000)
items = api.walk_all("", limit=500, max_depth=5, max_entries=30000, include_hidden=False)

def entry_path(x):
    return x.get("path") or x.get("relative_path") or x.get("name") or ""

def entry_type(x):
    return (x.get("type") or x.get("kind") or "").lower()

dirs, files = [], []
for item in items:
    p = entry_path(item)
    typ = entry_type(item)
    if typ in ("directory", "dir", "folder") or item.get("is_dir") is True:
        dirs.append(p)
    elif typ in ("file", ""):
        files.append(p)

keywords = ("contact", "geograph", "page", "city", "service-area", "content", "footer", "header", "index")
interesting = sorted(p for p in files if p.lower().endswith((".php", ".css", ".js", ".json")) and any(k in p.lower() for k in keywords))
top_dirs = sorted(p for p in dirs if p and p.count("/") <= 1)
result = {
    "status": "success",
    "root_listing_keys": sorted(root.keys()),
    "root_listing_sample": root.get("items", [])[:80],
    "top_directories": top_dirs[:250],
    "relevant_files": interesting[:500],
    "walk_count": len(items),
    "directory_count": len(dirs),
    "file_count": len(files)
}
out = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True, exist_ok=True)
(out / "site-tree-summary.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(result, ensure_ascii=False, indent=2))
