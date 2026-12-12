#!/usr/bin/env bash
# Run inside the Lyrical build container from /ws.
set -eu
d=build/dispatch/rcl
e=experiments/rmw-agnocast/standalone/dispatch
read -r -a includes <<< "$(sed -n 's/^C_INCLUDES = //p' "$d/obj/CMakeFiles/rcl.dir/flags.make")"
gcc -std=gnu17 -O3 -Wall -Wextra "${includes[@]}" "$e/validation.c" \
  -L"$d/baseline" -lrcl -L/opt/ros/lyrical/lib -lrcutils -o "$d/validation"
for arm in baseline inline inline baseline inline baseline baseline inline; do
  export LD_LIBRARY_PATH="/ws/$d/$arm:$LD_LIBRARY_PATH"
  ldd "$d/validation" | grep -F "librcl.so => /ws/$d/$arm/" >&2
  "$d/validation" > "$d/samples"
  sed "s/^/$arm,/" "$d/samples"
done
