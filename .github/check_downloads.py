"""Validate the public download inventory without running or fetching installers."""

import json
import re
import subprocess
from pathlib import Path

REPO = "thalovant/thalovant-downloads"


def gh(*args):
    return subprocess.check_output(["gh", *args], text=True, timeout=45)


def check(release, expected):
    tag = release["tag_name"]
    assets = {a["name"]: a for a in release["assets"] if a["state"] == "uploaded" and a["size"] > 0}
    missing = expected.union({"SHA256SUMS"}) - assets.keys()
    if missing:
        raise ValueError(f"{tag} missing {sorted(missing)}")
    manifest = gh("release", "download", tag, "-R", REPO, "-p", "SHA256SUMS", "-O", "-")
    checked = set()
    for line in manifest.splitlines():
        digest, name = line.split(maxsplit=1)
        if name in checked or name not in assets or assets[name]["digest"] != "sha256:" + digest:
            raise ValueError(f"{tag} invalid checksum entry for {name!r}")
        checked.add(name)
    packages = {n for n in assets if n.endswith((".tar.gz", ".zip", ".AppImage", ".dmg", ".exe", ".msi"))}
    if not packages <= checked:
        raise ValueError(f"{tag} missing checksums for {sorted(packages - checked)}")
    print(f"{tag} verified {len(packages)} packages")


def main():
    guide = Path("README.md").read_text()
    for link in (f"https://github.com/{REPO}/releases/latest", "https://thalovant.com/install.sh",
                 "https://thalovant.com/install.ps1"):
        if link not in guide:
            raise ValueError(f"Missing download link {link}")
    path = f"repos/{REPO}/releases"
    voice = json.loads(gh("api", path + "/latest"))
    match = re.fullmatch(r"satellite-v(\d+\.\d+\.\d+)", voice["tag_name"])
    if not match:
        raise ValueError("The default release should contain Voice desktop installers")
    names = {"macos-arm64.dmg"}
    for arch in ("x64", "arm64"):
        names.update({f"linux-{arch}.AppImage", f"windows-{arch}-setup.exe", f"windows-{arch}.msi"})
    installers = {f"Thalovant-Voice-{match[1]}-{suffix}" for suffix in names}
    check(voice, installers | {name + ".sha256" for name in installers})
    for page in range(1, 11):
        rows = json.loads(gh("api", f"{path}?per_page=50&page={page}"))
        for item in rows:
            if not item["draft"] and not item["prerelease"] and re.fullmatch(r"thalo-v\d+\.\d+\.\d+", item["tag_name"]):
                check(item, {"install.sh", "install.ps1", "thalo-x86_64-pc-windows-msvc.zip",
                             "thalo-x86_64-unknown-linux-musl.tar.gz", "thalo-aarch64-apple-darwin.tar.gz",
                             "thalo-x86_64-unknown-freebsd.tar.gz"})
                return
        if len(rows) < 50:
            break
    raise ValueError("No stable thalo release found")


if __name__ == "__main__":
    main()
