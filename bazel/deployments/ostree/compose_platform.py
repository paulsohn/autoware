# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Compose the application onto an immutable, independently built platform."""

import hashlib
import shutil
import sys
import tarfile
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from third_party.ostree.tool import extract_sdk, run


def normalize(info):
    info.uid = info.gid = info.mtime = 0
    info.uname = info.gname = ""
    return info


def main(sdk_archive, platform, commit, bundle, service, release_epoch, output):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        sdk = extract_sdk(sdk_archive, root / "sdk")
        with tarfile.open(platform) as archive:
            archive.extractall(root / "platform", filter="data")
        repo = root / "platform/repo"
        repo_arg = "--repo=" + str(repo)
        run(sdk, repo_arg, "fsck")
        if run(sdk, repo_arg, "rev-parse", "autoware/qemux86-64/platform").stdout.strip() != commit:
            raise ValueError("Platform ref differs from the requested commit")

        overlay = root / "overlay"
        units = overlay / "usr/lib/systemd/system"
        wants = units / "multi-user.target.wants"
        wants.mkdir(parents=True)
        unit = units / "autoware-core.service"
        shutil.copyfile(service, unit)
        unit.chmod(0o644)
        (wants / unit.name).symlink_to("../" + unit.name)
        with open(bundle, "rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        timestamp = datetime.fromtimestamp(int(release_epoch), timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        run(sdk, repo_arg, "commit", "--branch=autoware/headless",
            "--parent=" + commit, "--base=" + commit,
            "--tar-autocreate-parents", "--tar-pathname-filter=^,usr/lib/autoware/",
            "--tree=tar=" + str(Path(bundle).resolve()), "--tree=dir=" + str(overlay),
            "--owner-uid=0", "--owner-gid=0", "--no-xattrs",
            "--timestamp=" + timestamp, "--subject=Autoware headless",
            "--add-metadata-string=autoware.bundle-sha256=" + digest)
        run(sdk, repo_arg, "fsck")
        with tarfile.open(output, "w") as archive:
            archive.add(repo, arcname="repo", filter=normalize)


if __name__ == "__main__":
    main(*sys.argv[1:])
