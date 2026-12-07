from __future__ import annotations
import hashlib, json, os, re, sys
from pathlib import Path
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api = SiteFilesApiClient.from_environment()
artifacts = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
artifacts.mkdir(parents=True, exist_ok=True)

handler = api.handler_capabilities()
ping = api.ping()
caps = api.capabilities(refresh=True)
features = caps.get("features", {}) if isinstance(caps, dict) else {}
if not ping or not isinstance(features, dict):
    raise RuntimeError("Read-only Site Handler preflight failed.")

database = {"configured": features.get("database") is True, "checked": False, "connected": None}
if database["configured"]:
    db = api.db_ping()
    database.update({"checked": True, "connected": db.get("connected") is True, "driver": db.get("driver")})

# Restrict recursive inspection to the site's own application and public assets.
items = []
for folder in ["", "app", "assets"]:
    try:
        if folder == "":
            result = api.list_dir("", limit=1000)
            entries = result.get("items", [])
            items.extend(entries)
        else:
            items.extend(api.walk_all(folder, limit=500, max_depth=12, max_entries=15000, include_hidden=False))
    except Exception as exc:
        raise RuntimeError("Could not inventory " + (folder or "site root") + ": " + str(exc)[:300]) from exc

def entry_path(item):
    for key in ("path", "relative_path", "full_path"):
        value = item.get(key)
        if isinstance(value, str) and value:
            return value.replace("\\", "/").lstrip("/")
    name = item.get("name")
    if isinstance(name, str) and name:
        return name
    return ""

dedup = {}
for item in items:
    if isinstance(item, dict):
        path = entry_path(item)
        if path:
            dedup[path] = item

source_exts = {".php", ".phtml", ".js", ".css", ".html", ".htm"}
skip_parts = {
    ".git", ".github", "storage", "vendor", "node_modules", "cache", "tmp",
    "logs", "backups", "cloud-agent", "uploads"
}
selected = []
for path, meta in sorted(dedup.items()):
    parts = set(path.split("/"))
    if parts & skip_parts:
        continue
    low = path.lower()
    if low.endswith("/config/db.php") or low in {"config/db.php", "db.php"} or "/.env" in low:
        continue
    suffix = Path(path).suffix.lower()
    if suffix not in source_exts and Path(path).name != ".htaccess":
        continue
    if path.startswith("app/config/") and path != "app/config/pages.php":
        continue
    size = meta.get("size")
    if isinstance(size, (int, float)) and size > 2_500_000:
        continue
    selected.append(path)

# Root router/rewrite files may be omitted by a recursive listing; include explicit known paths.
for path in ["index.php", ".htaccess", "app/config/pages.php"]:
    if path not in selected:
        selected.append(path)

sources = {}
email_hits = []
form_hits = []
mail_hits = []
read_errors = []
for path in sorted(set(selected)):
    try:
        raw = api.read_bytes(path)
        if len(raw) > 2_500_000:
            continue
        text = raw.decode("utf-8-sig", "replace")
        sources[path] = {"sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw), "content": text}
        for n, line in enumerate(text.splitlines(), 1):
            if re.search(r"(?i)\b(?:zakaz|alex_stroy2015|5954399|info|mail|email)\b|@(?:promskupka|prom-skupka)\.ru|mailto:", line):
                # Omit values that could be credential-like; only extract contact-related lines.
                if re.search(r"(?i)password|secret|token|api[_-]?key|dsn|smtp[_-]?pass", line):
                    continue
                email_hits.append({"path": path, "line": n, "text": line.strip()[:500]})
            if re.search(r"(?i)<form\b|</form>|<input\b|<textarea\b|<select\b|data-open-contact|data-contact|mailto:", line):
                form_hits.append({"path": path, "line": n, "text": line.strip()[:500]})
            if re.search(r"(?i)mail\(|sendmail|phpmailer|smtp|action\s*=|submit", line):
                mail_hits.append({"path": path, "line": n, "text": line.strip()[:500]})
    except Exception as exc:
        read_errors.append({"path": path, "error": type(exc).__name__ + ": " + str(exc)[:250]})

nested = handler.get("capabilities", {}) if isinstance(handler, dict) else {}
hmeta = nested.get("handler", {}) if isinstance(nested, dict) else {}
report = {
    "status": "success",
    "handler_version": hmeta.get("version") if isinstance(hmeta, dict) else None,
    "site_files_api_reachable": True,
    "database": database,
    "available_features": sorted(k for k, v in features.items() if v is True),
    "inventory_count": len(dedup),
    "source_files_read": len(sources),
    "inventory_sample": [{"path": p, "meta": {k: v for k, v in m.items() if k in {"type", "kind", "size", "name"}}} for p, m in list(sorted(dedup.items()))[:30]],
    "email_related_lines": email_hits,
    "forms_and_mail_lines": form_hits,
    "mail_handler_lines": mail_hits,
    "read_errors": read_errors,
    "credentials_emitted": False,
    "database_modified": False,
    "site_files_modified": False,
}
(artifacts / "site-email-forms-audit.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
(artifacts / "site-source-snapshot.json").write_text(json.dumps(sources, ensure_ascii=False), encoding="utf-8")
print("SITE_HANDLER_PREFLIGHT_AND_EMAIL_AUDIT=SUCCESS")
print(json.dumps(report, ensure_ascii=False, indent=2))
