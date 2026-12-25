#!/usr/bin/env bash
# Deliberately separate the endpoint limit probe from the positive smoke tests.
set -eo pipefail
test -f /driver.id
test "$(cat /sys/module/agnocast/version)" = 3.0.0
test "$(cat /sys/module/agnocast/srcversion)" = "$(cat /driver.id)"
cd /ws
source /opt/ros/lyrical/setup.bash
source install/local_setup.bash
export AGNOCAST_NO_DISCOVERY_AGENT=1 AGNOCAST_BRIDGE_MODE=off ENABLE_AGNOCAST=1
# Match upstream CTest. Keep the empty preload suffix to avoid a warning per endpoint.
LD_PRELOAD=/libagnocast_heaphook.so: install/native_lifetime/bin/lifetime churn
