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
mkdir -p "$r/repeats"
for round in 1 2 3 4; do
for load in 50 10; do
  export PATH_BENCH_HZ=$load
  unset PATH_PRESSURE
  if [[ $load == pressure ]];then export PATH_BENCH_HZ=50 PATH_PRESSURE=1;fi
  order="base fixed"
  if ((round % 2 == 0));then order="fixed base";fi
  for name in cie legacy; do
    if [[ $name == legacy && $load == 10 ]];then continue;fi
    for lib in $order;do
      prefix="$r/repeats/$lib-$name-$load-$round"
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
done
'
