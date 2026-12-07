import os,sys,json,hashlib
from pathlib import Path
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
path="app/views/city-page.php"
text=api.read_bytes(path).decode("utf-8-sig")
marker="$citySeo = $citySeoCatalog[$citySlug];\n"
addition="$citySeo = $citySeoCatalog[$citySlug];\n$relatedCities = is_array($citySeo['related_cities'] ?? null) ? $citySeo['related_cities'] : [];\n"
if text.count(marker)!=1:
 raise RuntimeError("Could not locate exact city SEO profile assignment.")
if "$relatedCities =" not in text:
 backup="storage/backups/city-pages-expansion-20261207/city-page-after-initial-build.php"
 api.copy(path,backup,create_parents=True)
 text=text.replace(marker,addition,1)
 api.write_bytes(path,text.encode("utf-8"))
written=api.read_bytes(path)
data=json.loads(api.read_bytes("app/config/city-seo-content.json").decode("utf-8-sig"))
if len(data)!=75 or "$relatedCities =" not in written.decode("utf-8"):
 raise RuntimeError("City content or related links initialization failed read-back.")
report={
 "status":"success","city_records":len(data),"related_cities_initialized":True,
 "backup":"storage/backups/city-pages-expansion-20261207/city-page-after-initial-build.php",
 "template_sha256":hashlib.sha256(written).hexdigest(),
 "content_sha256":hashlib.sha256(api.read_bytes("app/config/city-seo-content.json")).hexdigest()
}
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
(out/"city-template-related-link-fix.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(report,ensure_ascii=False,indent=2))
