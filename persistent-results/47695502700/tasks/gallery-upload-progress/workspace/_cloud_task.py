from __future__ import annotations
import hashlib,json,os,sys
from pathlib import Path
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

def main():
  api=SiteFilesApiClient.from_environment()
  result={"status":"read_only","site_files_modified":False,"database_modified":False}
  ping=api.ping()
  result["site_files_api_reachable"]=isinstance(ping,dict)
  raw=api.read_bytes("index.html")
  result["index_bytes"]=len(raw)
  result["index_sha256"]=hashlib.sha256(raw).hexdigest()
  try:
    result["gallery_directory"]=api.list_dir("assets/equipment-gallery",limit=100)
    items=result["gallery_directory"].get("items",[])
    result["gallery_file_count"]=len(items)
    result["gallery_names"]=[x.get("name") for x in items if isinstance(x,dict)]
  except Exception as exc:
    result["gallery_directory_error"]=str(exc)
    result["gallery_file_count"]=None
  try:
    result["first_preview_hash"]=api.hash("assets/equipment-gallery/equipment-01-preview.jpg")
  except Exception as exc:
    result["first_preview_error"]=str(exc)
  try:
    result["first_full_hash"]=api.hash("assets/equipment-gallery/equipment-01-full.jpg")
  except Exception as exc:
    result["first_full_error"]=str(exc)
  out=Path(os.environ["CLOUD_TASK_ARTIFACTS"])
  out.mkdir(parents=True,exist_ok=True)
  (out/"gallery-upload-progress.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
  print(json.dumps(result,ensure_ascii=False,indent=2))
  return 0
if __name__=="__main__": raise SystemExit(main())
