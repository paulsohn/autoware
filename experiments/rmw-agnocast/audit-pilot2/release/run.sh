#!/bin/bash
set -eo pipefail
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
python3 experiments/rmw-agnocast/audit-pilot2/release/prepare.py original log retry stop clean
bash experiments/rmw-agnocast/composition/run.sh shell bash -ec '
source candidate/install/local_setup.bash
base=/repo/experiments/rmw-agnocast/audit-pilot2
source "$base/require-pilot.sh" candidate
export ROS_DOMAIN_ID=89 AGNOCAST_HOOK=/hook/libagnocast_heaphook.so
ulimit -c 0
for arm in original log retry stop clean; do
  (
    p=release/$arm
    paths=("$p/agnocastlib")
    if [[ $arm == stop || $arm == clean ]]; then paths+=("$p/rmw_agnocast"); fi
    testing=OFF
    if [[ $arm == clean ]]; then testing=ON; fi
    build() {
      colcon --log-base "$p/log" build --executor sequential --build-base "$p/build" --install-base "$p/install" --paths "$@" --cmake-args -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=$testing -DCMAKE_POLICY_VERSION_MINIMUM=3.5
    }
    build "${paths[@]}"
    source "$p/install/local_setup.bash"
    if [[ $arm == stop || $arm == clean ]]; then source "$base/require-pilot.sh" "$p"; fi
    build "$base/release"
    for mode in race once persistent invalid; do
      if [[ $arm == clean && $mode != race ]]; then continue; fi
      rc=0
      timeout 30 env LD_PRELOAD=$AGNOCAST_HOOK "$p/install/release_audit/bin/release_probe" "$arm" "$mode" "/work/$p/install/agnocastlib/lib/libagnocast.so" || rc=$?
      echo "exit $arm $mode $rc"
      if [[ $arm == original && $mode != race ]]; then test "$rc" = 1; else test "$rc" = 0; fi
    done
    if [[ $arm == clean ]]; then
      LD_PRELOAD=$AGNOCAST_HOOK "$p/build/agnocastlib/test_ipc"
      ctest --test-dir "$p/build/rmw_agnocast" -j1 --output-on-failure
    fi
  )
done
'
