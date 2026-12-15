# A competing subscription in the crop callback group

Does descriptor polling on the crop input reduce end-to-end latency when the
executor also handles another active subscription? Use the same standalone
RMW, portable input loan, shared-view crop and three processes as in the
[parent experiment](../README.md). Keep the sink on direct polling of
`/output` in every run. Compare worker versus direct polling on `/input`.

## Reproduce

1. In a disposable checkout of `884036464`, apply the shared-view preprocessor
   changes described in the parent experiment. Then apply
   [competing-callback.diff](competing-callback.diff) from the repository root.
   The latter adds the trigger to the benchmark producer, its receiver to
   the crop, the original cloud timestamp to the sink CSV and a crop selector
   to the existing runner. Build the same `standalone_crop_case` target and
   set up its runfiles and environment as in the parent experiment.
2. Use the existing crop entrypoint, which selects CallbackIsolatedExecutor
   for rmw_agnocast. The two subscriptions use the crop node's default
   mutually exclusive callback group. In the quiet condition leave
   `BENCH_COMPETING_CALLBACK` unset. In the loaded condition set it to a
   unique absolute CSV output path shared by the processes. The producer
   sends a small sequence-tagged trigger immediately before stamping and
   publishing each cloud. The worker-backed trigger callback checks sequence,
   spins for 250 µs on a steady clock, and records its ROS-clock start and
   end times in memory. It writes the intervals after the 60th callback.
3. Run six blocks. In odd blocks run quiet worker, quiet direct, loaded
   worker, loaded direct. In even blocks reverse that order. Use fresh
   processes and output paths for every group. For example, from the root
   of the disposable checkout, with the output directory already created:

   ```bash
   base=bazel/tests/scoped_pointcloud_loans
   export RUNFILES_DIR="$(realpath "bazel-bin/$base/standalone_crop_case.runfiles")"
   export BENCH_CROP_VIEW=1 ROS_DISABLE_LOANED_MESSAGES=0 ROS_DISTRO=lyrical ROS_DOMAIN_ID=91
   BENCH_COMPETING_CALLBACK="$PWD/out/1-loaded-direct-callback.csv" \
     python3 "$base/run_case.py" out/1-loaded-direct.csv --direct-crop \
       --endpoint "$base/standalone_endpoint" \
       --crop ../autoware_pointcloud_preprocessor+/crop_box_filter_node \
       --params ../autoware_pointcloud_preprocessor+/config/crop_box_filter_node.param.yaml \
       --hook ../agnocast_heaphook+/libagnocast_heaphook.so
   ```

   Omit `--direct-crop` for a worker group. The runner fixes sink polling
   across all conditions. Check all 60 cloud payloads per group and all 60
   trigger intervals per loaded group. Drop cloud frames 0–9 only for timing.
   Pool the remaining 300 per condition for the median and nearest-rank p95.
   Compare modes within each block as a check on run-to-run variation.

## Results on native x86-64

Six fresh blocks verified all 1,440 clouds and all 720 sequence-tagged
triggers. The table reports end-to-end latency in µs from the cloud's
publication stamp to sink callback entry. The sink used direct polling in
both columns. Ratios divide direct by worker on the crop input.

| Crop workload | Worker median / p95 | Direct median / p95 | Median / p95 ratio |
| --- | ---: | ---: | ---: |
| Quiet | 543.8 / 995.3 | 492.5 / 913.0 | 0.906 / 0.917 |
| Competing callback | 781.4 / 1,155.4 | 734.2 / 1,214.7 | 0.940 / 1.051 |

| Block | Quiet median / p95 ratio | Competing median / p95 ratio |
| ---: | ---: | ---: |
| 1 | 0.999 / 0.722 | 0.906 / 0.877 |
| 2 | 0.947 / 0.875 | 0.980 / 0.961 |
| 3 | 0.882 / 0.853 | 0.913 / 1.067 |
| 4 | 0.764 / 0.810 | 0.778 / 0.823 |
| 5 | 0.730 / 1.077 | 1.128 / 4.556 |
| 6 | 0.852 / 0.691 | 1.026 / 1.169 |

The trigger callback lasted 250.8 µs at median and 251.7 µs at p95. Its
execution interval intersected the cloud stamp-to-sink interval in 297/300
steady-state worker frames and 296/300 direct frames. Adding this workload
raised pooled median latency by 237.7 µs with workers and 241.7 µs with
direct polling.

Direct polling lowered loaded median latency in four of six blocks and
lowered loaded p95 in three. Block 5 included a 60.6 ms direct frame whose
trigger callback itself began 59.8 ms after the cloud stamp. Two other
direct frames in that block exceeded 5 ms despite their trigger callbacks
finishing within 0.4 ms of the stamp. The measurements retain all three.
They locate delays relative to the callbacks but cannot attribute them to
scheduling or middleware. Keep topic selection opt-in. This comparison
tests the crop input with a fixed sink on standalone RMW. The historical
1.20× gate requires a matched native Agnocast control under the same load.

[Per-frame latencies and trigger intervals](frames.csv) include warmup
frames and signed trigger offsets relative to each cloud's stamp.

## Loaded standalone versus native Agnocast

The standalone direct-polling path passed the prespecified pooled gate for
this x86-64 workload. All 720 clouds passed sequence and payload checks,
and both crops processed all 360 triggers in order. Both metrics had to
be at most 1.20× native with complete delivery.

| Loaded crop | Median (µs) | p95 (µs) |
| --- | ---: | ---: |
| Native Agnocast | 741.5 | 1,139.4 |
| Standalone, direct input and sink | 817.0 | 1,096.9 |
| Standalone / native | 1.102× | 0.963× |

Five of six pairs met both limits individually. Median ratios in pair order
were 1.061, 1.115, 1.088, 1.048, 1.080 and 1.205. Corresponding p95 ratios
were 1.081, 0.924, 1.004, 0.958, 0.889 and 0.914. Trigger duration at median
was 250.8 µs native and 250.6 µs standalone. Its interval overlapped the
cloud stamp-to-sink interval for 300/300 steady-state native frames and
286/300 standalone frames. Timing includes all steady-state frames.

To repeat, prepare the loaded standalone fixture above at `49f0cb10e`.
In a separate checkout of the native control at `abf8bea29`, apply
[native-contention.diff](native-contention.diff) from its root. The native
fixture copies the preprocessor sources during Bazel repository evaluation.
The trigger uses the native wrapper publisher and subscription, in the same
default callback group as the native crop input. Both producers publish one
sequence-tagged trigger just before stamping each cloud.

Build and freeze both runfiles trees using the [native comparison
procedure](../../2026-12-14/matched-native/README.md#reproduce-the-two-workloads).
Set BENCH_COMPETING_CALLBACK to a fresh absolute output path for each group.
Use the native controller in agnocast mode with no polling overrides. For
standalone, use the loaded command above with --direct-crop. Alternate native
first in odd pairs and standalone first in even pairs. Use six pairs and a
fresh process group per arm. Review all 60 frames per group for delivery and
use frames 10–59 for pooled median and nearest-rank p95. The [matched frame
measurements](matched-native.csv) retain warmups and both trigger offsets so
the overlap and ratios can be recomputed.
