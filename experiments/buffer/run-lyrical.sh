#!/usr/bin/env bash
# Run a command on the host GPU inside an exported Lyrical root on a systemd laptop.
set -eu
root=${LYRICAL_ROOT:?Set LYRICAL_ROOT to the exported Lyrical container filesystem}
cuda=${CUDA_HOME:-/usr/local/cuda-13.0}
ws=$(git -C "$(dirname "$0")" rev-parse --show-toplevel)
stripped=0
if [[ ${1:-} == --stripped ]]; then stripped=1; shift; fi
mappings=(rmw_agnocast:build/standalone/poll-install
          rclcpp:build/standalone/release-path/install
          agnocastlib:build/standalone/o3-install)
args=(--ro-bind "$root" / --dev-bind /dev /dev --proc /proc --ro-bind /sys /sys
      --tmpfs /tmp --ro-bind /etc/hosts /etc/hosts --ro-bind "$(realpath "$cuda")" /usr/local/cuda-13.0
      --symlink cuda-13.0 /usr/local/cuda --bind "$ws" /ws --chdir /ws)
# Keep historical fixtures at their compiled prefix paths while selecting one benchmark build.
if [[ -n ${BUFFER_BENCHMARK_SUBJECT:-} ]]; then
  for mapping in "${mappings[@]}"; do
    package=${mapping%%:*}
    prefix=${mapping#*:}
    args+=(--ro-bind "$ws/$BUFFER_BENCHMARK_SUBJECT/$package" "/ws/$prefix/$package")
  done
fi
for lib in /usr/lib/x86_64-linux-gnu/libcuda.so* /usr/lib/x86_64-linux-gnu/libnvidia-{gpucomp,ptxjitcompiler,nvvm,ml}.so*; do
  if [[ -e "$lib" ]]; then args+=(--ro-bind "$(realpath "$lib")" "$lib"); fi
done

setup='
    export HOME=/tmp CC=/usr/bin/gcc CXX=/usr/bin/g++ MAKEFLAGS=-j1 CMAKE_BUILD_PARALLEL_LEVEL=1
    export PYTHON_CPU_COUNT=1 ENABLE_AGNOCAST=0 WRAPPER_TWO_EDGE=1 RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
    export ROS_DOMAIN_ID=${ROS_DOMAIN_ID:-194}
    source /opt/ros/lyrical/setup.bash
    if [[ -f /ws/install/local_setup.bash ]]; then source /ws/install/local_setup.bash; fi
    export LD_LIBRARY_PATH=${BUFFER_DRIVER_LIBS:+$BUFFER_DRIVER_LIBS:}/usr/local/cuda-13.0/lib64:$LD_LIBRARY_PATH
    exec "$@"
  '

case ${BUFFER_BENCHMARK_ENGINE:-bwrap} in
  bwrap)
    if ((stripped)); then args+=(--ro-bind "$ws/build/standalone/distro" /opt/ros/lyrical); fi
    exec "$(dirname "$0")/run-limited.sh" bwrap "${args[@]}" bash -ec "$setup" bash "$@";;
  docker) ;;
  *) echo "Unknown Lyrical engine: $BUFFER_BENCHMARK_ENGINE" >&2; exit 2;;
esac

engine=(docker --context default)
limit=1200m
if [[ ${BUFFER_RUNTIME_ONLY:-0} == 1 ]]; then limit=512m; fi
prefix="$root/opt/ros/lyrical"
if ((stripped)); then prefix="$ws/build/standalone/distro"; fi
mounts=(-v "$(realpath -e "$cuda"):/usr/local/cuda-13.0:ro" -v "$root/usr:/usr:ro" -v "$root/etc/alternatives:/etc/alternatives:ro"
        -v "$root/etc/ld.so.cache:/etc/ld.so.cache:ro" -v "$prefix:/opt/ros/lyrical:ro" -v "$ws:/ws")
# The exported container filesystem has placeholders for host-injected NVIDIA libraries.
driver_dir=/run/benchmark-nvidia
for lib in /usr/lib/x86_64-linux-gnu/libcuda.so* /usr/lib/x86_64-linux-gnu/libnvidia-{gpucomp,ptxjitcompiler,nvvm,ml}.so*; do
  if [[ -f $lib ]]; then mounts+=(-v "$(realpath "$lib"):$driver_dir/${lib##*/}:ro"); fi
done
if [[ -n ${BUFFER_BENCHMARK_SUBJECT:-} ]]; then
  for mapping in "${mappings[@]}"; do
    package=${mapping%%:*}
    mounts+=(-v "$ws/$BUFFER_BENCHMARK_SUBJECT/$package:/ws/${mapping#*:}/$package:ro")
  done
fi
environment=(-e "BUFFER_DRIVER_LIBS=$driver_dir")
for name in $(compgen -e); do
  case "$name" in
    SYNC_*|BENCH_*|CROP_*|PATH_BENCH_*|UNIVERSE_*|ROS_DOMAIN_ID|BUFFER_BENCHMARK_SUBJECT)
      environment+=(-e "$name");;
  esac
done
# Keep the private IPC namespace alive while Agnocast's unlink daemon drains exited pools.
docker_payload='
  status=0
  "$@" || status=$?
  shopt -s nullglob
  pools=(/dev/shm/agnocast@*)
  if ((${#pools[@]})); then
    echo "Waiting for ${#pools[@]} Agnocast pools after payload exit" >&2
    for ((i=0; i<50; ++i)); do
      sleep 0.1
      pools=(/dev/shm/agnocast@*)
      ((${#pools[@]})) || break
    done
    if ((${#pools[@]})); then
      echo "Agnocast cleanup incomplete: ${pools[*]}" >&2
      if ((status == 0)); then status=1; fi
    fi
  fi
  exit "$status"
'
container=$("${engine[@]}" create --pull=never --network none --ipc=private --shm-size="$limit" \
  --memory="$limit" --memory-swap="$limit" --device=/dev/agnocast --user "$(id -u):$(id -g)" \
  --workdir /ws "${mounts[@]}" "${environment[@]}" --entrypoint /bin/bash \
  local/autoware-migration:awf-buffer-lyrical-zenoh -c "$docker_payload" bash bash -ec "$setup" bash "$@")
trap '"${engine[@]}" rm -f "$container" >/dev/null' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
"$(dirname "$0")/run-limited.sh" "${engine[@]}" start -a "$container"
exit "$("${engine[@]}" inspect --format '{{.State.ExitCode}}' "$container")"
