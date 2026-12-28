# Read-only callbacks in existing Autoware nodes

This experiment changes 49 registrations in 15 packages relative to
`b763134de64b33019eb978c07eb82ec4496263a5`. Declarations, three
synchronized ByteTrack arguments, two pairs of camera helpers and
a retained acceleration pointer account for additional edits.
Exclusive callbacks, polling, the YabLoc overlay and Pilot 5 are unchanged.

## What ran

The colcon fixture compiles the original and changed application sources
in separate build directories. It links to the existing Lyrical Pilot 5
graph overlay with Clang 21 Release (-O3). These are real node classes
and algorithms with a small custom build, not the full dependency graph
of each package. Six object conversion tests and the velocity statistics
test run via CTest with Cyclone DDS in each build.

The performance harness uses a single-threaded executor on CPU 4 with
deterministic fixtures. Each pair reverses order in successive rounds.
The following configurations use identical producer and sink code.

* Single uses rclcpp intra-process delivery to the affected node alone.
* Mixed adds a const observer and a unique consumer to the input topic.
  The consumer edits its own payload. The observer and the output checks
  must still see the original data.
* RMW disables intra-process communication while keeping the nodes in
  the same process. This is a dispatch control, not an inter-host test.

The Core detected-to-predicted objects converter receives 32 or 256
objects with nested classifications, shapes and twists. The fixture
checks headers, object count and selected fields on every output.
Generated UUIDs are nondeterministic. The Universe kinematic evaluator
receives increasing velocities and must report the correct running
minimum, maximum and mean. For both, publication timing ends on return
from publish. Total timing ends at entry to the output callback, before
validation. Preparation is excluded. Each block skips 30 warmups.

The Universe obstacle collision checker receives all four affected
inputs. A static map transform, straight trajectories and odometry are
synthetic. Cloud data comes from the first 120 recorded top scans in
the road fixture, in base_link, with a 16-byte stride and XYZ fields.
These inputs exercise the callback with real point data. They do not
represent an obstacle-only segmentation or a driving safety evaluation.
The harness checks known clear and collision cases before and after
replay. In a separate correctness pass it also waits for diagnostics
after each input. The timed pass sends scans back to back. Its second
timing ends after draining the executor and may include a timer tick.
It is **not** a per-frame collision-decision latency. A retained observer
handle checks whether the checker shares its input after dispatch.

## Reproduction in the prepared Pilot 6 lab

The runner expects the lab's env and image files, graph/base/ws/install,
graph/road-prefix, the extended Pilot 5 driver and the two source trees
at ~/workspace/autoware-rmw-transport and ~/workspace/autoware-const-inputs.
The original checkout must match the revision above. Use a fresh awconst
directory under ~/workspace/rmw-agnocast-p6/build/p6. The scan index
contains byte offsets and lengths for the top sensor in clouds.bin.

```bash
cd ~/workspace/rmw-agnocast-p6/build/p6
cp -r ~/workspace/autoware-const-inputs/experiments/const-inputs awconst
mkdir awconst/old awconst/const
bash awconst/run old build
bash awconst/run const build
bash awconst/paired pairs1
python3 awconst/report.py awconst/pairs1
ODOM_ONLY=1 bash awconst/paired odometry
python3 awconst/report.py awconst/odometry odometry
bash awconst/repeat
python3 awconst/report.py awconst/small small
bash awconst/verify
bash awconst/paired clouds cloud
python3 awconst/report.py awconst/clouds
REUSE=1 bash awconst/paired reuse cloud
python3 awconst/report.py awconst/reuse
```

To recheck source coverage, run awscan.py and awreview.py from
rmw-agnocast-p6/qualification/dispatch/runner at 4ab7e2b in each
checkout's src directory per the IMMUTABILITY.md instructions. From
the changed repository root pass the two full CSVs in baseline then
candidate order to `python3 experiments/const-inputs/check.py`.
## Assessment

The changed nodes gave the expected outputs in the exercised graphs.
Only six of the 49 application registrations ran here. The remaining
43 in 12 packages have source-level verification only. This build does
not include the GPU inference stacks, the message_filters visualizer
or the remaining planning and control packages. In particular, a
synchronizer's callback signature need not select the buffer policy
of its upstream ROS subscription.

The clearest benefit is sharing a retained cloud with another reader.
The object converter spends most of its time constructing the result.
For small odometry samples there is no stable evidence of a win.
This is an application migration experiment. It does not qualify a
middleware release or establish performance for a full vehicle graph.

### Object conversion and odometry

Times below are microseconds. Columns show the original and migrated
medians of six block statistics from [the first run](results/pairs1.csv).
The mixed graph has an extra read-only observer and an exclusive editor.

| Stack and mixed workload | Publish median | Output median | Output p95 |
|---|---:|---:|---:|
| Pilot 5, 32 objects | 8.16 → 6.98 | 992.24 → 990.91 | 1187.43 → 1005.40 |
| Pilot 5, 256 objects | 22.80 → 14.50 | 7936.12 → 7934.69 | 8042.92 → 8046.00 |
| Cyclone DDS, 32 objects | 2.58 → 1.57 | 991.59 → 990.82 | 1001.00 → 1006.21 |
| Cyclone DDS, 256 objects | 14.92 → 8.12 | 7935.87 → 7934.24 | 8042.88 → 8042.93 |
| Pilot 5, odometry | 6.43 → 6.65 | 18.27 → 18.59 | 113.29 → 110.59 |
| Cyclone DDS, odometry | 0.52 → 0.49 | 8.86 → 9.98 | 9.09 → 10.24 |

Treat tails with caution. In the single-reader Cyclone DDS run for 32
objects the median barely changed, but p95 went from 1004.52 to
1365.98 µs. The converter generates a fresh UUID for every object.
No causal attribution of these tail changes was attempted.

The [odometry-only repeat](results/odometry.csv) gave 8.92 → 8.85 µs
for mixed Cyclone DDS. Pilot 5 mixed medians ranged from 15.9 to 104.2
before and 15.6 to 105.0 after. Its repeat p95 was 109.12 → 108.84.
With intra-process disabled, Pilot 5 odometry medians stayed near 22 µs
but repeat p95 increased from 24.84 to 27.62. The output callback and
extra input callbacks can run in different orders. No timing statement
here assumes the output callback was always last.

Both builds printed the evaluator's existing metric-map initialization
warning at startup. Every checked velocity statistic was correct.
### Recorded top LiDAR into the obstacle collision checker

The cloud averaged 2.99 MB. With the original callback the observer's
handle had no second owner on any scan. With the migrated checker,
all 120 scans in every block still had another owner after draining
the executor. The exclusive consumer changed one byte in its input.
The observer always retained the original byte. These are local C++
ownership observations, not a count of transport copies.

| Stack and allocator | Publish median | Publish p95 | Drain median | Drain p95 |
|---|---:|---:|---:|---:|
| Pilot 5 default | 160.28 → 94.51 | 1808.88 → 949.36 | 517.43 → 207.91 | 2021.58 → 1114.85 |
| Cyclone DDS default | 118.32 → 56.76 | 1764.35 → 911.12 | 423.82 → 119.45 | 1930.16 → 1044.24 |
| Pilot 5 reuse | 142.37 → 89.24 | 188.99 → 107.08 | 252.98 → 199.16 | 301.56 → 217.04 |
| Cyclone DDS reuse | 104.05 → 51.86 | 149.14 → 66.43 | 165.37 → 113.12 | 212.72 → 127.80 |

[Default](results/clouds.csv) and [reuse](results/reuse.csv) timings
use six pairs each. Reuse sets MALLOC_MMAP_THRESHOLD_=16777216 and
MALLOC_TRIM_THRESHOLD_=-1 in the child. The gap shrinks with reuse.
These numbers compare input delivery with identical graph structure,
not collision algorithm speed or inter-process transport performance.

In the [diagnostic replay](results/verdicts.csv) the checker reported
collision on every unsegmented scan in both builds. This is weak
evidence for semantic equivalence by itself. The separate one-point
controls placed a point on the trajectory or 30 m to the side. Those
gave both expected outcomes before and after replay.

### Follow-up on the 32-object tail

A [dedicated repeat](results/small.csv) of the single-reader Cyclone DDS
case alternated 12 pairs with 1,200 measured conversions per block.
Median output latency was 994.17 → 994.34 µs and p95 was
1087.67 → 1087.49 µs. The earlier increase did not reproduce.
This repeat ran the small case in isolation with longer blocks.

The lab used driver srcversion EC5AE9753A89A370697274E and the
[recorded overlay files](results/overlay.sha256). These checks
identify the prepared inputs. They do not establish per-process
library identity for a release qualification.
