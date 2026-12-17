#!/bin/bash
set -eo pipefail
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
base=experiments/rmw-agnocast/audit-pilot2/matches
bash "$base/run.sh"
p=build/composition/match-retry
mkdir -p "$p"
cp -a src/rmw_agnocast "$p/"
for arm in original once; do
  cp src/rmw_agnocast/src/graph.cpp "$p/rmw_agnocast/src/"
  git apply -R -p2 --directory="$p" "$base/backoff.patch"
  if [[ $arm == once ]]; then git apply -p2 --directory="$p" "$base/once.patch"; fi
  bash experiments/rmw-agnocast/composition/run.sh shell env ARM="$arm" bash -ec '
    source candidate/install/local_setup.bash
    base=/repo/experiments/rmw-agnocast/audit-pilot2
    source "$base/require-pilot.sh" candidate
    export ROS_DOMAIN_ID=89 RMW_IMPLEMENTATION=rmw_agnocast AGNOCAST_HOOK=/hook/libagnocast_heaphook.so
    p=match-retry
    colcon --log-base "$p/log" build --paths "$p/rmw_agnocast" --executor sequential \
      --build-base "$p/build" --install-base "$p/install" \
      --cmake-args -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
    source "$p/install/local_setup.bash"
    source "$base/require-pilot.sh" "$p"
    timeout 25 python3 "$base/matches/check.py" "$ARM"
  '
done
