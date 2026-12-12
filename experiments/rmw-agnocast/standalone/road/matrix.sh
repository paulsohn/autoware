#!/usr/bin/env bash
# Host-side sequential replay. Preserve partial logs and fail after checking all cases.
set -eu
x=$(dirname "$0")
dest=${1:?Pass a fresh output directory under build/road}
shift
mkdir "$dest"
chmod g+w "$dest"
if (( $# == 0 )); then
  set -- fine-standalone fine-cyclone fine-zenoh coarse-standalone coarse-cyclone coarse-zenoh
fi
status=0
for item in "$@"; do
  mode=${item#*-}
  grid=${item%%-*}
  args=()
  if [[ $mode == standalone || $mode == paired ]]; then args=(--stripped); fi
  echo "Running $item"
  if ! bash "${DISPATCH_RUNNER:-build/dispatch/runtime.sh}" "${args[@]}" bash "$x/run.sh" \
      "$mode" "$dest/$item" 285 "$grid" >"$dest/$item.log" 2>&1; then
    tail -6 "$dest/$item.log"
    status=1
    continue
  fi
  if ! experiments/buffer/run-lyrical.sh bash "$x/run.sh" check "$dest/$item" 285 \
      >"$dest/$item.check" 2>&1; then
    status=1
  fi
  cat "$dest/$item.check"
done
exit "$status"
