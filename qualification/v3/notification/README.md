# Deferred notification read qualification

Run this in the Lyrical qualification worktree after the
[dispatch experiment](../dispatch/README.md). Keep the integrated
routed-loan build and its contract result, the uninstrumented
`dispatch-wake` build and its contract result, and the guest inputs.
Use a fresh output directory for each build. No host driver switch or
quiet timing window is required.

## Compare the two wait implementations

From the repository root, build one probe with sequential Release
colcon, then run four disposable guests in the order shown.

```bash
q=$PWD/qualification/v3
bash "$q/notification/stage"
bash "$q/notification/run" base wake wake base
```

The first command that builds the probe also checks the installed
transport, rcl and rclcpp trees and the wait.cpp change against
[the measured patch](../dispatch/wake.patch). The original build used
a different comment describing the notification source. The script
allows that comment difference. Each arm mounts the same test binary
and its previously measured RMW library. Only use these copies for the
notification probe. For broader tests use the complete candidate build.

Each guest runs the fixture in three fresh processes, first on four
virtual CPUs, then restricted to one, then on four again. The VM checks
the module identity, hook, library hashes and pool cleanup. Look for
three NOTIFICATION_PASS lines and VM_PASS in each guest console under
`build/notification-check-{base,wake}/check-*`. Rerun with the second
command alone. A process deadline catches indefinite waits.

## What the probe checks

A single ordinary subscription lets the executor and the independent
worker both wait for a route. Use a distinct wait set per waiter. A
direct reader or two ordinary readers in the same wait would bypass the
candidate. The private context header supplies a registration barrier
so a trigger cannot arrive before a wait has registered.

A guard wakes the wait through its eventfd without making a transport
route readable. An observation with poll and a zero timeout checks the
token without consuming it. The baseline normally drains it immediately.
The candidate can leave it pending if the guard is ready. An immediate
wait and a two-reader wait must ignore the token. Reusing the same set
for another blocking single-reader wait must clear it and honor the new
timeout. The next publication must still arrive.

Two wait sets may report the same sample. Exactly one take can succeed.
In a second test each waiter takes immediately and retries on an empty
queue. The test publishes the second sample once the first was taken,
alternating immediate publication with waiting for the loser to register.
Each pair must finish without a third publication. An empty take between
readiness and consumption is legal when another consumer got there first.

The remaining cases cover unrelated guards, publication racing a timeout,
ordered bursts with a guard, descriptor destruction and shutdown with
two unbounded waits. Timeout races allow either winner and require one
successful take. The checks use ordinary Int32 messages in one process.
They measure correctness only.

## Candidate integration checks

Use the original candidate workspace for the peer-lifetime, pressure and
short gateway and native-client rehearsal. The following output names
must be unused. Run from the repository root with the same q as above.

```bash
cd build/dispatch-wake
source ./env
"$q/vm" wake-reliability reliability
"$q/vm" wake-pressure pressure
SOAK_SECONDS=60 "$q/vm" wake-soak soak
```

Check each status file for `passed`. The short rehearsal cannot establish
eight-hour endurance.
