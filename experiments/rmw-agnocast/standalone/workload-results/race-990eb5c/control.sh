set -eu
source build/early/generic/full-990eb5c/host.sh
bash "$f/build-runtime.sh" --stripped bash -ec '
arm=b
source build/early/generic/select-wait/env.sh
cd /ws/build/early/generic/race-990eb5c
mkdir /tmp/direct
cp base.so /tmp/direct/librmw_agnocast.so
export PATH_BENCH_EXPECT_RMW=/tmp/direct/librmw_agnocast.so LD_LIBRARY_PATH=/tmp/direct:$LD_LIBRARY_PATH
export AGNOCAST_RMW_POLL_TOPIC=/probe
for i in 1 2 3; do
 status=0
 timeout 8 env LD_PRELOAD=$AGNOCAST_HOOK build/rmw_agnocast/hold paused || status=$?
 echo "direct hold $i: $status"
 test "$status" = 2
done
' bash
