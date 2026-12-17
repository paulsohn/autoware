#!/bin/bash
set -eo pipefail
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
bash experiments/rmw-agnocast/composition/run.sh shell bash -ec '
source candidate/install/local_setup.bash
g=/repo/experiments/rmw-agnocast
source "$g/audit-pilot2/require-pilot.sh" candidate
p=disclosure
if [[ $1 == build ]]; then
  colcon build --paths /repo/src/rmw_agnocast_discovery_msgs /repo/src/rmw_agnocast_gateway --executor sequential --build-base "$p/build" --install-base "$p/install" --cmake-args -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
  source "$p/install/local_setup.bash"
  ctest --test-dir "$p/build/rmw_agnocast_gateway" --output-on-failure
fi
source "$p/install/local_setup.bash"
export TEST_GATEWAY_EXECUTABLE=/work/disclosure/install/rmw_agnocast_gateway/lib/rmw_agnocast_gateway/topic_gateway
export TEST_HEAPHOOK=/hook/libagnocast_heaphook.so ROS_DOMAIN_ID=89
export CYCLONEDDS_URI="<CycloneDDS><Domain><General><Interfaces><NetworkInterface name=\"lo\"/></Interfaces><AllowMulticast>false</AllowMulticast></General><Discovery><ParticipantIndex>auto</ParticipantIndex><Peers><Peer Address=\"127.0.0.1\"/></Peers></Discovery></Domain></CycloneDDS>"
out=$(mktemp -d /work/disclosure/replay.XXXXX)
echo "$out"
if [[ $1 == size ]]; then
  for network in rmw_cyclonedds_cpp rmw_zenoh_cpp; do
    mkdir "$out/$network"
    if [[ $network == rmw_zenoh_cpp ]]; then
      /opt/ros/lyrical/lib/rmw_zenoh_cpp/rmw_zenohd >"$out/router.log" 2>&1 &
      router=$!
      sleep .6
      kill -0 "$router"
    fi
    RMW_IMPLEMENTATION=$network python3 -u "$g/audit-pilot2/review/size.py" "$out/$network"
  done
  kill -TERM "$router"
  wait "$router" || test $? = 143
  exit
fi
if [[ $1 == routes ]]; then
  for network in rmw_cyclonedds_cpp rmw_zenoh_cpp; do
    mkdir "$out/$network"
    RMW_IMPLEMENTATION=$network python3 -u "$g/audit-pilot2/review/routes.py" "$out/$network"
  done
  exit
fi
if [[ $1 == groups ]]; then
  python3 -u "$g/manual-gateway/group-check.py" "$out/groups"
  exit
fi
if [[ $1 == exits ]]; then
  colcon build --paths "$g/audit-pilot2/review/exit" --executor sequential --build-base "$p/build" --install-base "$p/install" --cmake-args -DCMAKE_BUILD_TYPE=Release
  ulimit -c 0
fi
if [[ $1 == discovery ]]; then
  PYTHONPATH="$(dirname "$TEST_GATEWAY_EXECUTABLE"):$PYTHONPATH" python3 "$g/islands/check-policy.py"
  LD_PRELOAD="$TEST_HEAPHOOK" RMW_IMPLEMENTATION=rmw_agnocast RMW_AGNOCAST_GATEWAY_CONFIG=/tmp/unused.json python3 "$g/islands/domains.py" writer 90 1
  for network in rmw_cyclonedds_cpp rmw_zenoh_cpp; do
    echo "$network"
    TEST_RACE_NETWORK=$network timeout 150 python3 -u "$g/islands/cold-race.py" "$out/$network"
  done
  TEST_OWNER_CRASH=exhaust timeout 65 python3 -u "$g/manual-gateway/ownership.py" "$out/exhaust"
  exit
fi
if [[ $1 == build || $1 == owners ]]; then
  for mode in normal crash manual-stop; do
    unset TEST_OWNER_CRASH
    if [[ $mode != normal ]]; then export TEST_OWNER_CRASH=$mode; fi
    timeout 85 python3 -u "$g/manual-gateway/ownership.py" "$out/$mode"
  done
else
  python3 -u "$g/audit-pilot2/review/$1.py" "$out"
fi
' bash "$@"
