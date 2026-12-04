# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Distinguish payload changes from changes to an archive's transport envelope."""
import gzip
import io
from pathlib import Path
import tarfile
import tempfile
import unittest

from bazel.tests.universe_distribution.compare_archives import compare, manifest


class ArchiveComparison(unittest.TestCase):
    def archive(self, path, content=b'payload', mode=0o755, link='run', name='run'):
        with tarfile.open(path, 'w') as archive:
            member = tarfile.TarInfo(name)
            member.size, member.mode = len(content), mode
            archive.addfile(member, io.BytesIO(content))
            member = tarfile.TarInfo('bin/run')
            member.type, member.linkname = tarfile.SYMTYPE, link
            archive.addfile(member)
        return manifest(path)

    def test_identical_archives(self):
        with tempfile.TemporaryDirectory() as root:
            first, second = [Path(root) / name for name in ('a.tar', 'b.tar')]
            result = compare(self.archive(first), self.archive(second))
            self.assertTrue(result['same_archive'])
            self.assertTrue(result['same_payload'])

    def test_content_mode_and_link_changes(self):
        with tempfile.TemporaryDirectory() as root:
            first, second = [Path(root) / name for name in ('a.tar', 'b.tar')]
            original = self.archive(first)
            for options in [dict(content=b'changed'), dict(mode=0o644), dict(link='other')]:
                with self.subTest(options=options):
                    result = compare(original, self.archive(second, **options))
                    self.assertFalse(result['same_archive'])
                    self.assertFalse(result['same_payload'])
                    self.assertTrue(result['different_entries'])

    def test_gzip_envelope_is_not_payload_identity(self):
        with tempfile.TemporaryDirectory() as root:
            source = Path(root) / 'data.tar'
            self.archive(source)
            paths = [Path(root) / name for name in ('a.tar.gz', 'b.tar.gz')]
            for index, path in enumerate(paths):
                with path.open('wb') as stream:
                    with gzip.GzipFile(fileobj=stream, filename='', mode='wb', mtime=index) as output:
                        output.write(source.read_bytes())
            result = compare(*[manifest(path) for path in paths])
            self.assertFalse(result['same_archive'])
            self.assertTrue(result['same_payload'])

    def test_missing_and_unsafe_entries(self):
        with tempfile.TemporaryDirectory() as root:
            first, second = [Path(root) / name for name in ('a.tar', 'b.tar')]
            original = self.archive(first)
            self.assertFalse(compare(original, self.archive(second, name='other'))['same_payload'])
            for name in ['../escape', '/absolute', 'bin/run']:
                with self.subTest(name=name), self.assertRaises(ValueError):
                    self.archive(second, name=name)


if __name__ == '__main__':
    unittest.main()
