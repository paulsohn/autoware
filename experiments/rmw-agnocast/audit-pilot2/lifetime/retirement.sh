#!/bin/bash
set -eo pipefail
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
p=build/composition/retire
mkdir -p "$p"
patchfile=experiments/rmw-agnocast/audit-pilot2/lifetime/unregister.patch
if [[ ! -d $p/rclcpp ]]; then
  cp -a src/rclcpp/rclcpp "$p/"
  patch -p1 -d "$p/rclcpp" < "$patchfile"
fi
f=src/rclcpp/subscription_base.cpp
diff -U2 --label a/$f --label b/$f src/rclcpp/rclcpp/$f "$p/rclcpp/$f" > "$p/current.patch" || test $? = 1
cmp "$p/current.patch" "$patchfile"
diff -qr --exclude=subscription_base.cpp src/rclcpp/rclcpp "$p/rclcpp"
bash experiments/rmw-agnocast/composition/run.sh shell bash -ec '
base=/repo/experiments/rmw-agnocast/audit-pilot2
source candidate/install/local_setup.bash
source "$base/require-pilot.sh" candidate
colcon --log-base retire/log build --executor sequential --build-base retire/build \
  --install-base retire/install --paths retire/rclcpp --cmake-args -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DBUILD_TESTING=OFF
export AUDIT_SOURCE=/repo/src/rmw_agnocast
colcon build --base-paths "$base/probe" --executor sequential --build-base audit-candidate/build \
  --install-base audit-candidate/install --cmake-args -DCMAKE_BUILD_TYPE=Release
export ROS_DOMAIN_ID=89 RMW_IMPLEMENTATION=rmw_agnocast ROS_DISABLE_LOANED_MESSAGES=0
ulimit -c 0
bin=audit-candidate/install/pilot_audit/lib/pilot_audit
hook=/hook/libagnocast_heaphook.so
for overlay in candidate retire; do
  if [[ $overlay == retire ]]; then source retire/install/local_setup.bash; fi
  for reader in background direct; do
    unset AGNOCAST_RMW_POLL_TOPIC
    if [[ $reader == direct ]]; then export AGNOCAST_RMW_POLL_TOPIC=/lifetime; fi
    echo "$overlay $reader"
    for mode in automatic explicit snapshot; do
      rc=0
      timeout -k 2 25 env LD_PRELOAD=$hook "$bin/retirement" "$overlay" "$mode" || rc=$?
      expected=0
      if [[ $overlay == candidate && $mode == automatic ]]; then expected=3; fi
      test "$rc" = "$expected" || exit 1
    done
    if [[ $overlay == retire ]]; then
      timeout -k 2 25 env LD_PRELOAD=$hook "$bin/retirement" "$overlay" overlap
      for mode in registration retain shutdown footprint; do
        timeout -k 2 20 env LD_PRELOAD=$hook "$bin/lifetime" "$mode"
      done
    fi
  done
done
unset AGNOCAST_RMW_POLL_TOPIC ROS_DISABLE_LOANED_MESSAGES
export AGNOCAST_HOOK=$hook
ctest --test-dir candidate/build/rmw_agnocast -j1 --output-on-failure
'
