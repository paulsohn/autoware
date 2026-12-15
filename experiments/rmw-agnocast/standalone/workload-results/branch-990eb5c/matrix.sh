set -eu
source build/early/generic/full-990eb5c/host.sh
d=build/early/generic/branch-990eb5c
for r in 1 2 3 4 5 6; do
 case $r in
 1) order="loan native view zenoh cpu cyclone cpp";;
 2) order="cpp cyclone cpu zenoh view native loan";;
 3) order="native cpu cyclone view cpp loan zenoh";;
 4) order="zenoh loan cpp view cyclone cpu native";;
 5) order="view cpp zenoh cyclone native cpu loan";;
 6) order="loan cpu native cyclone zenoh cpp view";;
 esac
 hzlist="10 50"; if ((r%2==0));then hzlist="50 10";fi
 for hz in $hzlist;do
 for a in $order;do
 p="$d/crop/$a-branched-$hz-$r"
 if test -e "$p.ok";then continue;fi
 while (( $(awk '/MemAvailable:/{print int($2/1024)}' /proc/meminfo)<5000 ));do sleep 3;done
 echo "$(date -Iseconds) $p"
 case $a in
 cpu|view|loan) runner=view; arm=cpp;;
 *) runner=crop; arm=$a;;
 esac
 if BENCH_DETAIL=$a bash "$d/$runner.sh" "$arm" branched "$hz" "$r" >"$p.log" 2>&1;then
  touch "$p.ok"
 else
  tail -9 "$p.log"; echo "failed $p"; exit 1
 fi
 done;done
done
