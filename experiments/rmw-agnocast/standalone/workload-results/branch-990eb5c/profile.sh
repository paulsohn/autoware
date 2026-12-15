set -eu
source build/early/generic/full-990eb5c/host.sh
d=build/early/generic/branch-990eb5c
for r in 1 2; do
 order="loan native cpu view"
 if [[ $r == 2 ]];then order="view cpu native loan"; fi
 for hz in 10 50; do
 for a in $order;do
 p="$d/traces/$a-branched-$hz-$r"
 if [[ -e "$p.ok" ]];then continue;fi
 while (( $(awk '/MemAvailable:/{print int($2/1024)}' /proc/meminfo)<5000 ));do sleep 3;done
 echo "$(date -Iseconds) $p"
 if [[ $a == native ]];then arm=native; export BENCH_BUILD=native; else arm=cpp; export BENCH_BUILD=ros;fi
 export BENCH_PROBE="/ws/$d/$BENCH_BUILD/build/universe_crop_benchmark/libbranch_trace.so"
 BENCH_DETAIL=$a bash "$d/diag.sh" "$arm" branched "$hz" "$r" >"$p.log" 2>&1 || { tail -15 "$p.log";exit 1; }
 for role in pub filter filter2 sub tap;do test -s "$p.$role" || { echo "missing $p.$role"; exit 1; };done
 touch "$p.ok"
 done;done
done
