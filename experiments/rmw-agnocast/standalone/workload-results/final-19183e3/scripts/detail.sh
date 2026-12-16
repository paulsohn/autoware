set -eu
f=build/early/generic/final-19183e3
for round in 1 2;do
 order=(cpu view loan)
 if [[ $round == 2 ]];then order=(loan view cpu);fi
 for pattern in straight:50 straight:10 branched:50 branched:10;do
hz=${pattern#*:}; kind=${pattern%:*}
 for a in "${order[@]}";do
 log="$f/crop/$a-$kind-$hz-$round.log"
 echo "$log"
 BENCH_DETAIL=$a bash "$f/view.sh" cpp "$kind" "$hz" "$round" >"$log" 2>&1 || { tail -10 "$log";exit 1; }
 done
 done
done
