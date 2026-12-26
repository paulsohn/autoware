# Shared crop inputs and in-place conversion

Use the [road benchmark prerequisites](../README.md#prerequisites). These patches are
specific to the frozen Autoware fixture at c798abf. They leave the actual
pilot libraries, driver and Autoware checkout untouched.

The pilot already shares the synchronizer input. Here each crop also
requests the Agnocast Buffer, keeps the owner through its final read,
and writes its result to an ordinary ROS message. The CPU control leaves
the crop subscription on CPU while keeping the same synchronizer view.
The test rejects a silent fallback. Applications that accept both kinds
of storage can branch on the owner returned by `try_share`.

Every arm transforms its own converted XYZIRC cloud in place. The
original received cloud stays read-only. This adapts the local Universe
change at `0e22a8a573` to the earlier XYZIRC-only code. The standalone
road replay uses one frame of reference, no motion compensation and no
individual synchronized outputs. It does not qualify those optional
transform paths or other point layouts.

## Repeat

Start in the pilot repository with a fresh directory name. The default
preparation stages the crop and transform changes automatically. The build
uses the same patched rcl, rclcpp and Release settings in each arm.

```bash
bash qualification/v3/road/prepare road-repeat-optimized
cd build/road-repeat-optimized
bash build
bash start-unit road run
tail -f road.log
```

After the final timestamp, stop tail and check the run.

```bash
cat smoke/completion.json
cat measure/completion.json
cat measure/failures.json
sha256sum --quiet -c inputs
python3 -B ../../qualification/v3/road/report.py . >rounds.csv
```

The primary comparison rotates all six orderings of Pilot 5, refactored
native and coupled native for each grid. The CPU-input control, Cyclone
DDS and Zenoh run in three alternating rounds per grid. Keep the original
120 frames, including startup, in each launch. Keep failure rows and use
only validated pairs from the same grid and round for timing ratios.

The `views` and `copies` columns describe the synchronizer. The
`crop_views` and `crop_copies` columns describe the crop subscription.
Native crop subscribers take native loans outside this instrumentation.
The process counters come from Linux process statistics between the go
signal and source completion. Minor faults include first touches of both
private and shared pages. They do not distinguish copies from mapping
costs. CPU ticks here cover the individual processes during playback.
The existing `cpu_s` field covers the whole launch.

## Exploratory screens

[Screen measurements](screens.csv) use zero-based block numbers. The
main qualification CSV uses one-based rounds. Screening steps ran in
separate directories under `build/road-profile` and are excluded from
qualification.

- `trace` enabled `SYNC_STAGE_TRACE` for the previous fixture. Here the
  CPU arm means the original CPU synchronizer control.
- `memory` compared default glibc allocation with
  `MALLOC_MMAP_THRESHOLD_=16777216` and `MALLOC_TRIM_THRESHOLD_=16777216`
  on the crop, synchronizer or both. Only those child processes inherited
  the overrides. The settings were diagnostic.
- `transform` used the in-place implementation for both native and ROS.
  One native run missed frame 107 in MCAP after complete live delivery.
  The screen stopped there. That timing is excluded.
- `crop` crossed CPU and shared input with ordinary and loaned output
  using the original copying transform. A loaned publisher call does
  not prove that its final byte vector transferred without a copy.
- `combined` disabled tracing and combined the shared crop input with
  the in-place transform. It included one allocator control pair and
  two default-allocator pairs per grid.

The qualification uses ordinary publishers, the default allocator and
no per-frame timing prints. Check the hashes and the actual storage
counts before attributing a result to this configuration.

## Check DDS receive pressure separately

After the timed run completes, repeat two reversed rounds on both grids
with an explicit 8 MiB Cyclone DDS socket receive size. This reuses the
verified binaries. The setting affects Cyclone DDS and the native clients'
downstream DDS processes. The pilot continues to use its own RMW.

```bash
bash ../../qualification/v3/road/optimized/udp-control . road-udp-repeat
cd ../road-udp-repeat
tail -f road.log
```

After the final timestamp, stop tail and export the separate results.

```bash
cat measure/completion.json
cat measure/failures.json
python3 -B ../../qualification/v3/road/report.py . --udp-control >udp.csv
```

Keep this sample separate even if it repairs an earlier failed delivery.
