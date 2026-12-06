#!/usr/bin/env bash
# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail

talker_pid=""
listener_pid=""
cleanup() {
  for pid in "$talker_pid" "$listener_pid"; do
    if [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null; then
      kill -KILL "$pid" 2>/dev/null || true
      wait "$pid" 2>/dev/null || true
    fi
  done
  for log in "$TEST_UNDECLARED_OUTPUTS_DIR"/*.log; do
    while IFS= read -r line; do printf '%s\n' "$line"; done < "$log"
  done
}
trap cleanup EXIT

"$2" > "$TEST_UNDECLARED_OUTPUTS_DIR/listener.log" 2>&1 &
listener_pid=$!
"$1" > "$TEST_UNDECLARED_OUTPUTS_DIR/talker.log" 2>&1 &
talker_pid=$!

deadline=$((SECONDS + 60))
while kill -0 "$listener_pid" 2>/dev/null; do
  if (( SECONDS >= deadline )); then
    echo "Timed out waiting for five emulated Cyclone DDS messages" >&2
    exit 1
  fi
  if ! kill -0 "$talker_pid" 2>/dev/null; then
    echo "Emulated publisher exited before message exchange completed" >&2
    exit 1
  fi
  sleep 0.1
done
wait "$listener_pid"
listener_pid=""

received=0
completed=false
previous=-1
while IFS= read -r line; do
  if [[ "$line" =~ Received:\ \'hello\ from\ bazel\ ([0-9]+)\' ]]; then
    sequence=${BASH_REMATCH[1]}
    (( sequence > previous ))
    previous=$sequence
    received=$((received + 1))
  fi
  if [[ "$line" == *"Received 5 messages; smoke test passed"* ]]; then completed=true; fi
done < "$TEST_UNDECLARED_OUTPUTS_DIR/listener.log"
[[ "$received" -eq 5 && "$completed" == true ]]

kill -INT "$talker_pid"
deadline=$((SECONDS + 10))
while kill -0 "$talker_pid" 2>/dev/null; do
  if (( SECONDS >= deadline )); then
    echo "Emulated publisher did not shut down on SIGINT" >&2
    exit 1
  fi
  sleep 0.1
done
wait "$talker_pid"
talker_pid=""
echo "AArch64 Cyclone DDS exchange passed: five increasing messages and publisher shutdown"
