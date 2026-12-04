# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Compare exact native archive bytes and all declared payload entries."""
import argparse
import hashlib
import json
from pathlib import Path
import posixpath
import tarfile


def manifest(path):
    entries = {}
    with tarfile.open(path) as archive:
        for member in archive:
            name = posixpath.normpath(member.name)
            if name.startswith(('/', '../')) or name == '..' or name in entries:
                raise ValueError('Unsafe or duplicate archive path: ' + name)
            if not (member.isfile() or member.isdir() or member.issym() or member.islnk()):
                raise ValueError('Unsupported archive entry: ' + name)
            row = {'type': member.type.decode('ascii'), 'mode': member.mode,
                   'uid': member.uid, 'gid': member.gid, 'mtime': member.mtime,
                   'uname': member.uname, 'gname': member.gname,
                   'size': member.size, 'link': member.linkname}
            if member.isfile():
                with archive.extractfile(member) as stream:
                    row['sha256'] = hashlib.file_digest(stream, 'sha256').hexdigest()
            entries[name] = row
    with open(path, 'rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    return {'archive_sha256': digest, 'entries': entries}


def compare(first, second):
    paths = sorted(first['entries'].keys() | second['entries'].keys())
    differences = {name: {'first': first['entries'].get(name), 'second': second['entries'].get(name)}
                   for name in paths if first['entries'].get(name) != second['entries'].get(name)}
    return {'same_archive': first['archive_sha256'] == second['archive_sha256'],
            'same_payload': not differences, 'different_entries': differences,
            'first_sha256': first['archive_sha256'], 'second_sha256': second['archive_sha256']}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('first', type=Path)
    parser.add_argument('second', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    first, second = manifest(args.first), manifest(args.second)
    result = compare(first, second)
    for name, value in [('first.json', first), ('second.json', second), ('comparison.json', result)]:
        (args.output / name).write_text(json.dumps(value, sort_keys=True, indent=2) + '\n')
    print(json.dumps({key: value for key, value in result.items() if key != 'different_entries'}, indent=2))
    print('Different payload entries:', len(result['different_entries']))
    raise SystemExit(not (result['same_archive'] and result['same_payload']))
