# Sequential wait and publisher validation experiments

Use the same host, automatic power policy, Lyrical root and pinned
application as the [transport study](../transport/README.md). Keep the
adopted-wake, dispatch-timing, power-client and power-path workspaces.
The runner requires the preceding light measurement to have passed.
All patches apply only in disposable copies of colcon workspaces.

## Two independent changes

* [Sequential wait](wait.patch) passes the three callables directly to
  the protected wait policy. The previous loop always returned, broke
  or threw in its first iteration. Rebuild, ownership handling, timeout
  accounting, the call to rcl_wait and error conversion remain. Public
  WaitSet signatures and the thread-safe policy stay unchanged. Because
  this is a header template, existing executables only benefit where
  the affected code was rebuilt. This experiment changes the shared
  executor library on the receiver.
* [Layout](layout.patch) folds offsets of inline nested messages into
  the plan compiled at publisher construction. When a sequence element
  requires just one scalar string check, it visits the string directly
  via the generated accessor. The plan still checks every live string
  and its reserved bytes, validates the enclosing pool, and rejects
  uninspectable storage. It caches no instance addresses. The experiment
  changes the publisher library only.
* [Publisher timestamps](cost.patch) record entry to loan completion,
  start of validation and validation completion. The existing
  [dispatch probes](../../dispatch/timing.patch) record ROS wait and
  take intervals. Timed variants have matching instrumentation on both
  sides of each comparison. Measure clean variants separately.

## Reproduce

From the v3 root use fresh build directories. All compilation is
sequential Clang 21 Release through colcon in a 4 GiB container.

```bash
q=$PWD/qualification/v3
p=$q/power/paths
bash "$p/stage" wait layout cost cost-layout wait-clean
bash "$p/fallback"
```

Run the contract checks in separate guests. The parentheses keep the
environment local to that invocation.

```bash
(cd build/path-layout; source ./env; "$q/vm" contracts rmw)
(cd build/path-wait-clean; source ./env; "$q/vm" contracts rmw)
bash "$p/run" smoke
bash "$p/run" measure
bash "$p/check-wait"
```

The smoke check also tests private strings moved into the first, middle
and final pose. Each must select the copy fallback. Every fourth frame
must immediately return to shared root and vector addresses. The
wait-set check builds a disposable copy of the Lyrical test with
std_msgs/Int64 replacing test_msgs/BasicTypes as the unused payload
type, then checks static and dynamic waits across repeated timeouts
and triggers on Cyclone DDS.

The timed runs use 512 poses and 80-byte labels, 60 publications per
launch, CPU 4 for publication and CPU 5 for the receiver. Use the same
alternating short and long intervals as the parent study. Rotate the
groups and reverse each pair every round. Both gap phases see both
launch orders. Measure frames 8–55. Zero-copy identity is required
for the Agnocast arms. The native client uses bundled CIE. The other
stacks use standalone CIE and one-worker EventsCBGExecutor. The events
executor bypasses the changed sequential wait path.

## Interpret the measurements

In the recorded run a concurrent filesystem search touched rounds 2–4.
Repeat these three complete rounds after the first run. The helper
uses the same launch body with only the round range and output folder
changed. Pass --repeat to substitute those rounds, preserving the other
five. On a fresh quiet host omit the replay command and --repeat.

```bash
bash "$p/repeat"
python3 "$p/report.py" build/power-path --repeat >build/paths.csv
python3 "$p/summary.py" build/paths.csv
```

The [results](results.csv) report microseconds and use the median and
nearest-rank p95 per launch and gap. Each comparison takes the median
of eight paired changes. These can differ from differences of column
medians. Negative changes favor the candidate. Use validation and sender
for the publisher, release and wait_take for executor dispatch, and
delivery for the end-to-end effect. Sender ends at the ROS source
timestamp inside Writer::send. Release starts after rcl filters the
returned wait set and ends when the C++ wait result is installed.
Wait_take spans return from rmw_wait to entry to the RMW take.

## Pair frames within one publisher and test both changes together

Run after the main measurement. These two checks use different controls.

```bash
bash "$p/alternate"
python3 "$p/paired.py" build/path-alternate >build/paired.csv
bash "$p/combined"
python3 "$p/report.py" build/power-path --combined >build/combined.csv
python3 "$p/compare.py" build/combined.csv build/power-path
```

[Within-publisher results](paired.csv) use one single-threaded writer
with both plans. Its test-only counter advances once per application
loan completion. Each frame has exactly one successful publication.
Select the original and candidate in ABBA order over blocks of four
publications, reversing the assignment every two launches per executor.
Pair the same position in two adjacent blocks, preserving the gap.
Report the median of the twelve paired differences per gap per launch,
then the median across twelve launches. This controls process startup
and uses the same receiver for both arms. A four-frame block can
influence the following block, so compare against independent launches
as well. The test-only selector must stay out of the middleware.

[Combined results](combined.csv) use separate processes for each arm,
with no internal trace points. Load the layout library on both ROS
endpoints and the wait library on the ROS receiver. Rotate the native,
CIE and EventsCBG groups and reverse the ROS pair every round.
Use twelve rounds and compare both ROS variants against the same native
client in each round. Ratios are medians of within-round ratios. The
events control still exercises the publisher change. Treat p95 as
exploratory given only 24 frames per gap and launch.
