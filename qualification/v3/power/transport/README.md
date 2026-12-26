# Where does Path delivery time go?

Use the [native interval study](../native/README.md) through the matched
repeat. The control here is its **refactored native client** with bundled
Agnocast-only CIE. It and both ROS executors share the same transport
implementation. The ROS arms use the deferred read with standalone CIE
or one-worker EventsCBGExecutor. Keep the same 512-pose Path, two pinned
processes, automatic CPU policy, extended 3.0.0 driver and stock hook.

## Reproduce

Start at the v3 root with fresh power-transport, transport-smoke and
transport-measure output directories. The stage script copies the
qualified build and patches only the disposable copy. It selects the
publication and receive probes from the earlier latency study and the
winning poll and take probes from the placement study. It adds a time
at successful take completion. No alternate routing or borrowing rule
is enabled. Colcon runs sequentially with a 4 GiB container limit.

```bash
p=$PWD/qualification/v3/power
bash "$p/transport/stage"
bash "$p/native/run" smoke transport
bash "$p/native/run" measure transport
python3 "$p/transport/report.py" build/power-path >build/timeline.csv
python3 "$p/transport/owners.py" build/power-path >build/owners.csv
python3 "$p/transport/summary.py" build/timeline.csv build/owners.csv
```

The [results](results.csv) pair six launches per round. Each stack has
a plain and a traced run of the same executable. All three traced arms
load the same instrumented transport. The application checks every frame
including the retained predecessor. Traces are buffered in memory and
written at shutdown. The join requires the expected number of successful
sends, receives and takes in application order, and checks timestamp
ordering per frame.

The six orders balance position and immediate predecessor, then repeat
with inverted phase for twelve rounds. The repeating gaps are 35, 5, 5,
35 ms or their inverse. Use frames 8–55, with 24 observations per gap.
Each run records the median and mean for each available span in µs.
The delivery p95 is the second slowest in each group. The host runner
checks memory, power settings, display, driver, source and library inputs.
Use the plain arms for relative performance and the traced arms to
localize differences. Even a small probe can change code layout or
which thread wins acquisition.

## Read the timeline

| Consecutive span | Start | End |
| --- | --- | --- |
| before_ipc | Application calls publish | Enter the common IPC publish call |
| wake | IPC publish entry | Winning receiver returns from epoll, poll or ppoll |
| setup | Winning poll return | Enter receive_and_map |
| receive | Enter receive_and_map | Return with the shared sample mapped |
| after_map | Mapping complete | Enter application callback |

Only these five spans partition delivery. The report checks the sum on
every frame. Arithmetic means of the same observations add exactly before
rounding. Individual median and p95 columns do not. The wake span includes
publication work and scheduling. The IPC call duration overlaps it.
Neither interval measures pure kernel execution. Preparation ends before
delivery starts.

For ROS, after_map comprises mapping completion to the queue timestamp,
queue to successful take entry, the take itself and callback dispatch.
The last span includes the end of the RMW wrapper, rcl and rclcpp. CIE
splits queue-to-take at the return from rmw_wait. The events executor
does not use this wait path. Blank cells denote unavailable timestamps.

The [winner counts](owners.csv) separate CIE admissions by the independent
worker or the waiting executor. Compare owner medians only within launches
with at least four of each in that gap. This is a descriptive comparison.
Whichever thread runs first is already selected by the scheduler.

## Check the effect of the probes

Repeat with the same traced client and transport, using the unchanged
adopted RMW library on both sides of the ROS comparison. This drops the
poll, admission, wait-return and take instrumentation in the RMW. The
[light series](light.csv) combines wake and setup into to_receive for
the cross-stack comparison. Native epoll timestamps remain available.
The original full trace was run before adding this option.

```bash
bash "$p/native/run" smoke light
bash "$p/native/run" measure light
python3 "$p/transport/report.py" build/power-path light >build/light.csv
python3 "$p/transport/summary.py" build/light.csv
```

All ROS runs also report three spans from application timestamps and
ordinary MessageInfo. These span publish entry to the source timestamp,
source to queue admission and queue to callback entry. The source
timestamp is set inside Writer::send before IPC publication. Queue
admission is timestamped inside SampleQueue::admit. These spans allow
a check on how the probes affected the timing of each ROS path.
