set -eu
h=build/early/generic/retention-19183e3
run_case() {
  file="$h/$1.log"
  shift
  bash "$h/run.sh" "$@" >"$file" 2>&1 || { tail -18 "$file";exit 1; }
  if grep -E 'ERROR|FATAL|guard stop|runtime error|^oom[^ ]* [1-9]' "$file";then exit 1;fi
  for kind in fast slow writer;do test "$(grep -c "^$kind " "$file")" = 4;done
  echo "$file passed"
}
run_case phases release shared 16384 0
run_case control control shared 8192 0
run_case separate release separate 4096 0
