set -eu
u=build/early/generic/final-19183e3
exec 8>build/standalone-comprehensive.lock
flock -w 2600 8
test -f "$u/series.log"
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root) BUFFER_BENCHMARK_ENGINE=docker ROS_DOMAIN_ID=87
while (( $(awk '/MemAvailable:/{print int($2/1024)}' /proc/meminfo)<7000 ));do sleep 5;done
date
bash build/early/generic/full-990eb5c/build-runtime.sh bash "$u/build.sh" >"$u/build.log" 2>&1 || { tail -25 "$u/build.log";exit 1; }
date
flock -u 8
sleep 20
vmstat -w 5 >"$u/sweep.vmstat" &
pid=$!
trap 'kill "$pid"' EXIT
bash "$u/sweep.sh" native-1 cpp-1 cyclone-1 zenoh-1 zenoh-2 cyclone-2 cpp-2 native-2 >"$u/sweep.log" 2>&1
date
