# Buffer endpoint codec validation

Compare standalone 8dd5131 with early selection of generated CDR callbacks.
Build agnocast_buffer, agnocastlib and rmw_agnocast with colcon, Clang 21,
Release and BUILD_TESTING enabled on Lyrical. With the 2.4.1 driver and
packaged hook, IPC, 25 RMW cases and the Python long-topic probe passed.
Repeat buffer_roundtrip and buffer_c_typesupport ten times each with CTest
--repeat until-fail:10. All 20 passed, including codec lookup counts, retry
after a missing codec, and Python to C++ to typed and raw Python image delivery.

Use the Stage E paired three-LiDAR road replay with standalone CIE, the
original synchronizer, generic Buffer view, short wait and 285 groups.
Run road/check.py against each output and read the MCAP. Rows are in run
order. The c build selects codecs at construction and s is stock. Each
build used its own transport build from identical source in rounds 1 and 2.
In round 3 both loaded the stock libagnocast.so. Check loaded paths in the
driver and child processes. The local scratch directory was
build/early/generic/codec-adoption-8dd5131 in autoware-buffer-clean.

All values after the tracker count are medians in ms over all available
frames including startup. Join edge-sent.csv, edge-received.csv and
result.json by timestamp. Preparation includes file reads. Measure view,
copy and tracker from immediately before the first publish. Total starts
before preparation. The incomplete run includes only 284 tracker times.

| Run | Tracked | Prep | View | Copy | Tracker | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| c-coarse-1 | 285 | 2.90 | 5.00 | 5.23 | 25.90 | 28.80 |
| s-coarse-1 | 285 | 0.38 | 5.01 | 5.19 | 26.50 | 26.98 |
| s-fine-1 | 285 | 0.48 | 4.83 | 5.02 | 59.59 | 60.07 |
| c-fine-1 | 284 | 0.66 | 6.05 | 6.44 | 73.51 | 74.14 |
| s-coarse-2 | 285 | 1.65 | 4.90 | 5.13 | 24.77 | 27.24 |
| c-coarse-2 | 285 | 1.37 | 5.00 | 5.16 | 25.91 | 29.04 |
| c-fine-2 | 285 | 4.54 | 4.94 | 5.13 | 59.68 | 65.98 |
| s-fine-2 | 285 | 6.01 | 4.86 | 5.04 | 61.71 | 68.42 |
| s-coarse-3 | 285 | 5.51 | 4.91 | 5.07 | 26.72 | 32.95 |
| c-coarse-3 | 285 | 5.87 | 4.86 | 5.01 | 25.28 | 31.32 |
| c-fine-3 | 285 | 5.96 | 4.59 | 4.78 | 58.13 | 64.73 |
| s-fine-3 | 285 | 7.24 | 4.42 | 4.59 | 56.66 | 63.68 |

All 3,420 synchronized clouds arrived and passed MCAP checks. The first
candidate fine run failed downstream coverage at zero-based frame 261.
Two preceding cluster callbacks arrived over 240 ms after input preparation
started. The cluster input keeps one sample at roughly 100 ms intervals.
Backlog is plausible but the exact loss point is unknown. Both subsequent
candidate fine runs passed unchanged. In round 3 fine, total tracker p95
was 104.8 ms versus 85.2 ms stock. In round 2 it was 103.4 versus 103.5 ms.
These runs establish no consistent tracker speedup or tail guarantee.
Retain the optimization for the measured reduction in repeated dispatch
on the focused crop workload. Keep overloaded fine-grid delivery open.
