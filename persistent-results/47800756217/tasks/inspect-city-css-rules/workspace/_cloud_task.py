from __future__ import annotations
import json, os, re, sys
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
result={}
def css_rules(path, tokens):
 text=api.read_bytes(path).decode("utf-8-sig",errors="replace")
 found=[]
 for m in re.finditer(r"([^{}]+)\{([^{}]*)\}",text):
  sel=m.group(1).strip()
  if any(t in sel for t in tokens):
   found.append(sel+" {"+m.group(2)+"}")
 return found
result["button_rules"]={}
for path in ["assets/css/site-expansion.css","assets/css/site.css","assets/css/responsive.css","assets/css/elektrostal-city.css","assets/css/homepage-legacy.css"]:
 result["button_rules"][path]=css_rules(path,[".site-quote-submit",".site-contact-form",".electro-city-form"])
result["area_rule_counts"]={}
for path in ["assets/css/site-expansion.css","assets/css/site.css","assets/css/responsive.css","assets/css/homepage-legacy.css"]:
 rules=css_rules(path,[".service-area",".area-"])
 result["area_rule_counts"][path]={"count":len(rules),"rules":rules[:80]}
partial=api.read_bytes("app/views/partials/service-area.php").decode("utf-8-sig",errors="replace")
result["service_area"]={
 "href_count":len(re.findall(r'href=\\?["\\\']/',partial)),
 "static_city_urls":len(re.findall(r'href=\\?["\\\']/[a-z0-9-]+/\\?["\\\']',partial)),
 "uses_active_city":"$activeCity['slug']" in partial,
 "city_link_names":re.findall(r'data-city=\\?["\\\']([^"\\\']+)',partial),
}
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
(out/"city-area-css-rules.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(result,ensure_ascii=False,indent=2)[:25000])
print("TASK_FINISHED")
