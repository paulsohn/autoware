#!/usr/bin/env bash
# Compare the pinned installed queued baseline with the installed export sender.
set -eu
cd "$(git rev-parse --show-toplevel)"
export BUFFER_BENCHMARK_ENGINE=docker
export LYRICAL_ROOT=${LYRICAL_ROOT:-$(cat build/agnocast-lyrical/universe-root)}
label=${1:?supply a fresh label}
mode=${2:?choose build, qualify, faults or burst}
if [[ $mode == build || $mode == qualify ]]; then
  experiments/buffer/run-lyrical.sh bash -ec '
    source build/gateway-index-lookup/install/local_setup.bash
    source build/float-copy-adoption/experiment/install/local_setup.bash
    b=build/installed-handoff
    d=experiments/rmw-agnocast/plugin-comparison
    if [[ $2 == build ]]; then
      args=(--base-paths src/rmw_agnocast_gateway --build-base "$b/build" --install-base "$b/install")
      colcon --log-base "$b/log" build "${args[@]}" --executor sequential --cmake-args -DCMAKE_BUILD_TYPE=Release
      colcon --log-base "$b/log" test "${args[@]}" --return-code-on-test-failure
      cmake --build build/plugin-comparison --target recorder_probe -j1
      exit
    fi
    source "$b/install/local_setup.bash"
    libexec=$(ros2 pkg prefix rmw_agnocast_gateway)/lib/rmw_agnocast_gateway
    export BENCH_INSTALLED_GATEWAY=$libexec/topic_gateway
    export TEST_GATEWAY_EXECUTABLE=$BENCH_INSTALLED_GATEWAY
    export TEST_HEAPHOOK=/ws/build/migration-guide/packaged-hook-check/libagnocast_heaphook.so
    export BENCH_DESTINATION_WORKER=$libexec/export_destination
    python3 "$d/check_destination_frame.py"
    python3 experiments/rmw-agnocast/manual-gateway/network-check.py "$b/$1-auto"
    for network in rmw_cyclonedds_cpp rmw_zenoh_cpp; do
      python3 "$d/check_destination_custom.py" "$network" installed "$1"
    done
  ' bash "$label" "$mode"
  exit
fi
baseline=build/gateway-index-lookup/install/rmw_agnocast_gateway/lib/rmw_agnocast_gateway/topic_gateway
[[ $(git hash-object "$baseline") == $(git rev-parse 96bb2d171:src/rmw_agnocast_gateway/gateway.py) ]] || {
  echo "Queued gateway baseline differs from experiment commit 96bb2d171" >&2
  exit 1
}
run() {
  experiments/buffer/run-lyrical.sh bash -ec '
    source build/gateway-index-lookup/install/local_setup.bash
    source build/float-copy-adoption/experiment/install/local_setup.bash
    if [[ $1 == candidate ]]; then source build/installed-handoff/install/local_setup.bash; fi
    export BENCH_INSTALLED_GATEWAY=$(ros2 pkg prefix rmw_agnocast_gateway)/lib/rmw_agnocast_gateway/topic_gateway
    export BENCH_SCAN_NETWORK=$2
    export CYCLONEDDS_URI="<CycloneDDS><Domain><Internal><SocketReceiveBufferSize min=\"8MiB\" max=\"8MiB\"/></Internal></Domain></CycloneDDS>"
    shift 2
    exec python3 "experiments/rmw-agnocast/plugin-comparison/$1.py" "${@:2}"
  ' bash "$@"
}
for backend in rmw_cyclonedds_cpp rmw_zenoh_cpp; do
  case $mode in
    faults)
      for fault in destination rejoin shutdown; do
        run candidate "$backend" recorder_trial candidate "$label-$backend" "$fault"
      done;;
    burst)
      for trial in 1 2 3 4; do
        arms=(baseline candidate)
        if ((trial%2==0)); then arms=(candidate baseline); fi
        for arm in "${arms[@]}"; do
          run "$arm" "$backend" burst_trial "$arm" "$backend" 3 131072 "$label-$backend-3-131072-$trial-$arm"
        done
      done;;
    *) exit 2;;
  esac
done
