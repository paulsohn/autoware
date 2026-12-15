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
if ! test -f "$r/fixtures.ok"; then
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
    python3 "$root/portable-loans.Toisjj3b/measure/run.py" > "$r/$lib-images.csv"
    test "$(wc -l < "$r/$lib-images.csv")" -eq 961
  done
  touch "$r/fixtures.ok"
fi
for load in 50 pressure 10; do
  export PATH_BENCH_HZ=$load
  unset PATH_PRESSURE
  if [[ $load == pressure ]];then export PATH_BENCH_HZ=50 PATH_PRESSURE=1;fi
  order="base fixed"
  for name in ste mte legacy events cie ecie; do
    for lib in $order;do
      prefix="$r/paths/$lib-$name-$load"
      if test -e "$prefix.ok"; then continue;fi
      choose "$lib"
      mode=$name
      if [[ $name == cie || $name == ecie ]];then
        mode=standalone-cie
        path=/ws/build/standalone/release-cie/install/callback_isolated_executor/lib
        if [[ $name == ecie ]];then path=/ws/build/standalone/event-cie;fi
        export LD_LIBRARY_PATH="$path:$LD_LIBRARY_PATH" EXPECT_CIE="$path/libcallback_isolated_executor.so"
      fi
      echo "$(date -Iseconds) $prefix"
      timeout -k 3 40 python3 "$v/case.py" "$v/install/executor_matrix/bin/path" "$AGNOCAST_HOOK" "$mode" "$prefix" > "$prefix.log" 2>&1 || { tail -12 "$prefix.log";exit 1; }
      grep -q "Verified benchmark libraries" "$prefix.log"
      touch "$prefix.ok"
    done
    if [[ $order == "base fixed" ]];then order="fixed base";else order="base fixed";fi
  done
done
'
