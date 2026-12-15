set -eu
source "$(dirname "$0")/env.sh"
unit=agnocast-guest-$$
export XDG_RUNTIME_DIR=/run/user/$(id -u)
mem(){ awk '/MemAvailable:/ {print int($2/1024)}' /proc/meminfo; }
minimum=$(mem)
test "$minimum" -gt 5500
systemd-run --user --scope --quiet --collect --unit="$unit" -p MemoryMax=5G -p MemorySwapMax=0 "$@" &
pid=$!
while kill -0 "$pid" 2>/dev/null; do
 n=$(mem)
 if ((n<minimum));then minimum=$n;fi
 if ((n<3200));then systemctl --user stop "$unit.scope";exit 75;fi
 sleep 1
done
echo "Minimum available $minimum MiB"
wait "$pid"
