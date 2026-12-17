# Source from the Lyrical shell before any pilot workload. Hold a device
# descriptor so the module cannot be unloaded between the check and the run.
exec {pilot_device}<>/dev/agnocast || exit 1
pilot_prefix=/work/${1:?missing audit overlay}/install/rmw_agnocast/lib
pilot_report=$(RMW_IMPLEMENTATION=rmw_agnocast LD_PRELOAD=/hook/libagnocast_heaphook.so \
  LD_LIBRARY_PATH="$pilot_prefix:$LD_LIBRARY_PATH" \
  "$pilot_prefix/rmw_agnocast/check_runtime" --json --require-deferred-history) || {
  echo "$pilot_report" >&2
  echo 'Pilot audit blocked: strict runtime check failed.' >&2
  exit 1
}
echo "$pilot_report"
python3 - "$pilot_report" <<'PY' || exit 1
import json
import sys

report = json.loads(sys.argv[1])
expected = dict(driver="2.4.1+rmw.1", srcversion="D4B462B6C139F3CCA296C16",
                protocol="2.4.1", status="ready", deferred_history=True,
                device=True, hook_registered=True, rmw_selected=True)
for key, value in expected.items():
    if report.get(key) != value:
        sys.exit(f"Pilot audit blocked: expected {key}={value}, got {report.get(key)}")
PY
export PILOT_DEVICE_FD=$pilot_device
