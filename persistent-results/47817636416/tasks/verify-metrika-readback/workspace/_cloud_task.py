import os,sys,json,hashlib
from pathlib import Path
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
path="app/views/header.php"
header=api.read_bytes(path).decode("utf-8-sig")
backup_path="storage/backups/yandex-metrika-114928292-20261207/header.php"
backup=api.read_bytes(backup_path).decode("utf-8-sig")
checks={
 "counter_script_once":header.count("<!-- Yandex.Metrika counter -->")==1 and header.count("<!-- /Yandex.Metrika counter -->")==1,
 "js_src_once":header.count("https://mc.yandex.ru/metrika/tag.js?id=114928292")==1,
 "init_once":header.count("ym(114928292, 'init'")==1,
 "noscript_pixel_once":header.count("https://mc.yandex.ru/watch/114928292")==1,
 "script_in_head":header.index("<!-- Yandex.Metrika counter -->")<header.index("</head>"),
 "noscript_after_body_before_header":header.index("<body>")<header.index("<noscript><div><img src=")<header.index("<header"),
 "only_one_ym_init":header.count("ym(114928292, 'init'")==1,
 "backup_is_original": "114928292" not in backup and backup.count("</head>")==1 and backup.count("<body>")==1,
}
result={
 "status":"success" if all(checks.values()) else "failed",
 "file":path,"backup":backup_path,
 "checks":checks,"checks_passed":sum(checks.values()),"checks_total":len(checks),
 "counter_id_text_occurrences":header.count("114928292"),
 "header_sha256":hashlib.sha256(header.encode("utf-8")).hexdigest(),
 "backup_sha256":hashlib.sha256(backup.encode("utf-8")).hexdigest(),
 "database_modified":False
}
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
(out/"metrika-header-readback-verification.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(result,ensure_ascii=False,indent=2))
if not all(checks.values()): raise RuntimeError("Metrika header read-back verification failed.")
