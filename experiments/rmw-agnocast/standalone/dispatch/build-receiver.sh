#!/usr/bin/env bash
# Rebuild only the callback object for the receiver with topic markers.
set -eu
e=experiments/rmw-agnocast/standalone/dispatch
u=build/dispatch/universe
includes=()
for dir in /opt/ros/lyrical/include/*; do
  if [[ -d $dir ]]; then includes+=("-I$dir"); fi
done
if [[ ${1:-} == completion ]]; then
  # Cache Linux thread IDs to join markers with the per-thread CPU snapshots.
  test -f "$u/tagged/libagnocast.so"
  sed -e 's/CLOCK_MONOTONIC/CLOCK_REALTIME/' \
      -e '/^#include <time.h>/a #include <unistd.h>' \
      -e 's/events\[i\].address = address;/(void)address; static _Thread_local pid_t tid; if (!tid) tid = gettid(); events[i].address = tid;/' \
      "$e/stack-hooks.c" > "$u/completion/hooks.c"
  gcc -O3 -DPATH_EVENT_CAPACITY=131072 -fPIC -shared -Wall -Wextra -Werror "${includes[@]}" \
    "$u/completion/hooks.c" "$e/wait-return.c" "$e/receiver-take.c" -ldl -o "$u/completion/receiver.so"
  exit
fi
# Stage markers use the source's system clock. Keep the event thread so a
# background epoll return cannot be mistaken for a callback worker wakeup.
sed -e 's/CLOCK_MONOTONIC/CLOCK_REALTIME/' \
    -e '/^#include <time.h>/a #include <pthread.h>' \
    -e 's/events\[i\].address = address;/(void)address; events[i].address = (uintptr_t)pthread_self();/' \
    "$e/stack-hooks.c" > "$u/receiver-hooks.c"
python3 "$e/build-stacks.py" --receiver
gcc -O3 -DPATH_EVENT_CAPACITY=131072 -fPIC -shared -Wall -Wextra -Werror "${includes[@]}" \
    "$u/receiver-hooks.c" "$e/wait-return.c" "$e/receiver-take.c" -ldl -o "$u/tagged/receiver.so"
