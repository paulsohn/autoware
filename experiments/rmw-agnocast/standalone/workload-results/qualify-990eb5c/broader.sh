set -eu
h=build/early/generic/qualify-990eb5c
bash "$h/registration.sh" >"$h/registration.log" 2>&1
jobs=()
order='candidate native base'
for mode in nominal double jitter saturation overflow; do
 for arm in $order;do jobs+=("sync:$mode:$arm:1");done
 if [[ $order == 'candidate native base' ]]; then order='base native candidate'; else order='candidate native base';fi
done
for arm in candidate native base;do jobs+=("road:coarse:$arm:1");done
for arm in base native candidate;do jobs+=("road:fine:$arm:1");done
bash "$h/universe.sh" "${jobs[@]}"
