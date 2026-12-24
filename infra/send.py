"""Run from Terraform. Keep deployment details and state outside public folders."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from time import sleep
from urllib.request import urlopen
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

env = os.environ
site = env["SPOOL_SITE"]
sub = env["SPOOL_SUB"]
group = env["SPOOL_GROUP"]
build = env["SPOOL_BUILD"]
root = Path(__file__).resolve().parents[1]
az = shutil.which("az")


def cli(*parts, output="json"):
    r = subprocess.run([az, *parts, "--subscription", sub, "--only-show-errors",
                        "--output", output], capture_output=True)
    if r.returncode:
        raise RuntimeError("Azure CLI failed on " + " ".join(parts[:3]))
    return json.loads(r.stdout) if output == "json" and r.stdout.strip() else None


def package_entry(name):
    # Azure's Linux host and the build service can run under different users.
    entry = ZipInfo(name)
    entry.create_system = 3
    entry.external_attr = 0o100644 << 16
    entry.compress_type = ZIP_DEFLATED
    return entry


def main():
    account = cli("account", "show")
    if account["tenantId"] != env["SPOOL_TENANT"] or account["id"] != sub:
        raise SystemExit("Subscription check failed")
    args = ("--name", site, "--resource-group", group)
    path = ("functionapp", "config", "appsettings")
    settings = cli(*path, "list", *args)
    keys = []
    for item in settings:
        if item["name"] in ("AzureWebJobsStorage", "DEPLOYMENT_STORAGE_CONNECTION_STRING"):
            value = item.get("value") or ""
            fields = dict(part.split("=", 1) for part in value.split(";") if part)
            empty_placeholder = (item["name"] in ("AzureWebJobsStorage", "DEPLOYMENT_STORAGE_CONNECTION_STRING")
                          and fields.get("AccountKey") == ""
                          and fields.get("AccountName") == next(
                              v["value"] for v in settings if v["name"] == "SPOOL_ACCOUNT")
                          and fields.keys() <= {"DefaultEndpointsProtocol", "AccountName",
                                                "AccountKey", "EndpointSuffix"}
                          and fields.get("DefaultEndpointsProtocol") == "https"
                          and fields.get("EndpointSuffix") == "core.windows.net")
            if value and not empty_placeholder:
                raise SystemExit("Inspect existing storage settings privately")
            keys.append(item["name"])
    if keys:
        cli(*path, "delete", *args, "--setting-names", *keys, output="none")
    files = json.loads(env["SPOOL_FILES"])
    hashes = []
    with TemporaryDirectory() as work:
        package = Path(work) / "radio.zip"
        with ZipFile(package, "w", ZIP_DEFLATED) as zf:
            for name in files:
                src = (root/name).resolve()
                if root not in src.parents or src.suffix not in {
                    ".py", ".txt", ".sql", ".json", ".css", ".js", ".svg", ".html"}:
                    raise ValueError("Bad release path")
                data = src.read_bytes()
                hashes.append(hashlib.sha256(data).hexdigest())
                zf.writestr(package_entry(name), data)
        if hashlib.sha256("".join(hashes).encode()).hexdigest() != build:
            raise SystemExit("Code changed since planning")
        print("Sending", len(files), "files to the remote build", flush=True)
        cli("functionapp", "deployment", "source", "config-zip", *args,
            "--src", str(package), "--build-remote", "true", "--timeout", "600",
            output="none")
    for _ in range(48):
        try:
            with urlopen(f"https://{site}.azurewebsites.net/health", timeout=12) as r:
                if json.load(r) == {"engine":"Storage", "build":build}:
                    print("Verified cloud adapter and revision", build)
                    return
        except (OSError, ValueError):
            pass
        sleep(5)
    raise SystemExit("Verify the function startup logs before proceeding")


if __name__ == "__main__":
    main()
