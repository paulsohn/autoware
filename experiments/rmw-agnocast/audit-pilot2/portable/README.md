# Filling a loan through rclcpp

> **Evidence correction.** The original measurements below used the stock
> driver and are excluded from pilot qualification. Use the [matched pilot
> replay](../matched/README.md) for conclusions. Compatibility mode is reserved
> for explicit comparisons with native Agnocast.

This experiment replaces the [explicit Agnocast helper](../scoped/README.md)
with a publisher-side C++ extension. A caller uses the same source and
binary with each tested middleware.

```cpp
auto loan = pub->borrow_loaned_message();
loan.fill([&](auto & path) {
  path.poses.resize(count);
  populate_poses(path.poses);
});
pub->publish(std::move(loan));
```

The call is synchronous. Each callback has exclusive use of the loan.
Keep publication, handoff, unrelated allocations and asynchronous work
outside the callback. The callback may throw. A guard ends the allocation
scope on the thread that entered it. The application still owns the loan.
Ordinary `get()` is unchanged. Using `fill` requests an optimization
and does not guarantee zero-copy delivery.

## Experimental boundary

The [header change](client.patch) uses the allocation origin recorded
at borrow. A fallback allocation skips the hook. On Linux the
[adapter](loan_fill.hpp) tries to find an optional symbol in the already
loaded library containing the publisher's implementation identifier.
It caches one provider, retains the loader handle and checks identifier
identity before dispatch. Missing symbols, unsupported platforms or a
different provider use ordinary fill. The [provider](hook.cpp) checks
that the message belongs to the writer before entering allocation mode.
The [planned inspection](../scoped/planned.patch) still checks storage
at publication. This matters when a field is replaced after filling.

This is a test-only header overlay on a single executable, with no
change to the installed rclcpp package. The pilot symbol is outside the
ROS RMW API. Identifier storage location and library lifetime are poor
contracts for portable dispatch. A shipping design would need an agreed
optional RMW operation through rcl and the dispatcher, or an explicit
application adapter. The extension also redirects unrelated same-thread
allocations within the callback. Avoid long-running callbacks and review
pool pressure before deploying.

## Replay

Run the staged, scoped and planned procedures first. Use a free domain
89 and 90, the existing composition container and a fresh portable build
directory for a new source revision. From the experiment root run

```bash
bash experiments/rmw-agnocast/audit-pilot2/portable/build.sh
bash experiments/rmw-agnocast/composition/run.sh shell bash /repo/experiments/rmw-agnocast/audit-pilot2/portable/probe.sh
bash experiments/rmw-agnocast/composition/run.sh shell bash /repo/experiments/rmw-agnocast/audit-pilot2/portable/run.sh --time
```

Omit `--time` for the seven functional controls only. The client build
checks the compiler's header dependency and the linked libraries. The
probe checks mapped libraries in both processes. The controls include
a move, a rejected moved-from fill, exception propagation, reuse of
the loan and worker handoff. The reader validates sequence and content
and retains the preceding sample. The negative control called `missing`
uses the precomputed RMW without the experimental symbol.

All timed arms use the same 64-pose Path, CIE, and clock boundaries as
the [staged comparison](../README.md#quick-comparison-of-dynamic-publisher-loans).
The old and staged arms call fill with no extension provided. The direct
arm uses the previous helper binary and planned middleware. The portable
arm uses the new ROS-only binary and hook. This compares application
paths, not an isolated instruction cost. Four balanced launch orders
per frequency, ten warmups discarded from each 60-frame launch. Block
zero contains the worker controls only. Units in the summary are µs,
median/p95 for fill, publish call, publish-to-callback, and start-to-callback.

## Results on 2026-12-17

[Samples](samples.csv) and [paired results](summary.txt). Stock 2.4.1
compatibility mode, Lyrical Release, standalone CIE, two processes. Each
cell pools 200 warmed frames and reports median/p95 in µs.

| Writer | Publish 10 Hz | Publish 50 Hz | Start to callback 10 Hz | Start to callback 50 Hz |
|---|---:|---:|---:|---:|
| Original | 15.97/28.62 | 9.10/16.19 | 71.41/118.47 | 47.86/70.50 |
| Staged | 28.03/54.28 | 17.60/50.70 | 90.40/152.64 | 53.30/150.30 |
| Explicit helper | 20.10/34.06 | 12.01/28.41 | 80.45/126.29 | 45.46/91.35 |
| LoanedMessage::fill | 19.12/36.48 | 10.51/21.92 | 75.28/141.74 | 44.19/79.88 |

Against staging, the new call reduced median publish time in 8/8 paired
blocks and median start-to-callback time in 7/8. Against the explicit
helper it won 4/8 on start-to-callback. The apparent median advantage
over the original at 50 Hz was inconsistent. Tail latency still warrants
investigation. The 27 RMW contract tests passed before the header overlay.
These tests verify middleware regressions. Only the application probe
exercised the new header.

The seven functional cases each verified 60 deliveries. Worker fill shared
all three addresses. Replacing one middle string, ordinary get, a missing
hook or disabled loans all caused copies. Cyclone DDS and Zenoh used the
local allocator. The ROS-only executable ran without Agnocast libraries
or a heap hook under those two providers.

The [repeat](throw.csv) adds a throwing fill on the replacement worker,
then fills again and swaps in a string allocated outside the scope. If
allocation mode leaked, the replacement would also be shared. All 60
replacements copied as expected. To repeat the additional check, rebuild
the probe with the current prepare.py and run

```bash
bash experiments/rmw-agnocast/composition/run.sh shell env THROW_ON_WORKER=1 bash /repo/experiments/rmw-agnocast/audit-pilot2/portable/run.sh
```

Keep the API experimental. An unmodified application still uses get and
may need a deep copy. Do not infer performance on other dynamic layouts
or with a matched driver from this run.
