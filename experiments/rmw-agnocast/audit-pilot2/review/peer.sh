#!/bin/bash
set -eo pipefail
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
base=experiments/rmw-agnocast/audit-pilot2/review
out=$(mktemp -d build/composition/islands.XXXXX)
echo "$out"
root=$(cat ../autoware-buffer-clean/build/agnocast-lyrical/universe-root)
cat >"$out/source.json" <<'JSON'
{"network_rmw":"rmw_cyclonedds_cpp","heaphook":"/hook/libagnocast_heaphook.so","dynamic_discovery":true,"discovery_namespace":"/audit","exports":[{"topic":"/audit/fixed","remap_to":"/fixed_wire","type":"std_msgs/msg/Int32","always_on":true}]}
JSON
cat >"$out/peer.json" <<'JSON'
{"network_rmw":"rmw_cyclonedds_cpp","heaphook":"/hook/libagnocast_heaphook.so","dynamic_discovery":true,"discovery_namespace":"/audit","imports":[{"topic":"/fixed_local","remap_from":"/fixed_wire","type":"std_msgs/msg/Int32"}]}
JSON
export CYCLONEDDS_URI='<CycloneDDS><Domain><General><Interfaces><NetworkInterface name="lo"/></Interfaces><AllowMulticast>false</AllowMulticast></General><Discovery><ParticipantIndex>auto</ParticipantIndex><Peers><Peer Address="127.0.0.1"/></Peers></Discovery></Domain></CycloneDDS>'
setup='source candidate/install/local_setup.bash
source disclosure/install/local_setup.bash
source /repo/experiments/rmw-agnocast/audit-pilot2/require-pilot.sh candidate
export LD_PRELOAD=/hook/libagnocast_heaphook.so RMW_IMPLEMENTATION=rmw_agnocast'
bash experiments/rmw-agnocast/composition/run.sh shell env ROS_DOMAIN_ID=89 "CYCLONEDDS_URI=$CYCLONEDDS_URI" bash -ec "$setup
readlink /proc/self/ns/ipc
export RMW_AGNOCAST_GATEWAY_CONFIG=/work/$(basename "$out")/source.json
exec timeout -k 3 70 python3 /repo/$base/size.py /work/$(basename "$out") native" >"$out/sender.log" 2>&1 &
runner=$!
for _ in {1..100}; do
  test -e "$out/ready0" && break
  sleep .1
done
test -e "$out/ready0" || { cat "$out/sender.log"; exit 1; }
docker run --rm --network "container:compose-$runner" --ipc=private --memory 900m --memory-swap 900m --shm-size 512m --cpus 1 --device /dev/agnocast \
  -v "$root/usr:/usr:ro" -v "$root/opt/ros:/opt/ros:ro" -v "$root/etc/alternatives:/etc/alternatives:ro" -v "$root/etc/ld.so.cache:/etc/ld.so.cache:ro" \
  -v /opt/ros/jazzy/lib/libagnocast_heaphook.so:/hook/libagnocast_heaphook.so:ro \
  -v "$PWD:/repo:ro" -v "$PWD/build/composition:/work" -w /work --user "$(id -u):$(id -g)" \
  -e CYCLONEDDS_URI -e ROS_DOMAIN_ID=89 --entrypoint bash local/autoware-migration:awf-buffer-lyrical-zenoh \
  /repo/experiments/rmw-agnocast/composition/inside.sh shell bash -ec "$setup
export RMW_AGNOCAST_GATEWAY_CONFIG=/work/$(basename "$out")/peer.json
exec timeout -k 3 65 python3 /repo/$base/peer.py /work/$(basename "$out")" >"$out/peer.log" 2>&1 || { touch "$out/stop"; tail -14 "$out/peer.log"; exit 1; }
wait "$runner"
grep -E 'ipc:|Dynamic discovery|^peer |^\{"driver"' "$out/"*.log
