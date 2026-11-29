#!/usr/bin/env python3
# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Report source contracts for manual Universe coverage review; this is not a gate."""
import argparse
import json
from pathlib import Path
import xml.etree.ElementTree as ET


def inventory(root, selected):
    packages = []
    test_macros = (
        "add_gtest(", "add_ros_isolated_gtest(", "add_ros_isolated_gmock(",
        "add_pytest_test(", "add_launch_test(",
    )
    for manifest in sorted((root / 'src/universe/autoware_universe').rglob('package.xml')):
        xml = ET.parse(manifest).getroot()
        name = xml.findtext('name')
        if selected and name not in selected:
            continue
        directory = manifest.parent
        cmake = directory / 'CMakeLists.txt'
        text = cmake.read_text() if cmake.exists() else ''
        packages.append({
            'name': name,
            'directory': str(directory.relative_to(root)),
            'bazel_declared': all((directory / f).is_file() for f in ['MODULE.bazel', 'BUILD.bazel']),
            'dependencies': sorted({e.text for e in xml if e.tag.endswith('depend')}),
            'cmake_test_declarations': [line.strip() for line in text.splitlines()
                                        if not line.lstrip().startswith("#")
                                        and any(word in line for word in test_macros)],
            'source_and_test_files': [str(p.relative_to(directory)) for p in sorted(directory.rglob('*'))
                                      if p.is_file() and p.suffix in {'.cpp', '.cc', '.cu', '.py'}],
            'resource_directories': [name for name in ['config', 'launch', 'schema', 'data', 'scripts', 'msg', 'srv']
                                     if (directory / name).is_dir()],
            'plugin_descriptions': [str(p.relative_to(directory)) for p in sorted(directory.glob('*plugins*.xml'))],
        })
    missing = selected - {p['name'] for p in packages}
    if missing:
        raise ValueError('Unknown Universe packages: ' + ', '.join(sorted(missing)))
    return packages


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('packages', nargs='*', help='package names; omit to inventory the whole snapshot')
    args = parser.parse_args()
    print(json.dumps(inventory(Path(__file__).resolve().parents[3], set(args.packages)), indent=2))


if __name__ == '__main__':
    main()
