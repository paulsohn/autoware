# Matched native and standalone Agnocast crop comparison

The acceptance run alternated six fresh groups per implementation on one host.
Standalone exceeds the 1.20× native reference on both end-to-end latency measures.

| Uninstrumented pipeline | Median (ms) | p95 (ms) |
| --- | ---: | ---: |
| Native Agnocast | 0.399 | 0.658 |
| 1.20× native limit | 0.479 | 0.789 |
| Optimized standalone RMW | 0.649 | 0.902 |
| Standalone / native | 1.625× | 1.372× |

The standalone median was higher in all six pairs, by 0.186–0.352 ms.
All 720 frames passed the byte and ordering checks with zero drops.
[Uninstrumented frames](gate.csv) includes warmups. All duration columns are
nanoseconds.

## Reproduce the two workloads

Use separate checkouts at `abf8bea29` (Phase 9.23 native control) and
`7d99d9e47` (production standalone crop). On the same native Linux x86_64
host with the Agnocast 2.4.1 driver loaded, build each fixture and save a
dereferenced copy of its entire runfiles directory before switching configurations.

| Checkout | Bazel target | Configs in addition to runtime, expensive and linux-x86_64 |
| --- | --- | --- |
| Native | `//bazel/tests/scoped_pointcloud_loans:benchmark` | `scoped-loans` |
| Standalone | `//bazel/tests/scoped_pointcloud_loans:standalone_crop_case` | `standalone-rmw` |

Both arms use Bazel fastbuild, the same AMD Ryzen 9 8940HX, domain 91, 10 Hz
publisher, 32,768-point synthetic input, crop parameters and three-process
topology. Use each fixture's own executables, heap hook and indexed libraries.
The native fixture uses the native wrapper, native executors and shared CPU
vector adapter. Standalone uses the migrated executor/RMW, CPU crop input and
shared-buffer sink. This is a product-path comparison.

Use each checkout's `bazel/tests/scoped_pointcloud_loans/run_case.py` for one
group at a time, with the arguments declared in that checkout's BUILD target.
For the earlier controller select mode `agnocast`. Set `RUNFILES_DIR` to the
matching frozen tree. Run native first in odd pairs, standalone first in even
pairs. Start a fresh controller for each group and collect a fresh CSV. Keep
all 60 frames for correctness; pool frames 10–59 of each group for the median
and nearest-rank p95 (285th sorted sample out of 300 per arm).

## Where the extra time appears

In a separate six-pair run, timestamp entry to `faster_input_indices_callback`
and the instant before `pub_output_->publish` in both crop implementations.
Use the same system clock as the publisher and sink. Store timestamps in memory
and write the 60 records after the final publish. Join by frame order; all 720
frames again passed. The three intervals sum to end-to-end time for each frame.

| Interval | Native median (ms) | Standalone median (ms) | Standalone − native mean (ms) |
| --- | ---: | ---: | ---: |
| Publisher stamp to crop callback entry | 0.043 | 0.220 | +0.194 |
| Crop callback entry to output publication call | 0.318 | 0.291 | −0.039 |
| Output publication call to sink callback entry | 0.041 | 0.137 | +0.110 |
| End to end | 0.401 | 0.663 | +0.265 |

Both delivery intervals were slower in all six pairs. The mean differences add
across intervals; the independently calculated medians need not add. The input
interval includes work in both processes. The output interval begins before
the writer has handed the message to middleware.

To repeat, apply the [timing change](timing.diff) to a disposable copy of each
revision's preprocessor. For standalone, select the disposable module with
`--override_module=autoware_pointcloud_preprocessor=/absolute/path/to/copy`.
Rebuild `//bazel/tests/scoped_pointcloud_loans:crop_component` for native and
`@autoware_pointcloud_preprocessor//:pointcloud_preprocessor_filter_base_shared`
for standalone. Select the instrumented library ahead of the matching frozen
runfiles library directory in the child environment. Set `CROP_TIMING_CSV`
to a unique absolute filename per group. Subtract consecutive timestamps
(publisher stamp, crop entry, pre-publish, sink entry) for each verified frame.
[Per-frame interval measurements](segments.csv).

## Inside standalone input delivery

Repeat six standalone groups with the [RCL timing probe](input_rcl.c) in the
publisher and filter processes. All 360 frames passed. Of the 300 steady-state
samples, the 0.231 ms median input interval broke down as follows.

| Interval | Median (ms) | Mean (ms) |
| --- | ---: | ---: |
| Publisher stamp to rcl_publish entry | 0.002 | 0.003 |
| Inside rcl_publish | 0.094 | 0.104 |
| Publish return to crop's successful rcl_take entry | 0.057 | 0.066 |
| Inside rcl_take | 0.071 | 0.079 |
| Take return to crop callback entry | 0.003 | 0.006 |

The largest measured part of this input path is the publish call. A candidate
for a narrower measurement is `Writer::publish_bytes`, which materializes
Buffer payloads with `field->to_vector()` in the publisher pool. The RCL timer
covers the whole call, so the share attributable to that copy is still unknown.
The interval between the RCL calls can include notification, scheduling and
executor work. Publish and take can overlap in principle; no overlap occurred
in the 300 steady-state samples here.

To repeat on Linux, compile the probe as a shared object with the installed
Lyrical C headers (including the package-specific include directories),
`gcc -std=gnu11 -O2 -fPIC -shared input_rcl.c -ldl -o input_rcl.so`.
Append its absolute path after the heap hook in the controller's child
`LD_PRELOAD`. Use the timed crop library and a unique `INPUT_TRACE` filename
prefix per group. The probe records successful calls on `/input`, saving
60 pairs of entry/return times in each role after its last call. Join the
two files to the 60 ordered, verified callback samples; check each take
returns by callback entry and all five signed intervals sum to the observed
input duration. [Per-frame RCL measurements](input.csv).

## Cost of copying the 512 KiB input into the writer pool

In six alternating pairs, run the standalone RCL and crop probes with either
the production RMW or a copy carrying four timestamps in `Writer::publish_bytes`.
Every group verified all 60 frames. Exclude the first ten per group as above.
The extra writer probe covers a single 524,288-byte Buffer. Each writer sample
fell within the corresponding publisher process's successful `rcl_publish`
call. [Frame-level timings in nanoseconds](writer.csv).

| Traced input publish interval | Median (µs) | p95 (µs) | Mean (µs) |
| --- | ---: | ---: | ---: |
| RCL entry to first writer timestamp | 39.65 | 71.91 | 44.20 |
| Loan, frame construction and metadata setup before payload loop | 7.16 | 13.47 | 7.79 |
| Materialize and insert the payload vector | 30.41 | 59.18 | 34.52 |
| Send the completed frame | 12.54 | 22.65 | 13.66 |
| Final writer timestamp to RCL return | 1.06 | 2.46 | 4.18 |
| Entire rcl_publish | 93.32 | 178.00 | 104.35 |

The payload loop includes destination allocation, copying and vector insertion.
It accounted for 33.1% of summed publish time and 4.6% of summed end-to-end
time in the 300 steady-state traced frames. Per-group copy medians ranged from
26.18 to 39.04 µs. The production RMW control had a 98.52 µs publish median and
661.15 µs end-to-end median, compared with 93.32 and 698.27 µs with writer
timestamps. These between-run differences limit precision. The timed operation
alone is small relative to the earlier 170 µs median reduction needed to meet
the native reference. The largest publish interval precedes the first writer
timestamp. On this path `rmw_publish` prepares message metadata and serializes
it before calling the writer; their individual contributions remain unmeasured.

To repeat, copy the standalone RMW module to a temporary directory and apply
[the timing diff](writer-timing.diff) there with `patch -p1`. Build
`@rmw_agnocast_standalone//:rmw_agnocast` using the standalone fixture configs,
`--override_module=rmw_agnocast_standalone=/absolute/path/to/copy` and
`--sandbox_add_mount_pair=/absolute/path/to/copy`. Make a second frozen
standalone runfiles tree and replace only its `_main/lib/librmw_agnocast.so`
(use a fresh inode if the trees share hard links). Repeat the RCL timing run,
alternating these two trees and setting `CROP_WRITER_TRACE` to a fresh absolute
filename for each group. Check the publisher's mapped RMW against the selected
file. Join the 60 chronological timestamp rows by frame and verify that the five
intervals sum to the RCL call duration on every traced frame.

The [metadata and codec experiment](metadata.md) separates metadata construction
from CDR serialization and tests selecting the input writer's generated type
support at construction.

The [reader experiment](reader.md) measures decoder lookup and CPU payload
assignment during input take, then checks reader-only and combined input-edge
type-support selection against fresh native controls.

The [two-edge ownership experiment](ownership.md) isolates the output codec,
shared crop input, writer payload transfer and receiver polling. The
transfer-plus-poll prototype met the pooled native-relative target in a
four-round comparison and a separate six-pair confirmation.
