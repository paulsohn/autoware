# Pilot 5 verification journal

## 2026-12-23 — Reference and design

Branch `rewrite/pilot5` starts at `v0.1.0-pilot.4`. The release added
documentation to the evaluated implementation `30b1aa2`. Reused its built
Lyrical workspace and CTest binaries for the reference. A private copy
of the matched Pilot 4 guest booted Linux 7.0.0-44-generic with four
vCPUs, 3 GiB, loopback networking and the released 2.4.1 hook. The host
driver was left untouched. This run measured correctness only.

The [inventory](contracts) is frozen independently from the candidate's
CTest registration. In a dedicated guest with the workspace mounted at
its build path and the matching driver already loaded, run from the
workspace root. Use the source ID recorded when building your module.

```bash
source /opt/ros/lyrical/setup.bash
source install/local_setup.bash
export EXPECTED_DRIVER_ID=A4F95CFDB5923B6F25E2BA4
export AGNOCAST_HOOK=/libagnocast_heaphook.so
export ROS_DOMAIN_ID=173
bash qualification/pilot5/check
```

The diagnostic reported ready, hook registered, deferred history enabled
and the selected RMW. All 31 named contracts passed without skips. The
guest exited cleanly. The wrapper also fails on missing cases, duplicate
names, failed cases and tests that CTest reports as skipped. Gateway and
endurance tests remain separate. See [the plan](../../PILOT5.md).

## Initialization options control

Added a direct check linked to the selected RMW. Built the unchanged
Pilot 4 implementation with the new probe using Clang 21, Release, one
colcon job and testing enabled against the frozen Lyrical overlay.
The [driverless command](../../src/rmw_agnocast/test/README.md#tests-without-a-driver)
passed without preload or device access. All three copy allocation
positions were exercised. This establishes a preservation test, not a
reproduction of a Pilot 4 defect.
