#!/usr/bin/env bash
# Use the same stripped overlay and route matrix as check-self.
set -e
source build/standalone/release-path/install/local_setup.bash
source build/gateway-index-lookup/install/local_setup.bash
source build/float-copy-adoption/experiment/install/local_setup.bash
test ! -e /opt/ros/lyrical/lib/libddsc.so
export RMW_IMPLEMENTATION=rmw_agnocast ROS_DOMAIN_ID=176 AGNOCAST_BRIDGE_MODE=OFF
out=/ws/build/dispatch/pending
export LD_LIBRARY_PATH="$out/$1:/ws/build/dispatch/control:$LD_LIBRARY_PATH"
probe=check
if [[ $1 == index ]]; then probe=check-index; fi
case $1 in
  baseline|selective|grouped|unlocked|unlink|batch|owned|watch|bounded) unset CHECK_PENDING_COUNT ;;
  *) export CHECK_PENDING_COUNT=1 ;;
esac
run=(timeout -k 2 20 env LD_PRELOAD=/ws/build/rehearsal-confirm/libagnocast_heaphook.so)
if [[ ( $1 == watch || $1 == bounded ) && ${2:-} == matches ]]; then
  export ROS_DISABLE_LOANED_MESSAGES=1 REVIEW_ARM="$1"
  for test in check-matches.py dispatch/watch-matches.py; do
    "${run[@]}" python3 "experiments/rmw-agnocast/standalone/$test"
  done
  bash experiments/rmw-agnocast/standalone/check-qos-contract.sh \
    build/rehearsal-confirm/contract-probes/qos_contract_check build/rehearsal-confirm/libagnocast_heaphook.so
  exit
fi
if [[ ${2:-} == scale ]]; then
  unset AGNOCAST_RMW_POLL_TOPIC
  if [[ $3 == stress ]]; then export AGNOCAST_RMW_POLL_TOPIC=/idle_0; fi
  ROS_DISABLE_LOANED_MESSAGES=1 "${run[@]}" "$out/scale" "$1" "$3" "${4:-}"
  exit
fi
if [[ ( $1 == batch || $1 == owned ) && ${2:-} == lifetime ]]; then
  unset AGNOCAST_RMW_POLL_TOPIC
  ROS_DISABLE_LOANED_MESSAGES=1 "${run[@]}" "$out/$1-lifetime"
  exit
fi
if [[ ${2:-} == waiters ]]; then
  unset AGNOCAST_RMW_POLL_TOPIC
  ROS_DISABLE_LOANED_MESSAGES=1 "${run[@]}" "$out/waiters"
  exit
fi
ROS_DISABLE_LOANED_MESSAGES=1 "${run[@]}" "$out/$probe" topics
export ROS_DISABLE_LOANED_MESSAGES=0 AGNOCAST_RMW_POLL_TOPIC=/poll_check_topic
"${run[@]}" build/rehearsal-confirm/contract-probes/deadline_check /contract_deadline
for route in 0 1; do
  for reuse in 0 1 drain; do
    export AGNOCAST_RMW_READY_ROUTE=$route AGNOCAST_RMW_REUSE_WAIT_FD=$reuse
    echo "$1 route=$route reuse=$reuse"
    "${run[@]}" build/standalone/poll-probe/poll_check
  done
done
