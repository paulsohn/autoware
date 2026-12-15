#!/bin/bash
# Run as the normal login user. Only writes to the two cpufreq policies require sudo.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
echo "Waiting for the four normal-frequency controls before requesting sudo."
for i in {1..120}; do
  if test -f "$here/road/cpp-coarse-pinAutoFull2.ok"; then break; fi
  sleep 2
done
test -f "$here/road/cpp-coarse-pinAutoFull2.ok"
test ! -e "$here/road/cpp-coarse-pinFixedBase1"
cd /sys/devices/system/cpu/cpufreq
test "$(cat /sys/devices/system/cpu/cpu4/topology/thread_siblings_list)" = 4,20
declare -A lo hi
for p in policy4 policy20; do
  lo[$p]=$(cat "$p/scaling_min_freq")
  hi[$p]=$(cat "$p/scaling_max_freq")
  test "${lo[$p]}" -lt 3200000
  test "${hi[$p]}" -gt 3200000
  echo "$p initial ${lo[$p]} to ${hi[$p]} kHz"
done
# Keep a single foreground process responsible for the changes and their rollback.
sudo /bin/bash -s -- "${lo[policy4]}" "${hi[policy4]}" "${lo[policy20]}" "${hi[policy20]}" <<'ROOT'
set -eu
cd /sys/devices/system/cpu/cpufreq
restore() {
  trap '' INT TERM HUP
  set +e
  echo "$1" >policy4/scaling_min_freq
  echo "$2" >policy4/scaling_max_freq
  echo "$3" >policy20/scaling_min_freq
  echo "$4" >policy20/scaling_max_freq
  for p in policy4 policy20; do
    echo "$p restored $(cat "$p/scaling_min_freq") to $(cat "$p/scaling_max_freq") kHz"
  done
}
trap 'restore "$@"' EXIT
trap 'exit 130' INT HUP TERM
for p in policy4 policy20;do
  echo 3200000 >"$p/scaling_max_freq"
  echo 3200000 >"$p/scaling_min_freq"
  test "$(cat "$p/scaling_min_freq")" = 3200000
  test "$(cat "$p/scaling_max_freq")" = 3200000
done
echo "Limits active for 240 seconds. Ctrl-C restores early."
sleep 240
ROOT
for p in policy4 policy20; do
  test "$(cat "$p/scaling_min_freq")" = "${lo[$p]}"
  test "$(cat "$p/scaling_max_freq")" = "${hi[$p]}"
done
