set -eu
source build/early/generic/final-19183e3/host.sh
vmstat -w 5 >"$f/monitor.log" &
pid=$!
trap 'kill "$pid"' EXIT
for task in paths batch detail series;do
 echo "$(date -Iseconds) $task"
 bash "$f/$task.sh" >"$f/$task.log" 2>&1 || { tail "$f/$task.log";exit 1; }
done
