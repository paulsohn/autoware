set -eu
q=experiments/rmw-agnocast/qualification-dec
for n in 1 2 3; do
  modes=(cpu view loan)
  for hz in 10 50;do
    for j in {0..2};do
      detail=${modes[$(((n+j)%3))]}
      export DETAIL=$detail
      bash "$q/replay.sh" straight$hz:candidate:$detail$n
    done
  done
done
