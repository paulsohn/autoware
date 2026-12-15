set -eu
source build/early/generic/full-990eb5c/host.sh
d=$g/road-wake-990eb5c
python3 "$d/profile.py"
for spec;do
 IFS=: read -r version tag mode <<< "$spec"
 export BENCH_VERSION=$version BENCH_MODE=$mode
 p=$d/road/cpp-coarse-$tag
 test ! -e "$p"
 test "$(df -Pm . |awk 'END{print $4}')" -gt 6000
 test "$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo)" -gt 5000
 echo "$(date -Iseconds) $spec"
 bash "$d/road.sh" "cpp-coarse-$tag"
 test -s "$p/threads.json"
 if [[ $version == probe ]];then test -s "$p/readers.csv";fi
 touch "$p.ok"
done
