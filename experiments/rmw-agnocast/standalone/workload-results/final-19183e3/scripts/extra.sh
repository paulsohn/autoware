set -eu
source build/early/generic/full-990eb5c/host.sh
r=$g/review-990eb5c
mkdir -p -m 775 "$r/paths"
cp "$g/qualify-990eb5c/"{burst.py,retire.py} "$r/"
bash "$f/build-runtime.sh" --stripped timeout -k 5 360 bash -ec '
source build/migration-guide/install/local_setup.bash
source build/standalone/o3-install/local_setup.bash
arm=b
source build/early/generic/select-wait/env.sh
v=$root/executors-990eb5c
r=$root/review-990eb5c
out=$root/final-19183e3
orig=$LD_LIBRARY_PATH
for lib in base fixed;do
  mkdir /tmp/$lib
  cp "$r/$lib.so" /tmp/$lib/librmw_agnocast.so
done
choose() {
 export PATH_BENCH_EXPECT_RMW=/tmp/$1/librmw_agnocast.so
 export LD_LIBRARY_PATH=/tmp/$1:$orig
}
choose fixed
export AGNOCAST_BRIDGE_MODE=OFF AGNOCAST_NO_DISCOVERY_AGENT=1 ROS_DISABLE_LOANED_MESSAGES=0
if ! test -f "$out/fixtures.ok"; then
  mkdir /tmp/ipc
  cp "$sub/testobj/agnocastlib/CTestTestfile.cmake" /tmp/ipc/
  LD_PRELOAD="$AGNOCAST_HOOK" ctest --test-dir /tmp/ipc --output-on-failure
  for task in "hold paused" hold registration; do
    timeout 45 env LD_PRELOAD="$AGNOCAST_HOOK" "$r/build/rmw_agnocast/"$task
  done
  env LD_PRELOAD="$AGNOCAST_HOOK" python3 "$r/burst.py"
  env LD_PRELOAD="$AGNOCAST_HOOK" python3 "$r/retire.py" reader
  for lib in base fixed; do
    choose "$lib"
    python3 "$root/portable-loans.Toisjj3b/measure/run.py" > "$out/$lib-images.csv"
    test "$(wc -l < "$out/$lib-images.csv")" -eq 961
  done
  touch "$out/fixtures.ok"
fi
'
