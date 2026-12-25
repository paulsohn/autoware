# Pilot 5 overnight qualification

Run as the regular desktop user from the Pilot 5 repository. The laptop
already has the two prepared directories under `build/pilot5`. The optional
[prepare](prepare) script assembles them once on a fresh workspace using
the existing colcon installs, local Lyrical image, road data and KVM guest
from the Pilot 4 and Pilot 5 campaigns. It refuses to replace either tree.
It is specific to this laptop and does not build those prerequisites.

Keep the login session active, AC connected, display on, swap disabled
and at least 8 GiB available during timing. Leave the machine quiet.
The launchers use the user systemd manager, inhibit sleep and share an
exclusive lock. Neither requests sudo or changes the host driver.

## Start

For the comparison followed automatically by the eight-hour guest run,
use the following commands. Reserve about 10–11 hours including startup.
The guest starts only after every comparison block and final checks pass.

```bash
bash build/pilot5/stage9/launch check
bash build/pilot5/soak/launch check
bash build/pilot5/stage9/launch start soak
```

Omit the last argument to run only the benchmark. To run endurance alone,
use `bash build/pilot5/soak/launch start`. For a functional rehearsal use
`bash build/pilot5/stage9/launch rehearse soak`. This also shortens the
guest test to one minute. The services survive closing the terminal.

## Inspect

```bash
bash build/pilot5/stage9/launch status
bash build/pilot5/soak/launch status
```

Check the timestamps. Each launcher updates its own `latest` link when
it starts. The benchmark should report COMPLETE with 186 validated blocks.
Check the end of its console for the guest service submission. For endurance,
require a new `soak/start-*` directory with status `passed` and review its
`report`, host samples and native subscriber progress. A rehearsal directory
does not count. Check the user journal for early service startup failures.

Use the active launcher's `stop` command for a graceful stop. After checking
the logs, use `bash build/pilot5/stage9/launch resume soak` to retry an
incomplete campaign with the same inputs. The runner keeps the partial
block for diagnosis and replays all arms of that block. Rehearsing creates
a new latest link, so resume before another launch. Restart an interrupted
soak from the beginning.

## Interpret

Each timing block uses fresh processes and balanced ordering over six
rounds. The 50 Hz CIE publisher-loan comparison gets 18 additional paired
rounds. Check `validated.json` per block for counts, timing and resources.
The summary reports medians of per-round values and paired ratios. CPU
seconds and maximum child RSS describe a whole launch, including all
layouts in a grouped cloud run. They repeat across its reader rows.
Do not sum those rows. Check host pressure and temperature before drawing
performance conclusions. Validated MCAP payloads are removed after readback.

Pilot 4 and Pilot 5 use the same ROS probes. Native uses the split client
and its own builds of the probes. Native composition uses its own transport
in a shared process. Only ROS composition enables rclcpp intra-process
communication. Compare deployment stacks accordingly. The coupled 2.4.1
configuration requires another driver window and is excluded.

An invalid graph preserves its logs and recording, excludes the entire
matched block and allows the remaining blocks to run. Host guard failures
stop the campaign. Both paths leave the comparison incomplete and skip
automatic endurance. If the other comparisons are still useful, inspect
the failure before resuming. Report failed attempts alongside any repeat.
Use the standalone soak command if the guest is unaffected.

To check ordering, failure accounting and resume logic without running
ROS, use the following commands from the repository root.

```bash
cd qualification/pilot5/overnight/stage9
python3 -B -m unittest -v test_stage9
```

## Paired road replay and dynamic payloads

Use the existing Stage 9 inputs. The additional build consumes the split
native client headers staged under the experiment's native4/B workspace.
Run from this directory on the laptop. Launch each service separately
and wait for its console to finish before starting the next one.

```bash
bash build-edge
bash prepare-edge
bash prepare-payload-trace
bash run-edge compare
```

The comparison writes to `build/pilot5/paired-road/latest`. From the
repository root, read the console and produce the timing table.

```bash
cd build/pilot5/stage9
tail ../paired-road/latest/console
python3 -B ../../../qualification/pilot5/overnight/edge_report.py ../paired-road/latest
```

The table uses six pairs per case. Ratios and differences are medians
of per-round values. Require all six pairs before treating a comparison
as complete. Count shared frames including warmup. The payload timings
exclude the first ten frames. The delivery interval runs from immediately
before publish to callback entry. Total starts before borrowing and filling
the message. Neither interval includes subscriber verification.

The two road configurations use the same replay plan, C++ source and
handoff, sensor timeouts, crop bounds, grid and ROS consumers. The split
native client handles the LiDAR segment through synchronization, then
hands an independent CPU cloud to Cyclone DDS. Pilot 5 uses rmw_agnocast
throughout. The copy at handoff is intentional on both sides. The two
front ends can use different internal ownership and executors. Compare
time from first publication to readable cloud and completed copy separately
from whole-graph timings, which include input preparation and downstream
transport. These numbers cannot be pooled with the earlier Python-source
road runs.

For a separate diagnostic run, return to the overnight directory and
run `bash run-edge trace`. The trace uses the existing arrival library
and writes to `build/pilot5/paired-road/trace-latest`. Read the console
and times.csv. The publish ioctl may overlap receive, so its elapsed time
is not added to the delivery stages. The wait marker is a proxy and is
reported only when exactly one matching marker falls between receipt and
callback entry. Diagnostic timings must stay separate from the comparison.
