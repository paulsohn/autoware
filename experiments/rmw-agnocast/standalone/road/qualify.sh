#!/usr/bin/env bash
# Two orders of the same 285-frame workload. Run from the colcon workspace.
set -eu
x=$(dirname "$0")
dest=${1:?fresh output directory under build/road}
profile=${2:-all}
case "$profile" in
  ros) export BENCH_ROAD_ROS_ONLY=1 ;;
  ipc|all) unset BENCH_ROAD_ROS_ONLY ;;
  *) exit 2 ;;
esac
mkdir -m 775 "$dest"
export BENCH_ROAD_CIE=1
run_case() {
  local family=$1 grid=$2 arm=$3 mode=$3 out="$dest/$order-$1-$2-$3"
  local -a args=() option=()
  case "$arm" in
    baseline|candidate)
      args=(--stripped)
      mode=standalone
      if [[ $family == cpp ]]; then mode=paired; fi
      if [[ $arm == candidate ]]; then option=(candidate); fi
      if [[ ${profile:-} == ipc ]]; then
        export BENCH_ROAD_APP=/ws/build/ipc-stage/app/install
        export BENCH_ROAD_PREFIX=/ws/build/ipc-stage/baseline/install
        if [[ $arm == candidate ]]; then export BENCH_ROAD_PREFIX=/ws/build/ipc-stage/B/install; fi
        option=(candidate)
      fi ;;
    cyclone|zenoh)
      if [[ $family == cpp ]]; then option=(network-edge); fi ;;
    native) [[ $family == cpp ]] || return 2 ;;
    *) return 2 ;;
  esac
  echo "Running $out"
  [[ $(df -Pm "$dest" | awk 'END {print $4}') -gt 4096 ]] || exit 75
  bash build/dispatch/runtime.sh "${args[@]}" bash "$x/run.sh" "$mode" "$out" 285 "$grid" "${option[@]}" >"$out.log" 2>&1 || return 1
  # Only the just-created bag is temporary. Keep traces, checksums and any failed bag.
  bash build/dispatch/runtime.sh bash -ec '
    bash "$1/run.sh" check "$2" 285
    if [[ $3 == temporary ]]; then
      sha256sum "$2"/bag/*.mcap > "$2/bag/checksums"
      for file in "$2"/bag/*.mcap; do unlink "$file"; done
    fi
  ' bash "$x" "$out" "${ROAD_BAGS:-temporary}" >"$out.check" 2>&1 || return 1
  tail -3 "$out.check"
}
for order in forward reverse; do
  for grid in coarse fine; do
    if [[ $profile != all && $grid == fine ]]; then continue; fi
    cpp=(native baseline candidate cyclone zenoh)
    python=(baseline candidate cyclone zenoh)
    if [[ $order == reverse ]]; then
      cpp=(zenoh cyclone candidate baseline native)
      python=(zenoh cyclone candidate baseline)
    fi
    if [[ $profile == ros ]]; then
      if [[ $order == reverse ]]; then continue; fi
      cpp=(candidate)
      python=(candidate)
    elif [[ $profile == ipc ]]; then
      cpp=(baseline candidate)
      if [[ $order == reverse ]]; then cpp=(candidate baseline); fi
      python=("${cpp[@]}")
    fi
    for family in cpp python; do
      cases=("${cpp[@]}")
      if [[ $family == python ]]; then cases=("${python[@]}"); fi
      for arm in "${cases[@]}"; do
        if ! run_case "$family" "$grid" "$arm"; then
          echo "Failed $order-$family-$grid-$arm"
          previous=$order
          order=retry-$order
          run_case "$family" "$grid" "$arm" || exit 1
          order=$previous
        fi
      done
    done
  done
done
