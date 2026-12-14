# Production crop filter CPU loop

This native x86_64 comparison used standalone rmw_agnocast on the AMD Ryzen
9 8940HX. The original component came from `16d7efdb6`. The optimized
component reads the input payload pointer and size once per cloud. Both
builds use the existing CPU subscription and the same publisher and executor.

| Production component | Verified frames | Steady-state median | Steady-state p95 |
| --- | ---: | ---: | ---: |
| Original | 360 | 0.930 ms | 1.199 ms |
| Optimized | 360 | 0.666 ms | 0.908 ms |

In six paired runs, the optimized library reduced median latency by
0.177–0.332 ms and p95 by 0.144–0.366 ms. All 720 frames passed the sink's
payload and ordering checks, with zero drops. The pooled median improvement
of 0.264 ms agrees with the 0.263 ms difference in the
[temporary CPU-input experiment](../crop-input/README.md).

## Reproduce

1. Build the [three-process fixture](../../../README.md) using the runtime,
   linux-x86_64, standalone-rmw and expensive profiles. Save a copy of
   `standalone_crop_case.runfiles/_main/lib/libautoware_pointcloud_preprocessor_filter.so`
   in an `original/` directory. Apply the CPU-loop change, rebuild with the
   same flags and save the new library in an `optimized/` directory.
2. Use the rebuilt fixture's runfiles and the same four arguments (endpoint,
   crop executable, parameters and heap hook) for every group. Use domain 91.
   In a temporary copy of `run_case.py`, prefix the selected library directory
   to the child `LD_LIBRARY_PATH`, ahead of the runfiles lib directory.
   Check the crop PID's `/proc/<pid>/maps` against that absolute library path
   each run. Both versions should use the same executable and all other DSOs.
3. Run six pairs with fresh processes and unique CSVs. Start with original
   then optimized, reversing order on even pairs. Assert 60 ordered verified
   frames per group. Exclude frames 0–9 of each group and pool the remaining
   300 observations per build. Use the ordinary median and 285th sorted
   observation for p95. The interval spans publisher stamp to sink callback
   entry, so it measures the effect on the pipeline.

[Raw frame times](frames.csv) and [per-group resources](resources.json).
