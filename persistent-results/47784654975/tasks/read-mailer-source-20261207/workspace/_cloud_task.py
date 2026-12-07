import os,sys,json
from pathlib import Path
sys.path.insert(0,os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient
api=SiteFilesApiClient.from_environment()
raw=api.read_bytes("send-mail.php")
source=raw.decode("utf-8-sig")
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True,exist_ok=True)
(out/"send-mail-source.txt").write_text(source,encoding="utf-8")
print(source)
