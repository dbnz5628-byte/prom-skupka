from __future__ import annotations
import base64, hashlib, json
from pathlib import Path

p=Path("input/index.html")
raw=p.read_bytes()
lf=raw.replace(b"\r\n",b"\n").replace(b"\r",b"\n")
checks={
 "raw_sha256":hashlib.sha256(raw).hexdigest(),
 "lf_normalized_sha256":hashlib.sha256(lf).hexdigest(),
 "without_bom_sha256":hashlib.sha256(raw.removeprefix(b"\xef\xbb\xbf")).hexdigest(),
 "lf_normalized_without_bom_sha256":hashlib.sha256(lf.removeprefix(b"\xef\xbb\xbf")).hexdigest(),
 "lf_normalized_no_trailing_newlines_sha256":hashlib.sha256(lf.rstrip(b"\r\n")).hexdigest(),
}
text=lf.decode("utf-8")
marker=b"data:image/jpeg;base64,"
start=lf.find(marker)
image_ok=False
image_bytes=0
image_sha=None
if start>=0:
    payload=lf[start+len(marker):].split(b'"',1)[0].strip()
    try:
        decoded=base64.b64decode(payload,validate=True)
        image_ok=decoded.startswith(b"\xff\xd8\xff")
        image_bytes=len(decoded)
        image_sha=hashlib.sha256(decoded).hexdigest()
    except Exception:
        pass
result={
 "status":"success",
 "bytes":len(raw),
 "chars":len(text),
 "cr_count":raw.count(b"\r"),
 "lf_count":raw.count(b"\n"),
 "starts_with_utf8_bom":raw.startswith(b"\xef\xbb\xbf"),
 "ends_with_newline":raw.endswith((b"\n",b"\r")),
 "prefix_hex":raw[:24].hex(),
 "suffix_hex":raw[-24:].hex(),
 "has_expected_doctype":b"<!doctype html>" in raw[:256].lower(),
 "has_max_width_1920":b"max-width: 1920px" in lf,
 "has_embedded_jpeg":image_ok,
 "embedded_image_bytes":image_bytes,
 "embedded_image_sha256":image_sha,
 "hashes":checks,
 "site_files_modified":False,
 "database_modified":False,
 "credentials_emitted":False,
}
out=Path(__import__("os").environ["CLOUD_TASK_ARTIFACTS"])
out.mkdir(parents=True,exist_ok=True)
(out/"homepage-input-transfer-diagnostic.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
print("HOMEPAGE_INPUT_DIAGNOSTIC=SUCCESS")
print(json.dumps(result,ensure_ascii=False,indent=2))
