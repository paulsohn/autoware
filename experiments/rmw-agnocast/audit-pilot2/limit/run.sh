#!/bin/bash
set -eo pipefail
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
p=build/composition/limit-fallback
mkdir -p "$p"
cp -a src/rmw_agnocast "$p/"
git apply -p2 --directory="$p" experiments/rmw-agnocast/audit-pilot2/limit/fallback.patch
bash experiments/rmw-agnocast/composition/run.sh shell bash -ec '
base=/repo/experiments/rmw-agnocast/audit-pilot2
source candidate/install/local_setup.bash
source "$base/require-pilot.sh" candidate
export ROS_DOMAIN_ID=89 RMW_IMPLEMENTATION=rmw_agnocast AGNOCAST_HOOK=/hook/libagnocast_heaphook.so
ulimit -c 0
colcon build --paths "$base/limit" --executor sequential --build-base limit/build \
  --install-base limit/install --cmake-args -DCMAKE_BUILD_TYPE=Release
for arm in candidate limit-fallback; do
  if [[ $arm != candidate ]]; then
    colcon --log-base "$arm/log" build --paths "$arm/rmw_agnocast" --executor sequential \
      --build-base "$arm/build" --install-base "$arm/install" \
      --cmake-args -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
    source "$arm/install/local_setup.bash"
    source "$base/require-pilot.sh" "$arm"
  fi
  unset AGNOCAST_RMW_POLL_TOPIC
  timeout 20 env LD_PRELOAD="$AGNOCAST_HOOK" limit/install/limit_audit/bin/limit_check "$arm" repoll
  for mode in worker direct; do
    if [[ $mode == direct ]]; then export AGNOCAST_RMW_POLL_TOPIC=/limit; fi
    timeout 20 env LD_PRELOAD="$AGNOCAST_HOOK" limit/install/limit_audit/bin/limit_check "$arm"
  done
done
ctest --test-dir limit-fallback/build/rmw_agnocast -j1 --output-on-failure
'
