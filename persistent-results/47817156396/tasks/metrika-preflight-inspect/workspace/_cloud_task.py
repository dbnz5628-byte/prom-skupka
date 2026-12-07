import os,sys,json,hashlib
from pathlib import Path
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
handler=api.handler_capabilities()
ping=api.ping()
cap=api.capabilities(refresh=True)
features=cap.get("features",{}) if isinstance(cap,dict) else {}
db={"configured":features.get("database") is True,"checked":False,"connected":None}
if db["configured"]:
 r=api.db_ping(); db.update({"checked":True,"connected":r.get("connected") is True})
header=api.read_bytes("app/views/header.php").decode("utf-8-sig")
header_info={
 "path":"app/views/header.php","sha256":hashlib.sha256(header.encode("utf-8")).hexdigest(),
 "has_head_close":header.count("</head>")==1,
 "has_body_open":header.count("<body>")==1,
 "existing_yandex_id_present":"114928292" in header or "mc.yandex.ru/metrika" in header,
 "body_open_line":next((i+1 for i,l in enumerate(header.splitlines()) if "<body>" in l),None),
 "head_close_line":next((i+1 for i,l in enumerate(header.splitlines()) if "</head>" in l),None),
 "head_preview":header.split("</head>")[0][-1400:],
 "body_open_context":header.split("<body>",1)[1][:500] if "<body>" in header else None,
}
result={
 "status":"success","handler_version":handler.get("capabilities",{}).get("handler",{}).get("version"),
 "site_files_api_reachable":isinstance(ping,dict),"features":sorted(k for k,v in features.items() if v is True),
 "database":db,"credentials_emitted":False,"database_modified":False,"site_files_modified":False,
 "header":header_info
}
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
(out/"metrika-preflight-and-header-inspection.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(result,ensure_ascii=False,indent=2))
