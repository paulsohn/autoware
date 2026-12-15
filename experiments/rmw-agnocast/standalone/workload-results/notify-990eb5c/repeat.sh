set -eu
h=build/early/generic/notify-990eb5c
jobs=()
for r in 5 6 7 8; do
 order="pipe base"
 if [[ $r == 6 || $r == 7 ]]; then order="base pipe"; fi
 for hz in 50 10;do
  for arm in $order;do jobs+=("$arm:loan:$hz:$r");done
 done
done
bash "$h/run.sh" "${jobs[@]}"
