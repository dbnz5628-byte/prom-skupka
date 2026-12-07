import os,sys,json
from pathlib import Path
from io import BytesIO
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
header=api.read_bytes("app/views/header.php").decode("utf-8-sig")
sitemap=api.read_bytes("sitemap.xml").decode("utf-8-sig")
root=api.list_dir("",limit=250)
image_path="assets/equipment-gallery/equipment-01-full.jpg"
image_bytes=api.read_bytes(image_path)
try:
 from PIL import Image
 im=Image.open(BytesIO(image_bytes))
 image_info={"format":im.format,"width":im.width,"height":im.height,"mode":im.mode}
except Exception as e:
 image_info={"inspect_error":type(e).__name__}
(out/"global-header.php.txt").write_text(header,encoding="utf-8")
(out/"sitemap-before.xml").write_text(sitemap,encoding="utf-8")
report={
 "header_size":len(header.encode("utf-8")),
 "header_seo_lines":[{"line":i+1,"text":line.strip()} for i,line in enumerate(header.splitlines()) if any(k in line.lower() for k in ("description","canonical","pageTitle","og:","twitter:","robots","favicon","meta"))],
 "header_start":"\n".join(header.splitlines()[:100]),
 "root_listing":root,
 "robots_file_in_root":any(isinstance(x,dict) and x.get("name")=="robots.txt" for x in root.get("entries",[])),
 "sitemap_elektrostal_entry":[line.strip() for line in sitemap.splitlines() if "elektrostal" in line.lower() or "<lastmod>" in line.lower()],
 "sitemap_size":len(sitemap.encode("utf-8")),
 "og_image":{"path":image_path,"bytes":len(image_bytes),"sha256":__import__("hashlib").sha256(image_bytes).hexdigest(),**image_info}
}
(out/"global-seo-inspection.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(report,ensure_ascii=False,indent=2))
