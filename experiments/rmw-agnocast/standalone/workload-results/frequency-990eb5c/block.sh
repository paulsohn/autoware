set -eu
source build/early/generic/full-990eb5c/host.sh
y=$g/frequency-990eb5c
export BENCH_MODE=pin
check_limits() {
  for i in 4 20; do
    local path=/sys/devices/system/cpu/cpufreq/policy$i
    local low=$(cat "$path/scaling_min_freq")
    local high=$(cat "$path/scaling_max_freq")
    if [[ $block == Fixed ]];then
      [[ "$low" == 3200000 && "$high" == 3200000 ]] || return 1
    else
      [[ "$low" == 1492514 && "$high" == 5386028 ]] || return 1
    fi
  done
}
block=$1
case $block in
  Fixed) order="Base1 Full1 Full2 Base2";;
  Auto) order="Full1 Base1 Base2 Full2";;
  *) exit 2;;
esac
for tag in $order;do
  p=$y/road/cpp-coarse-pin$block$tag
  test ! -e "$p"
  test "$(df -Pm . |awk 'END{print $4}')" -gt 6000
  test "$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo)" -gt 5000
  export BENCH_VERSION=${tag%?}
  export BENCH_VERSION=${BENCH_VERSION,,}
  echo "$(date -Iseconds) $block $tag"
  check_limits
  bash "$y/road.sh" "cpp-coarse-pin$block$tag"
  check_limits
  test "$(wc -l < "$p/callback.csv")" -eq 285
  touch "$p.ok"
done
