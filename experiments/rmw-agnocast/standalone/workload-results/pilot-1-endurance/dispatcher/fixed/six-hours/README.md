# Six-hour standalone endurance check

The laptop completed soak-20261217-015802 on 2026-12-17 from 01:58 to
07:58 JST in the [fixed pilot guest](../README.md). The embedded runner
and worker matched standalone 4b3a265 byte for byte. The installed and
build-tree RMW hashes and hook matched the rehearsal. The first event
identifies guest driver 2.4.1+rmw.1, source D4B462B6C139F3CCA296C16.
The console sampled one worker's library mappings, not every process.
This is endurance evidence for the scoped Python workload.

Follow qualification/README.md in that standalone checkout with duration
21600, a fresh output directory and the same guest environment. To check
the archived events from this directory use the standalone reviewer.

```bash
gzip -dc events.jsonl.gz > /tmp/soak-20261217-015802.jsonl
python3 ~/workspace/rmw_agnocast/qualification/review.py /tmp/soak-20261217-015802.jsonl --seconds 21600
gzip -dc available-mib.txt.gz | sort -n | head -1
```

All 428,960 messages drained in order. The worker completed 213,524 endpoint
pair cycles. All 360 rounds completed, including 720 peer replacements,
360 loopback exports, 1,080 contract invocations and 44,900 MCAP records
in selected windows. The guest powered down cleanly. Minimum available
host memory was 8,392 MiB.

The 2,147 samples were at most 10.44 seconds apart. Group samples by
elapsed hour and take the median of anon_kib for each worker.

| Worker | First sample KiB | Hour 1 | Hour 2 | Hour 3 | Hour 4 | Hour 5 | Hour 6 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Writer | 29652 | 29664 | 29664 | 29664 | 29664 | 29664 | 29664 |
| Reader | 29720 | 29736 | 29736 | 29736 | 29736 | 29736 | 29736 |
| Churn | 29708 | 29768 | 29772 | 29772 | 29772 | 29772 | 29772 |

All 1,073 samples during hours 4–6 showed identical RSS and anonymous
memory per worker. Median global shared memory usage increased by one
4 KiB page between hours 3 and 4 and held steady. Sampling does not
prove absence of leaks. The default rclpy group, continuous recording
and physical networks remain outside this result.
