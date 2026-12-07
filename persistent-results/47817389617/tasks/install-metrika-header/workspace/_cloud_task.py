import os,sys,json,hashlib
from pathlib import Path
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api=SiteFilesApiClient.from_environment()
path="app/views/header.php"
original=api.read_bytes(path).decode("utf-8-sig")
marker_id="114928292"
if marker_id in original or "mc.yandex.ru/metrika" in original:
    raise RuntimeError("Yandex Metrika counter already exists in shared header; refusing duplicate installation.")
if original.count("</head>")!=1 or original.count("<body>")!=1:
    raise RuntimeError("Expected exactly one </head> and one <body> insertion point.")
if "<noscript" in original:
    raise RuntimeError("Existing noscript section found; inspect before modifying shared header.")

script = """<!-- Yandex.Metrika counter -->
<script type="text/javascript">
    (function(m,e,t,r,i,k,a){
        m[i]=m[i]||function(){(m[i].a=m[i].a||[]).push(arguments)};
        m[i].l=1*new Date();
        for (var j = 0; j < document.scripts.length; j++) {if (document.scripts[j].src === r) { return; }}
        k=e.createElement(t),a=e.getElementsByTagName(t)[0],k.async=1,k.src=r,a.parentNode.insertBefore(k,a)
    })(window, document,'script','https://mc.yandex.ru/metrika/tag.js?id=114928292', 'ym');

    ym(114928292, 'init', {ssr:true, webvisor:true, clickmap:true, ecommerce:"dataLayer", referrer: document.referrer, url: location.href, accurateTrackBounce:true, trackLinks:true});
</script>
<!-- /Yandex.Metrika counter -->"""
noscript = """<noscript><div><img src="https://mc.yandex.ru/watch/114928292" style="position:absolute; left:-9999px;" alt="" /></div></noscript>"""

head_close="</head>"
body_open="<body>"
updated=original.replace(head_close,script+"\n"+head_close,1)
updated=updated.replace(body_open,body_open+"\n"+noscript,1)

backup="storage/backups/yandex-metrika-114928292-20261207/header.php"
api.copy(path,backup,create_parents=True)
backup_bytes=api.read_bytes(backup)
if backup_bytes.decode("utf-8-sig")!=original:
    raise RuntimeError("Header backup differs from original; refusing deployment.")
api.write_bytes(path,updated.encode("utf-8"))
written=api.read_bytes(path).decode("utf-8-sig")

# Strict read-back validation of exact placement and single counter occurrence.
if written.count(marker_id)!=2:
    raise RuntimeError(f"Expected two ID occurrences in script source (tag URL and init), got {written.count(marker_id)}.")
if written.count("https://mc.yandex.ru/metrika/tag.js?id=114928292")!=1:
    raise RuntimeError("Metrika JS source URL count is not exactly one.")
if written.count("https://mc.yandex.ru/watch/114928292")!=1:
    raise RuntimeError("Metrika noscript pixel URL count is not exactly one.")
if written.index("<!-- Yandex.Metrika counter -->") > written.index("</head>"):
    raise RuntimeError("Metrika script is not in the document head.")
if not (written.index("<body>") < written.index("<noscript><div><img src=") < written.index("<header")):
    raise RuntimeError("Metrika noscript fallback is not immediately after body opening, before page header.")
if written.count("ym(114928292, 'init'")==1:
    pass
else:
    raise RuntimeError("Metrika init call not found exactly once.")
if written.count("<script type=\"text/javascript\">") < 1:
    raise RuntimeError("Script tag missing.")
result={
 "status":"success",
 "file":path,
 "backup":backup,
 "backup_sha256":hashlib.sha256(backup_bytes).hexdigest(),
 "original_sha256":hashlib.sha256(original.encode("utf-8")).hexdigest(),
 "updated_sha256":hashlib.sha256(written.encode("utf-8")).hexdigest(),
 "script_in_head":written.index("<!-- Yandex.Metrika counter -->") < written.index("</head>"),
 "noscript_after_body":written.index("<body>") < written.index("<noscript><div><img src=") < written.index("<header"),
 "script_src_count":written.count("https://mc.yandex.ru/metrika/tag.js?id=114928292"),
 "noscript_pixel_count":written.count("https://mc.yandex.ru/watch/114928292"),
 "init_count":written.count("ym(114928292, 'init'"),
 "credentials_emitted":False,
 "database_modified":False
}
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); out.mkdir(parents=True,exist_ok=True)
(out/"metrika-installation-result.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(result,ensure_ascii=False,indent=2))
