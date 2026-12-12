#!/usr/bin/env bash
# Run in the stripped runtime. Both arms share the same private header ABI.
set -e
source build/standalone/release-path/install/local_setup.bash
source build/gateway-index-lookup/install/local_setup.bash
source build/float-copy-adoption/experiment/install/local_setup.bash
d=/ws/build/dispatch/pending
export RMW_IMPLEMENTATION=rmw_agnocast AGNOCAST_BRIDGE_MODE=OFF
status=0
(( $# > 0 ))
for arm in "$@"; do
  LD_LIBRARY_PATH="$d/$arm:/ws/build/dispatch/control:$LD_LIBRARY_PATH" \
    timeout 15 "$d/watch-review" "$arm" || status=$?
done
exit "$status"
