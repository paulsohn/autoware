# Supplemental ownership controls and the full container topology comparison.
set -eu
q=experiments/rmw-agnocast/qualification-dec
o=build/composition/dec
python3 "$q/watch.py" "$o/diagnostics" >> "$o/extended-host" &
mon=$!
trap 'kill "$mon" 2>/dev/null || true' EXIT
for round in 1 2 3;do
  order=(native agnocast zenoh cyclone)
  for hz in 10 50;do
    for j in {0..3};do
      stack=${order[$(((round+j)%4))]}
      tag=x-$hz-$round-$stack
      echo "$(date -Is) $tag"
      cases=(off fanout mixed)
      if [[ $stack == native ]];then cases=(fanout mixed);fi
      bash "$q/compose.sh" "$stack" "$tag" "$((1000/hz))" --frames 110 --cases "${cases[@]}" > "$o/$tag.log" 2>&1 || { tail -8 "$o/$tag.log"; echo "$tag" >> "$o/failed"; }
    done
  done
done
