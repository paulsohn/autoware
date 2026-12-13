set -eu
here=$(realpath "$(dirname "$0")")
export RMW_IMPLEMENTATION=rmw_agnocast
hook=${AGNOCAST_HOOK:?Set AGNOCAST_HOOK to the matching absolute heap hook path}
export AGNOCAST_VIEW_ADDRESS_FILE=address
ulimit -c 0
for pair in "$@"; do
  reader=${pair%:*}
  mode=${pair#*:}
  cd "$(mktemp -d)"
  echo "$reader $mode"
  LD_PRELOAD="$hook" "$here/stock" writer "$mode" &
  writer=$!
  trap 'kill "$writer" 2>/dev/null || true; wait "$writer" || true' EXIT
  LD_PRELOAD="$hook" "$here/$reader" reader "$mode"
  wait "$writer"
  trap - EXIT
done
