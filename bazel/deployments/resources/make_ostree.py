# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Commit the same injectable payload used by OCI as an application OSTree."""

import argparse
import gzip
import json
from pathlib import Path
import tarfile
import tempfile

from bazel.deployments.resources.deployer import sha256
from third_party.ostree.tool import extract_sdk, run


def make_repository(sdk_archive, payload, output):
    with tempfile.TemporaryDirectory(prefix='resource-ostree-') as temporary:
        root = Path(temporary)
        sdk = extract_sdk(sdk_archive, root / 'sdk')
        repo = root / 'repo'
        run(sdk, '--repo=' + str(repo), 'init', '--mode=archive')
        commit = run(sdk, '--repo=' + str(repo), 'commit', '--branch=autoware/injected',
                     '--parent=none', '--tar-autocreate-parents',
                     '--tree=tar=' + str(Path(payload).resolve()), '--no-xattrs',
                     '--owner-uid=0', '--owner-gid=0', '--canonical-permissions',
                     '--timestamp=2026-12-01T00:00:00Z', '--subject=Injectable Autoware application',
                     '--add-metadata-string=autoware.payload-sha256=' + sha256(payload)).stdout.strip()
        run(sdk, '--repo=' + str(repo), 'fsck')
        manifest = root / 'deployment.json'
        manifest.write_text(json.dumps({'schema': 1, 'scope': 'application-only', 'commit': commit,
                                       'payload_sha256': sha256(payload)}, sort_keys=True) + '\n')

        def normalize(info):
            info.uid = info.gid = info.mtime = 0
            info.uname = info.gname = ''
            return info

        with open(output, 'wb') as destination:
            with gzip.GzipFile(fileobj=destination, filename='', mode='wb', mtime=0) as compressed:
                with tarfile.open(fileobj=compressed, mode='w|') as archive:
                    archive.add(repo, arcname='repo', filter=normalize)
                    archive.add(manifest, arcname='deployment.json', filter=normalize)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--sdk', required=True)
    parser.add_argument('--payload', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    make_repository(args.sdk, args.payload, args.output)
