set -eu
source build/early/generic/full-990eb5c/host.sh
h=$g/review-990eb5c
bash "$f/build-runtime.sh" --stripped bash -ec '
arm=b
source build/early/generic/select-wait/env.sh
export CC=/usr/bin/clang-21 CXX=/usr/bin/clang++-21 RMW_IMPLEMENTATION=rmw_zenoh_cpp
cd /ws/build/early/generic/review-990eb5c
colcon build --paths rmw_agnocast --executor sequential --cmake-args -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON -DCMAKE_CXX_FLAGS=--gcc-install-dir=/usr/lib/gcc/x86_64-linux-gnu/15 -DCMAKE_SHARED_LINKER_FLAGS=-Wl,-z,defs
export RMW_IMPLEMENTATION=rmw_agnocast
export PATH_BENCH_EXPECT_RMW=$PWD/install/rmw_agnocast/lib/librmw_agnocast.so
export LD_LIBRARY_PATH=$PWD/install/rmw_agnocast/lib:$LD_LIBRARY_PATH
cp "$PATH_BENCH_EXPECT_RMW" fixed.so
timeout 10 env LD_PRELOAD="$AGNOCAST_HOOK" build/rmw_agnocast/limits
timeout 30 env LD_PRELOAD="$AGNOCAST_HOOK" build/rmw_agnocast/overlap
mkdir /tmp/contracts
sed "s|\"$PWD/build/rmw_agnocast\")|\"$PWD/install/rmw_agnocast/lib\")|" build/rmw_agnocast/test/CTestTestfile.cmake >/tmp/contracts/CTestTestfile.cmake
grep "^add_test(buffer_roundtrip " /tmp/contracts/CTestTestfile.cmake |grep "/install/rmw_agnocast/lib"
set -o pipefail
ctest --test-dir /tmp/contracts --output-on-failure |tee /tmp/contracts.log
test "$(grep -c Passed /tmp/contracts.log)" -eq 25
ctest --test-dir /tmp/contracts --output-on-failure -R "^poll_default$" --repeat until-fail:20
ctest --test-dir /tmp/contracts --output-on-failure -R "^lease$" --repeat until-fail:5
export LD_PRELOAD="$AGNOCAST_HOOK"
python3 "$root/codec-adoption-8dd5131/long_topics.py"
python3 "$root/stage-e/check-idle-reader.py"
for i in {1..10};do python3 "$sub/graph_cache.py";echo "graph $i";done
python3 "$sub/extra.py"
for i in {1..4};do python3 "$root/broad-629a9d6/churn.py" > "churn-$i.csv";done
python3 "$root/broad-629a9d6/mixed.py" "$PWD/build/rmw_agnocast/test/buffer_check" > mixed.csv
echo "Mixed and churn passed"
' bash
