#!/usr/bin/env bash
# Two orders of the same 285-frame workload. Run from the colcon workspace.
set -eu
x=$(dirname "$0")
dest=${1:?fresh output directory under build/road}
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
      if [[ $arm == candidate ]]; then option=(candidate); fi ;;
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
    cpp=(native baseline candidate cyclone zenoh)
    python=(baseline candidate cyclone zenoh)
    if [[ $order == reverse ]]; then
      cpp=(zenoh cyclone candidate baseline native)
      python=(zenoh cyclone candidate baseline)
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
