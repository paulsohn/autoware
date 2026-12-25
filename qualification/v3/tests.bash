#!/usr/bin/env bash
# Preserve upstream CTest commands and environments. Only redirect result paths.
set -eo pipefail
test -f /driver.id
test "$(cat /sys/module/agnocast/version)" = 3.0.0
test "$(cat /sys/module/agnocast/srcversion)" = "$(cat /driver.id)"
cd /ws
source /opt/ros/lyrical/setup.bash
source install/local_setup.bash
export CYCLONEDDS_URI='<CycloneDDS><Domain><General><Interfaces><NetworkInterface name="lo"/></Interfaces><AllowMulticast>false</AllowMulticast></General><Discovery><Peers><Peer Address="127.0.0.1"/></Peers></Discovery></Domain></CycloneDDS>'
export OPENBLAS_NUM_THREADS=1
mkdir -p /logs/tests/{test_results/agnocastlib,ament_cmake_gmock}
sed -e 's|/ws/build/agnocastlib/test_results/|/logs/tests/test_results/|g' \
    -e 's|/ws/build/agnocastlib/ament_cmake_gmock/|/logs/tests/ament_cmake_gmock/|g' \
    -e 's|/ws/install/agnocastlib/lib/libagnocast_heaphook.so|/libagnocast_heaphook.so|g' \
    build/agnocastlib/CTestTestfile.cmake >/logs/tests/CTestTestfile.cmake
ctest --test-dir /logs/tests -j1 --no-tests=error --output-on-failure --timeout 90 --output-junit /logs/tests.xml
python3 - <<'PY'
from pathlib import Path
import xml.etree.ElementTree as ET
cases = ET.parse('/logs/tests.xml').findall('.//testcase')
assert len(cases) == 21 and all(c.get('status') == 'run' and c.find('skipped') is None for c in cases)
results = list(Path('/logs/tests/test_results/agnocastlib').glob('*.gtest.xml'))
assert len(results) == len(cases)
tests = [test for path in results for test in ET.parse(path).findall('.//testcase')]
assert tests
skips = [t for t in tests if t.get('status') != 'run' or t.find('skipped') is not None]
for case in skips:
    print('SKIP', case.get('classname'), case.get('name'))
print(f'{len(skips)} skips, excluded from passes')
assert all('issue #1263' in t.find('skipped').get('message', '') for t in skips)
print(f'{len(tests)} GoogleTest cases in {len(cases)} test executables')
PY
