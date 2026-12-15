set -eu
h=build/early/generic/notify-990eb5c
jobs=()
for r in 1 2 3 4; do
 order="base pipe"
 if [[ $r == 2 || $r == 3 ]]; then order="pipe base"; fi
 for hz in 10 50;do
  for arm in $order;do jobs+=("$arm:loan:$hz:$r");done
 done
done
bash "$h/run.sh" "${jobs[@]}"
