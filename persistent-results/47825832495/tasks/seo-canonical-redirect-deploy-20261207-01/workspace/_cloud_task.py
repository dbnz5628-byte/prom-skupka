from __future__ import annotations
import json, os, sys
from pathlib import Path
from hashlib import sha256
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api=SiteFilesApiClient.from_environment()
path=".htaccess"
old=api.read_bytes(path)
expected=b"Options -Indexes\nDirectoryIndex index.php\n"
if old != expected:
    raise RuntimeError("Root .htaccess differs from the audited version; refusing an unreviewed rewrite.")
new_text="""Options -Indexes
DirectoryIndex index.php

<IfModule mod_rewrite.c>
    RewriteEngine On

    # One canonical origin: HTTPS without www.
    RewriteCond %{HTTPS} !=on [OR]
    RewriteCond %{HTTP_HOST} ^www\\.prom-skupka\\.ru$ [NC]
    RewriteRule ^ https://prom-skupka.ru%{REQUEST_URI} [R=301,L,NE]

    # Collapse direct requests for default documents to their directory URL.
    RewriteCond %{THE_REQUEST} \\s/+index\\.html(?:[?\\s]|$) [NC]
    RewriteRule ^index\\.html$ https://prom-skupka.ru/ [R=301,L,NE]

    RewriteCond %{THE_REQUEST} \\s/+(.*/)?index\\.php(?:[?\\s]|$) [NC]
    RewriteRule ^(.*/)?index\\.php$ https://prom-skupka.ru/$1 [R=301,L,NE]
</IfModule>
"""
new=new_text.encode("utf-8")
backup="storage/backups/seo-technical-files-20261207/root-htaccess-before-canonical-redirects.bak"
api.copy(path,backup,create_parents=True)
backup_bytes=api.read_bytes(backup)
if sha256(backup_bytes).hexdigest()!=sha256(old).hexdigest():
    raise RuntimeError("Backup integrity check failed; no write performed.")
result=api.write_bytes(path,new,create_parents=False)
readback=api.read_bytes(path)
if readback!=new: raise RuntimeError("Root .htaccess readback mismatch.")
if b"RewriteEngine On" not in readback or readback.count(b"R=301")!=3:
    raise RuntimeError("Canonical redirect rules not present exactly as expected.")
report={
 "status":"success","path":path,"backup_path":backup,
 "sha256_before":sha256(old).hexdigest(),"sha256_backup":sha256(backup_bytes).hexdigest(),
 "sha256_after":sha256(readback).hexdigest(),"size_after":len(readback),
 "redirect_rules":3,"database_modified":False,"write_result":result
}
art=Path(os.environ["CLOUD_TASK_ARTIFACTS"]); art.mkdir(parents=True,exist_ok=True)
(art/"seo-canonical-redirect-deployment.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(report,ensure_ascii=False,indent=2))
