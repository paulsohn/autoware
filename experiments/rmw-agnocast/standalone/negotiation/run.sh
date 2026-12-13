#!/usr/bin/env bash
set -eu
here=$(realpath "$(dirname "$0")")
export RMW_IMPLEMENTATION=rmw_agnocast AGNOCAST_VIEW_ADDRESS_FILE=address
hook=${AGNOCAST_HOOK:?use an absolute hook path}
for mode in default const unique manual shared_mutable; do
  expected=owned
  if [[ $mode != default && $mode != unique && -n ${AGNOCAST_RMW_HOST_VIEW:-} ]]; then expected=shared; fi
  cd "$(mktemp -d)"
  LD_PRELOAD="$hook" "$here/build/writer" writer copy &
  writer=$!
  trap 'kill "$writer" 2>/dev/null || true; wait "$writer" || true' EXIT
  LD_PRELOAD="$hook" "$here/build/reader" "$mode" "$expected"
  wait "$writer"
  trap - EXIT
done
