#!/usr/bin/env bash
# Host entry point. Reuse the qualified gateway executable with the selected IPC overlay.
set -e
export BENCH_IPC_PROFILE=${1:?profile}
mkdir -m 775 "build/ipc-stage/$BENCH_IPC_PROFILE/network"
bash build/dispatch/runtime.sh bash -ec '
if [[ $BENCH_IPC_PROFILE != ros ]]; then
  source build/agnocast-lyrical/install/local_setup.bash
  source build/migration-guide/install/local_setup.bash
fi
source build/standalone/release-path/install/local_setup.bash
source build/road/qualification/install/local_setup.bash
source "build/ipc-stage/$BENCH_IPC_PROFILE/install/local_setup.bash"
export TEST_GATEWAY_EXECUTABLE=/ws/build/road/qualification/install/rmw_agnocast_gateway/lib/rmw_agnocast_gateway/topic_gateway
export TEST_HEAPHOOK=/ws/build/migration-guide/packaged-hook-check/libagnocast_heaphook.so
export CYCLONEDDS_URI="<CycloneDDS><Domain><General><Interfaces><NetworkInterface name=\"lo\"/></Interfaces><AllowMulticast>false</AllowMulticast></General><Discovery><ParticipantIndex>auto</ParticipantIndex><Peers><Peer Address=\"127.0.0.1\"/></Peers></Discovery></Domain></CycloneDDS>"
python3 experiments/rmw-agnocast/manual-gateway/network-check.py "build/ipc-stage/$BENCH_IPC_PROFILE/network/routes"
'
