#!/usr/bin/env bash
# Run inside the same bounded runtime as the selective graph benchmark.
set -eu
e=experiments/rmw-agnocast/standalone/dispatch
out=build/dispatch/pending/scale-results
if [[ ${1:-} == grouped ]]; then out=build/dispatch/pending/grouped-results; fi
expected=20
shape=regular
if [[ ${1:-} == unlocked || ${1:-} == unlink || ${1:-} == batch ]]; then
  out=build/dispatch/pending/$1-results
  expected=26
  shape=varied
fi
mkdir "$out"
export BUFFER_RUNTIME_ONLY=1
for n in {1..6}; do
  arms=(baseline selective)
  if ((n % 2 == 0)); then arms=(selective baseline); fi
  if [[ ${1:-} == grouped || ${1:-} == unlink || ${1:-} == batch ]]; then
    previous=selective
    if [[ $1 == unlink ]]; then previous=unlocked; fi
    if [[ $1 == batch ]]; then previous=unlink; fi
    # Each of the three libraries runs twice in each position.
    case $n in
      1) arms=(baseline "$previous" "$1") ;;
      2) arms=("$1" "$previous" baseline) ;;
      3) arms=("$previous" "$1" baseline) ;;
      4) arms=(baseline "$1" "$previous") ;;
      5) arms=("$1" baseline "$previous") ;;
      6) arms=("$previous" baseline "$1") ;;
    esac
  elif [[ ${1:-} == unlocked ]]; then
    arms=(baseline unlocked)
    if ((n % 2 == 0)); then arms=(unlocked baseline); fi
  fi
  order=normal
  if ((n % 4 == 2 || n % 4 == 3)); then order=reverse; fi
  for arm in "${arms[@]}"; do
    log="$out/$arm-$n.log"
    bash "${DISPATCH_RUNNER:-experiments/buffer/run-lyrical.sh}" --stripped \
      bash "$e/check-pending.sh" "$arm" scale "$order" "$shape" > "$log" 2>&1 ||
      { tail -10 "$log"; exit 1; }
    [[ $(grep -c '^scale,' "$log") == "$expected" ]]
    echo "$arm $n $order"
  done
done
