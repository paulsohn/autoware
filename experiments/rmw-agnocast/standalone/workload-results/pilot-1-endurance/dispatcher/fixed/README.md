# Dispatcher cache validation, 2026-12-16

Use standalone middleware 6bb27df and scoped rehearsal 4b3a265.
The package tree 6189136525275e890d98776e45440b6592d5d386 is identical
in the experiment and standalone workspaces. The tags still select
the original pilot. See the [original guest configuration](../../README.md).

## Functional checks

Build the RMW with tests on as in the standalone qualification guide.
Use the matching isolated overlay for each run. In the guest with the
hook path in AGNOCAST_HOOK, RMW_IMPLEMENTATION=rmw_agnocast, domain 87
and LD_PRELOAD unset, run from the standalone root.

```bash
LD_PRELOAD="$AGNOCAST_HOOK" install/rmw_agnocast/lib/rmw_agnocast/check_runtime --json --require-deferred-history
LD_PRELOAD="$AGNOCAST_HOOK" build/rmw_agnocast/test/dispatcher_check
ctest --test-dir build/rmw_agnocast_gateway --output-on-failure --no-tests=error
ctest --test-dir build/rmw_agnocast --output-on-failure --no-tests=error -j1
```

Run the same dispatcher_check binary against the baseline first. It lost
the geometry_msgs dispatcher at teardown. The fixed install passed five
times in separate processes. Four workers per process use C handles
for Point and Image across two ROS contexts. The build-tree suite passed
all 26 contracts. Both gateway tests passed. See [test output](contracts.txt).

## Independent controls

Use [inspect_churn.py](../../inspect_churn.py) from this directory with
each install in a fresh process. Check the actual mapped librmw_agnocast.so
in /proc/self/maps after rclpy.init(). The guest used separate install
prefixes, selected with AMENT_PREFIX_PATH and LD_LIBRARY_PATH, and
added a path assertion to the script. See [samples and hashes](pairs.txt).

```bash
LD_PRELOAD="$AGNOCAST_HOOK" python3 ../../inspect_churn.py --separate --interval .001 --count 10000
LD_PRELOAD="$AGNOCAST_HOOK" python3 ../../inspect_churn.py --interval .001 --count 10000
```

| Anonymous RSS growth, cycle 100 to 10,000 | Scoped group | Default group |
|---|---:|---:|
| Pilot.1 | 3,240 KiB | 9,168 KiB |
| Fixed | 36 KiB | 6,040 KiB |

Both default-group cases ended with 50,000 expired references on rclpy
10.0.11. Both scoped cases ended with zero. The cache retains one dispatcher
per resolved library path until RMW unload. No claim about workloads that
continually introduce new libraries follows from repeated same-type churn.

## Rehearsal

Run qualification/endurance.py for 900 seconds as described in the standalone
guide. Review [all events](fixed900.jsonl) with qualification/review.py and
--seconds 900. [Runtime hashes and mappings](runtime.txt) supplement the
driver identity in the first event. The run verified all 17,857 messages,
8,888 endpoint pair teardowns, 1,882 MCAP records in 15 windows, 15 exports,
30 peer replacements and 45 contract invocations. Churn anonymous RSS went
from 29,712 to 29,784 KiB across 90 samples. The original rehearsal used
a different callback group lifetime. Use the independent controls above
to separate the effects. Eight-hour endurance remains unverified.
