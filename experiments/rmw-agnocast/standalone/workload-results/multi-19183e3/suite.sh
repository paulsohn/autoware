set -eu
m=build/early/generic/multi-19183e3
(
 source build/early/generic/full-990eb5c/host.sh
 bash "$f/build-runtime.sh" bash "$m/build.sh" >"$m/rebuild.log" 2>&1
)
run_checked() {
  log="$m/$1.log"
  shift
  bash "$m/run.sh" "$@" >"$log" 2>&1 || { tail -30 "$log"; exit 1; }
  if grep -E 'ERROR|FATAL|runtime error|guard stop|^oom[^ ]* [1-9]' "$log";then exit 1;fi
  test "$(grep -c '^writer ' "$log")" = 4
  test "$(grep -c '^fast ' "$log")" = 4
  test "$(grep -c '^slow ' "$log")" = 4
  echo "$log passed"
}
for mode in shared separate;do
  run_checked "release-$mode" release "$mode" 1024 0
  run_checked "ub-$mode" ub "$mode" 1024 0
done
run_checked control control shared 32768 2
run_checked pressure release shared 32768 2
