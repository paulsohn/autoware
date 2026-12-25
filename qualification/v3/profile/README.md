# Attribution on the 3.0.0 transport

Start with the trial and paired-split workspaces from the [campaign](../README.md).
Use separate copies so colcon can reuse its cache at /ws. The local build
wrapper mounts the Lyrical root, caps the container at 4 GiB without swap,
monitors host memory and runs /compile. Keep the extended module idle.
Run the following from the checkout root. Use fresh output directories.

```bash
q=qualification/v3/profile
bash "$q/build" packed early cached-layout
bash "$q/probe"
bash "$q/run" smoke
```

Set SMOKE to the absolute directory printed by the last command. Reserve a
quiet host, then set RESULT to the absolute directory printed by measure.

```bash
SMOKE="$SMOKE" bash "$q/run" measure
python3 "$q/report.py" "$RESULT" >profile.csv
```

Each code variant is built separately on ca1903f. The patches come from
experiment/p5-image at cc2dff9. Packed takes the endpoint, message codec
and Buffer test changes only. It preserves the new reader error handling.
The other patches come from qualification/image/cached-layout.patch and
qualification/image/focus/wake/early.patch in that experiment.

* Native is the split client with bundled CIE.
* Base uses the qualified RMW with standalone CIE.
* Direct uses the same binary with AGNOCAST_RMW_POLL_TOPIC=/payload_0.
  This diagnostic skips independent worker admission for that subscription.
* Early checks readiness before draining a competing waiter's signal.
* Cached-layout resolves Buffer field locations once, keeping CDR metadata.
* Packed encodes eligible metadata directly. It uses a private buffer_v3
  route. Run both ends on the same variant. It retains the normal CDR
  fallback and the distinction between private bytes and shared views.

The probe changes only the diagnostic application. It takes system clock
timestamps to match RMW message info and checks their order. Use a stable
clock. Native keeps the original callback signature. The ROS callback now
accepts MessageInfo. Treat these as diagnostic comparisons, separate from
the unmodified callback campaign.

| Interval | Start | End |
|---|---|---|
| Prepare | Before publisher loan | Before calling publish |
| Publish | Before calling publish | Writer timestamp inside send |
| Admission | Writer timestamp | Queue insertion timestamp |
| Dispatch | Queue insertion timestamp | Callback entry |
| Delivery | Before calling publish | Callback entry |
| Total | Before publisher loan | Callback entry |

Admission includes transport, scheduling and reader work. Dispatch includes
take, possible materialization, executor and callback dispatch. Neither is
a pure scheduler measurement. Earlier verification of a retained sample
runs after callback entry. For native, only prepare, delivery and total are
defined. Reported p95 is the 48th ordered value of 50 after ten warmups.
Each summary uses medians of four launch statistics and ratios paired by
round. Do not add independently calculated percentiles. The Image view is
compared with native Image at the same frequency. PathEmpty preserves the
512 poses and leaves all per-pose frame IDs empty. Path uses 80 characters
per pose. Both use a separate publisher and subscriber.

## Direct selector correction

The archived results.csv from f1c80a6 used /payload_1 for direct while
the actual single hop uses /payload_0. Those rows are now labeled
unselected-control. Their timings do not measure direct acquisition.
The other arms did not use that environment variable. The measurement
script now uses /payload_0.

Run `bash qualification/v3/profile/direct` from the checkout root to
repeat only the relevant pairs. This creates an isolated probe from
profile-probe, validates the actual reader state after spin using the
C++ symbol in this exact RMW build and compares both modes on identical
workloads. A missing symbol or unexpected state fails the run. This is
a diagnostic check for this build, not a public API. Summarize the
directory printed by the measurement step using
`python3 qualification/v3/fanout/report.py direct "$RESULT"`.
