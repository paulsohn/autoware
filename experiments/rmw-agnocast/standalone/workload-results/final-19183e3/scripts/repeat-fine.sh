set -eu
source build/early/generic/final-19183e3/host.sh
vmstat -w 5 >"$f/repeat.vmstat" &
pid=$!
trap 'kill "$pid"' EXIT
for tag in cyclone-fine-3 cpp-fine-3 native-fine-3 zenoh-fine-3; do
 bash "$f/queue.sh" "$tag" || echo "check failed $tag"
done
