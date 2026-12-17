#!/bin/bash
set -eo pipefail
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
here=experiments/rmw-agnocast/composition
out=$PWD/build/composition
mkdir -p "$out"
exec 9>"$out/lock"
flock -n 9
root=${LYRICAL_ROOT:-$(cat ../autoware-buffer-clean/build/agnocast-lyrical/universe-root)}
mkdir -p "$out/schemas"
for file in package_format3.xsd package_common.xsd; do
  cp "${SCHEMAS:-../autoware-buffer-clean/build/agnocast-lyrical}/$file" "$out/schemas/"
done
echo '<catalog xmlns="urn:oasis:names:tc:entity:xmlns:xml:catalog"><uri name="http://download.ros.org/schema/package_format3.xsd" uri="/schemas/package_format3.xsd"/></catalog>' > "$out/schemas/catalog.xml"
if [[ $1 == build ]]; then
  git archive 72a719315:src/core/agnocast/src agnocastlib agnocast_cie_config_msgs agnocast_cie_thread_configurator agnocast_components | tar -x -C "$out"
  patch -d "$out" -p2 < "$here/components.patch"
  git -C ../rmw_agnocast archive v0.1.0-pilot.2 src | tar -x -C "$out"
fi
available() { awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo; }
(( $(available) > 5000 ))
name=compose-$$
trap 'docker stop "$name" >/dev/null 2>&1 || true' INT TERM
docker run --rm --name "$name" --network none --memory 2700m --memory-swap 2700m --shm-size 1g --cpus 2 --device /dev/agnocast \
  -v "$root/usr:/usr:ro" -v "$root/opt/ros:/opt/ros:ro" -v "$root/etc/alternatives:/etc/alternatives:ro" -v "$root/etc/ld.so.cache:/etc/ld.so.cache:ro" \
  -v /opt/ros/jazzy/lib/libagnocast_heaphook.so:/hook/libagnocast_heaphook.so:ro \
  -v "$out/schemas:/schemas:ro" -v "$PWD:/repo:ro" -v "$out:/work" -w /work \
  --user "$(id -u):$(id -g)" --entrypoint bash local/autoware-migration:awf-buffer-lyrical-zenoh "/repo/$here/inside.sh" "$@" &
pid=$!
while kill -0 "$pid" 2>/dev/null; do
  m=$(available)
  echo "$m" >> "$out/memory"
  if ((m < 3000)); then docker stop "$name"; exit 75; fi
  sleep 2
done
wait "$pid"
