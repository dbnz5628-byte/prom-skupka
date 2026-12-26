from pathlib import Path
from datetime import datetime, timezone
import os, json, hashlib, platform, shutil, urllib.request, urllib.error

# Check public HTTPS reachability first. This is a plain GET, with no credentials.
site_check = {"url": "https://prom-skupka.ru/", "ok": False}
try:
    request = urllib.request.Request(
        site_check["url"],
        headers={"User-Agent": "CloudSandbox-readiness-test/1.0"},
        method="GET",
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        site_check.update({
            "ok": 200 <= response.status < 400,
            "http_status": response.status,
            "final_url": response.geturl(),
        })
except Exception as exc:
    site_check["error"] = f"{type(exc).__name__}: {exc}"

# Create a test folder and file in the Windows executor user's Desktop.
desktop = Path.home() / "Desktop"
folder = desktop / "CloudSandbox-Test"
folder.mkdir(parents=True, exist_ok=True)
test_file = folder / "TEST.txt"
payload = (
    "Cloud Sandbox desktop test\n"
    f"Created UTC: {datetime.now(timezone.utc).isoformat()}\n"
)
test_file.write_text(payload, encoding="utf-8")

# Verify the exact contents and retain a copy in persistent task results.
read_back = test_file.read_text(encoding="utf-8")
if read_back != payload or not test_file.is_file():
    raise RuntimeError("Desktop test file verification failed")

artifacts = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
artifact_folder = artifacts / "DesktopTest"
artifact_folder.mkdir(parents=True, exist_ok=True)
shutil.copy2(test_file, artifact_folder / "TEST.txt")

report = {
    "status": "success",
    "executor_os": platform.platform(),
    "executor_home": str(Path.home()),
    "desktop_folder": str(folder),
    "test_file": str(test_file),
    "file_exists": test_file.is_file(),
    "file_size_bytes": test_file.stat().st_size,
    "sha256": hashlib.sha256(test_file.read_bytes()).hexdigest(),
    "site_check": site_check,
}
(artifact_folder / "desktop_test_report.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2),
    encoding="utf-8",
)
print(json.dumps(report, ensure_ascii=False))
print("TASK_FINISHED")
