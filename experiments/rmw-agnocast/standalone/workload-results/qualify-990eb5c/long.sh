set -eu
h=build/early/generic/qualify-990eb5c
for i in 1 2 3 4 5 6;do
 case $i in
 1) order='candidate base native';;
 2) order='native base candidate';;
 3) order='base native candidate';;
 4) order='candidate native base';;
 5) order='native candidate base';;
 6) order='base candidate native';;
 esac
 rates="10 50"
 if (( i%2 == 0 )); then rates="50 10"; fi
 for hz in $rates; do
 for arm in $order; do
  p=$h/crop/$arm-loan-branched-$hz-$i
  if test -e "$p.ok";then continue;fi
  if [[ $arm == native ]]; then
   (source build/early/generic/full-990eb5c/host.sh
    echo "$(date -Iseconds) $p"
    bash "$h/native.sh" native branched "$hz" "$i" >"$p.log" 2>&1 || { tail -10 "$p.log";exit 1; }
    test -s "$p.csv"; touch "$p.ok")
  else
   bash "$h/run.sh" "$arm:loan:$hz:$i"
  fi
 done;done
done
