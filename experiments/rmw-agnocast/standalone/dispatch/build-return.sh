#!/usr/bin/env bash
# In Lyrical, reuse the detail DSOs and replace only the measurement hooks.
set -eu
e=experiments/rmw-agnocast/standalone/dispatch
out=build/dispatch/stacks/return
mkdir -p "$out"
cp build/dispatch/stacks/detail/{libagnocast,librmw_agnocast}.so "$out/"
includes=()
for dir in /opt/ros/lyrical/include/*; do
  if [[ -d $dir ]]; then includes+=("-I$dir"); fi
done
gcc -O3 -fPIC -shared -Wall -Wextra "${includes[@]}" "$e/stack-hooks.c" "$e/wait-return.c" -ldl -o "$out/hooks.so"
