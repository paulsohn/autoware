set -eu
source build/early/generic/full-990eb5c/host.sh
h=$g/qualify-990eb5c
d=$g/branch-990eb5c
export BENCH_BUILD=ros BENCH_PROBE="/ws/$d/ros/build/universe_crop_benchmark/libbranch_trace.so"
for kind in diag view; do
 runtime=$f/view-runtime.sh
 if [[ $kind == diag ]];then runtime=$d/diag-runtime.sh;fi
 sed 's|select-wait/testinstall/rmw_agnocast/lib/librmw_agnocast.so:|qualify-990eb5c/$BENCH_VERSION.so:|' "$runtime" >$h/$kind-runtime.sh
 sed -e "s|$runtime|$h/$kind-runtime.sh|" -e "s|^f=.*|f=$h|" -e 's|/\$BENCH_DETAIL-\$2|/$BENCH_VERSION-$BENCH_DETAIL-$2|' "$d/$kind.sh" >$h/$kind.sh
done
for job;do
 read -r ver arm hz round <<<"${job//:/ }"
 export BENCH_DETAIL=$arm BENCH_VERSION=$ver
 kind=view; dir=crop
 if [[ $ver == probe* ]];then kind=diag;dir=traces;fi
 p=$h/$dir/$ver-$arm-branched-$hz-$round
 test -s "$h/$ver.so"
 if [[ -e $p.ok ]];then continue;fi
 while (( $(awk '/MemAvailable:/{print int($2/1024)}' /proc/meminfo)<5000 ));do sleep 3;done
 echo "$(date -Iseconds) $job"
 bash "$h/$kind.sh" cpp branched "$hz" "$round" >"$p.log" 2>&1 || { tail -20 "$p.log";exit 1; }
 test -s "$p.csv"
 if [[ $kind == diag ]];then grep -q ',received,' "$p.filter";fi
 touch "$p.ok"
done
