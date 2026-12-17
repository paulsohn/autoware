#!/bin/bash
set -eo pipefail
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
for arm in original preserve; do
  p=build/composition/wait-$arm
  mkdir -p "$p"
  cp -a src/rmw_agnocast "$p/"
  base=experiments/rmw-agnocast/audit-pilot2/mapping
  git apply -R -p2 --directory="$p" "$base/unified.patch"
  if [[ $arm == preserve ]]; then git apply -p2 --directory="$p" "$base/preserve.patch"; fi
done
bash experiments/rmw-agnocast/composition/run.sh shell bash -ec '
base=/repo/experiments/rmw-agnocast/audit-pilot2
source candidate/install/local_setup.bash
source "$base/require-pilot.sh" candidate
export ROS_DOMAIN_ID=89 AGNOCAST_HOOK=/hook/libagnocast_heaphook.so
ulimit -c 0
colcon build --paths "$base/mapping" --executor sequential --build-base mapping/build \
  --install-base mapping/install --cmake-args -DCMAKE_BUILD_TYPE=Release
for arm in candidate wait-original wait-preserve; do
  (
    if [[ $arm != candidate ]]; then
      colcon --log-base "$arm/log" build --paths "$arm/rmw_agnocast" --executor sequential \
        --build-base "$arm/build" --install-base "$arm/install" \
        --cmake-args -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
      source "$arm/install/local_setup.bash"
      source "$base/require-pilot.sh" "$arm"
    fi
    WAIT_ARM=$arm python3 "$base/mapping/run.py"
    WAIT_ARM=$arm WAIT_MIXED=1 python3 "$base/mapping/run.py"
  )
done
'
