# Simultaneous CPU and shared-view Image delivery

Start with the [profile workspaces](../profile/README.md) and an idle
extended 3.0.0 host module. From the checkout root run the following.

```bash
q=qualification/v3/fanout
bash "$q/build"
bash "$q/run" smoke
```

Set SMOKE to the printed absolute smoke path. Keep the laptop quiet and
set RESULT to the directory printed by measure.

```bash
SMOKE="$SMOKE" bash "$q/run" measure
python3 "$q/report.py" fanout "$RESULT"
```

A loaned 4 MiB mono8 Image publisher runs at 10 Hz. Two separate C++
processes receive each message with standalone CIE. One uses default
subscription options, the other requests the Agnocast Buffer backend.
Both verify each byte, keep the preceding sample through the next callback
and recheck the last sample after the publisher exits. The first sample
teaches the writer its reservation size. After that the view must match
the original data address and the ordinary CPU subscription must differ.

Dual uses only those two subscribers. The Cyclone and Zenoh configurations
add a local MCAP recorder and an always-on manual export to /wire/image
with a second recorder on the network RMW. All processes in a launch
share one container, with loopback only. The local recorder uses the same
RMW and hook as the two readers. The network recorder runs without the
hook. Both recordings are decoded and checked independently for every
frame and byte before removing the generated MCAP files. Metadata and
logs remain. The report checks the export counts and overwrite counter.

Timing covers the two local callbacks, not remote delivery or storage
latency. The report uses the same intervals, ten warmups and paired
aggregation as the profile. CPU seconds are the gateway processes' own
statistics. Do not interpret these as total CPU for either network.
Each pair uses a homogeneous build. This does not test mixed local wire
versions, automatic discovery, a physical network or sustained 50 Hz.

Each recorder gets a 256 MiB cache via --max-cache-size. This covers
the serialized 60-frame burst (251,661,120 bytes) on one topic. Budget
for two buffers per recorder and disk space for both bags. The default
cache lost messages in an earlier run. A pass here says nothing about
storage throughput once a sustained stream exceeds that headroom.
