set -eu
source build/early/generic/full-990eb5c/host.sh
h=$g/meta-990eb5c
bash "$f/build-runtime.sh" --stripped bash -ec '
arm=b
source build/early/generic/select-wait/env.sh
cd /ws/build/early/generic/meta-990eb5c
mkdir /tmp/contracts
for variant; do
 echo "Testing $variant"
 mkdir /tmp/$variant
 cp "$variant.so" /tmp/$variant/librmw_agnocast.so
 sed "s|\"$sub/testobj/rmw_agnocast\")|\"/tmp/$variant\")|" "$sub/testobj/rmw_agnocast/test/CTestTestfile.cmake" >/tmp/contracts/CTestTestfile.cmake
 grep "^add_test(buffer_roundtrip " /tmp/contracts/CTestTestfile.cmake |grep "/tmp/$variant"
 ctest --test-dir /tmp/contracts --output-on-failure -R "^buffer_" | tee /tmp/contract.log
 grep -q "100% tests passed, 0 tests failed out of 6" /tmp/contract.log
 if grep -q "Skipped" /tmp/contract.log; then exit 1; fi
done
' bash "$@"
