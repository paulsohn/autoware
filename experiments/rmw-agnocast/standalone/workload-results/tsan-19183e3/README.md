# ThreadSanitizer and Agnocast pool placement

2026-12-16. Follow-up to the [recovery tests](../recovery-19183e3/README.md)
on the same Lyrical Docker fixture and standalone 19183e39f source.
No change to host randomization, driver parameters or production code.

## What prevents a whole-process check

1. [A utility with libtsan alone](map.txt) started 3 times in 30 launches.
   The other starts failed the runtime's address layout check before main.
   The successful process mapped the interval [2 TiB, 16 TiB) without
   access permissions. These launch counts apply to this particular binary.
2. The loaded driver starts allocating 16 GiB pools at 4 TiB. A private,
   anonymous PROT_NONE probe with MAP_FIXED_NOREPLACE for that first slot
   [succeeded without TSan](control.txt) and [returned EPERM under TSan](confirm.txt).
   This checks placement only. Agnocast itself maps shared files. The
   driver validates message pointers against its assigned range in
   agnocast_ioctl.c, so relocating only the user mapping would break IPC.
3. [The combined preload](combined.txt) hit five layout failures followed by
   an eight-second timeout before any probe result. The timeout's immediate
   cause remains unknown. The placement conflict is independently verified.
   Retrying startup alone cannot make the first pool usable.

## Partial race detection

GCC 15 instrumented the middleware and test in a separate colcon Release
build. The executable is non-PIE. The driver and heap hook were omitted.
The test constructs the internal context directly and calls the original
guard, wait set, wait and shutdown functions. Four threads each wait on a
separate guard, then block again for shutdown. Half of the rounds trigger
only after every waiter registers. All rounds wait for all four threads to
register again before shutdown. The final run completed 250 contexts,
1,000 guard triggers and 2,000 waits without a TSan report. The launcher
retries only the explicit startup layout error and stops on any other result.

This leaves heap allocation, reader workers, transport, endpoint destruction
and full ROS initialization outside race detection. The prior release and
UBSan tests still cover their observed functional behavior. A dedicated
test machine or VM could use a smaller driver pool count and a base inside
a verified TSan application range. Allocator interception and combined
startup would still need independent checks.

## Repeat from the prepared autoware-buffer-clean fixture

Use the sibling checkouts and release probe from the recovery test.
The scripts assume the original driver settings and stock 2.4.1 hook.

```bash
x=build/early/generic/tsan-19183e3
d=../autoware-rmw-transport/experiments/rmw-agnocast/standalone/workload-results/tsan-19183e3
mkdir -m775 "$x"
cp "$d"/*.sh "$d"/control.py "$x/"
cp -r ../rmw_agnocast/src/rmw_agnocast "$x/"
cp "$d/wait_race.cpp" "$x/rmw_agnocast/"
cat "$d/targets.cmake" >> "$x/rmw_agnocast/CMakeLists.txt"
bash "$x/map.sh"
bash "$x/control.sh"
bash "$x/build.sh"
bash "$x/run.sh"
bash "$x/combined.sh"
```

The last command is a diagnostic with expected failure. The original build
reported ignored return values and attributes. The [incremental build](rebuild.txt)
added the placement check to the test. The middleware source directory
matched the frozen checkout byte for byte.
