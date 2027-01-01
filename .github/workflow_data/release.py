import requests
import json
import os
import subprocess
import tempfile
import time


VT_API = "https://www.virustotal.com/api/v3"
VT_KEY = os.environ.get("VT_API_KEY", "")  # Optional repository secret, from a free VirusTotal account


def sha256(asset):
    return (asset.get("digest") or "").removeprefix("sha256:")


def virustotal_link(asset_type, asset):
    # The address of a VirusTotal report is the sha256 of the file, which GitHub gives for each asset
    # Without the key only the Windows zip gets one: nobody sends the others to VirusTotal, their report would not exist
    if not sha256(asset) or (asset_type != "Windows" and not VT_KEY):
        return ""
    return f" ([VirusTotal](https://www.virustotal.com/gui/file/{sha256(asset)}))"


def virustotal_scan(asset):
    """Sends the zip to VirusTotal, unless it knows it already. The public API allows 4 requests per minute."""
    headers = {"x-apikey": VT_KEY}
    known = requests.get(f"{VT_API}/files/{sha256(asset)}", headers=headers, timeout=60)
    if known.ok:
        print(f"VirusTotal: {asset['name']} already known")
        return
    if known.status_code != 404:
        raise RuntimeError(f"HTTP {known.status_code}")
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, asset["name"])
        with requests.get(asset["browser_download_url"], stream=True, timeout=60) as download, open(path, "wb") as f:
            download.raise_for_status()
            for chunk in download.iter_content(1024 * 1024):
                f.write(chunk)
        url = requests.get(f"{VT_API}/files/upload_url", headers=headers, timeout=60)  # Over 32 MB, up to 650 MB
        url.raise_for_status()
        # curl: the zip is not loaded in memory. The key goes through stdin, not in the command line
        subprocess.run(
            ["curl", "-sS", "--fail", "--max-time", "1200", "-o", os.devnull, "-H", "@-", "-F", f"file=@{path}", url.json()["data"]],
            input=f"x-apikey: {VT_KEY}\n", text=True, check=True
        )
    print(f"VirusTotal: {asset['name']} sent")


if __name__ == "__main__":
    with open("CHANGELOG.md") as f:
        changelog = f.read()
        changelog = changelog.split("\n## ")[0]  # Remove previous version and the rest of the file
        changelog = changelog.split("\n", 1)[1].lstrip()  # Remove the title for current version
    with open(os.environ["GITHUB_EVENT_PATH"]) as f:
        event = json.load(f)
    print(f"event = {json.dumps(event, indent=4)}")
    if "release" in event:
        release_url = event["release"]["url"]
    else:  # Release created by this workflow, see publish.sh
        release_url = f"{os.environ['GITHUB_API_URL']}/repos/{os.environ['GITHUB_REPOSITORY']}/releases/tags/{os.environ['RELEASE_TAG']}"
    for attempt in range(12):
        release = requests.get(
            release_url,
            headers={
                "Accept": "application/vnd.github.v3+json",
                "Authorization": f"token {os.environ['GITHUB_TOKEN']}"
            }
        ).json()
        if release.get("assets") and all(sha256(asset) for asset in release["assets"]):
            break
        time.sleep(5)  # Files just uploaded: wait for their sha256
    print(f"release = {json.dumps(release, indent=4)}")
    body = "## ⬇️ Download\n"
    listed = []
    for asset_type, asset_icon in [("Windows", "🪟"), ("Linux", "🐧"), ("macOS-x64", "🍎"), ("macOS-arm64", "🍎"), ("Source", "🐍")]:
        print(f"Adding {asset_type}")
        found = None
        for asset in release["assets"]:
            if asset_type.lower() in asset["name"].lower():
                found = asset
        if not found:
            print(f"No {asset_type} zip (its build failed or was skipped): not listed")
            continue
        body += f">### [{asset_type} {asset_icon}]({found['browser_download_url']}){virustotal_link(asset_type, found)}\n\n"
        listed.append(found)
    body += (
        "## ❤️ Credits\n" +
        "F95Checker Enhanced is a fork of [**F95Checker**](https://github.com/WillyJL/F95Checker), **Free and Open Source Software** " +
        "(GPLv3) **developed by WillyJL**. Please consider [**donating to WillyJL**](https://linktr.ee/WillyJL). The Enhanced " +
        "features are made by Alex200295: you can support them on [**Ko-fi**](https://ko-fi.com/alex200295). Bugs in the " +
        "Enhanced features go to this fork's issues, not to WillyJL. The Windows zip ships Real-ESRGAN, RIFE, ffmpeg and " +
        "Depth Anything V2 Small in `tools/`: see `THIRD_PARTY_NOTICES.md`.\n\n" +
        "## 🚀 Changelog\n" +
        changelog
    )
    print(f"Full body:\n\n{body}")
    req = requests.patch(
        release["url"],
        headers={
            "Accept": "application/vnd.github.v3+json",
            "Authorization": f"token {os.environ['GITHUB_TOKEN']}"
        },
        json={
            "body": body
        }
    )
    if not req.ok:
        print(f"{req.status_code = }\n{req.content = }")
    # Last: the release text does not wait for the uploads, and never fails because of VirusTotal
    for asset in listed if VT_KEY else ():
        try:
            virustotal_scan(asset)
        except Exception as exc:
            print(f"VirusTotal: {asset['name']} not sent: {type(exc).__name__}: {exc}")
        time.sleep(45)
