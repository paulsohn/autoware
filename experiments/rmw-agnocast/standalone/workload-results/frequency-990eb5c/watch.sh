set -eu
y=build/early/generic/frequency-990eb5c
for i in {1..420};do
  if test -f "$y/road/cpp-coarse-pinAutoFull2.ok" && [[ $(cat /sys/devices/system/cpu/cpufreq/policy{4,20}/scaling_{min,max}_freq|sort -u) == 3200000 ]];then
    echo "$(date -Iseconds) fixed limits detected"
    bash "$y/block.sh" Fixed > "$y/fixed.log" 2>&1 || { tail -15 "$y/fixed.log";exit 1; }
    tail -5 "$y/fixed.log"
    exit 0
  fi
  sleep 1
done
echo "No fixed-clock window detected"
exit 2
