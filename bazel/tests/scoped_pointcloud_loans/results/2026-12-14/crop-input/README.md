# Crop input access and receive ownership

The three modes use one binary. The publisher, crop output writer, executors,
input distribution and output checks remain the same. Six rounds cover all six
orderings. All 1,080 frames passed the sink's byte and ordering checks, with
zero drops. For each group exclude frames 0–9, then pool 300 steady-state
samples per mode. The p95 is the 285th sorted sample.

| Crop input path | Median (ms) | p95 (ms) |
| --- | ---: | ---: |
| Stock CPU subscription, Buffer size and indexed reads in the loop | 0.902 | 1.142 |
| CPU subscription, fetch pointer and size once | 0.638 | 0.829 |
| Agnocast subscription, pin shared view and fetch pointer and size once | 0.599 | 0.810 |

Keeping CPU delivery and changing the loop reduced the pooled median by
0.263 ms (0.207–0.306 ms across paired rounds). Keeping the pointer loop
and accepting shared delivery reduced it a further 0.039 ms (0.005–0.074 ms).
Both median effects had the same sign in all six rounds. The shared view
had a higher p95 than the CPU pointer in one round. The first comparison
combines hoisting the size and avoiding repeated checked Buffer indexing.
The second includes the change in ownership and memory locality. Neither
comparison times an individual instruction or isolates the two writer copies.

## Reproduce

From the root at `995c89095`, on a native host with the Agnocast driver,
prepare the test copy and run the fixture. The filter logs its selected mode
at startup. In view mode every callback requires a successful `try_share`.
The shared owner remains live throughout the crop loop.

```bash
set -eu
work=$(mktemp -d)
cp -a src/universe/autoware_universe/sensing/autoware_pointcloud_preprocessor "$work/filter"
patch -p1 -d "$work/filter" < bazel/tests/scoped_pointcloud_loans/results/2026-12-14/crop-input/crop-input.diff
round=0
for order in 'stock cpu view' 'view cpu stock' 'cpu view stock' 'stock view cpu' 'view stock cpu' 'cpu stock view'; do
  round=$((round+1))
  mkdir "$work/round-$round"
  for mode in $order; do
    unset BENCH_CROP_VIEW BENCH_CROP_CPU_PTR
    case "$mode" in
      view) export BENCH_CROP_VIEW=1 ;;
      cpu) export BENCH_CROP_CPU_PTR=1 ;;
    esac
    bazel run --sandbox_add_mount_pair="$work/filter" \
      --override_module="autoware_pointcloud_preprocessor=$work/filter" \
      --config=runtime --config=linux-x86_64 --config=standalone-rmw --config=expensive \
      //bazel/tests/scoped_pointcloud_loans:standalone_crop_case -- "$work/round-$round/$mode.csv"
  done
done
```

[All frame timings](frames.csv) and [per-group resource records](resources.json).
