# What costs remain on the two PointCloud2 edges?

Selecting the generated C++ codec at both publishers and both subscribers
reduced end-to-end median latency. Letting the crop consume the shared input
directly reduced it further. The codec still encodes and decodes the changing
cloud metadata. The crop still constructs a distinct, filtered output cloud.

| Mode, in rotation index order | Median (ms) | p95 (ms) | Median / native | p95 / native |
| --- | ---: | ---: | ---: | ---: |
| Native Agnocast | 0.400 | 0.740 | 1.000 | 1.000 |
| Ordinary standalone RMW | 0.706 | 1.140 | 1.765 | 1.541 |
| Select input writer and reader codecs once | 0.636 | 0.841 | 1.591 | 1.137 |
| Select codecs on both edges | 0.604 | 0.838 | 1.510 | 1.133 |
| Also retain shared input in crop | 0.540 | 0.699 | 1.351 | 0.944 |
| Also poll both receiving routes directly | 0.537 | 0.769 | 1.344 | 1.040 |

All 2,160 frames passed. The shared-input variant met the pooled p95 target.
Its median exceeded the 1.20× limit in every round. Direct polling saved
3 µs at pooled median and increased p95 by 71 µs relative to the shared-input
variant on this host. [Per-frame latencies](both-edges.csv).

## Transferring an exclusively owned writer payload

Both writers normally call `to_vector()` to materialize payload bytes in the
publisher pool. In the probe the producer allocates the CPU Buffer’s vector
in that pool during its initial resize. At final publication it explicitly
offers exclusive ownership. The writer moves the vector into the BufferFrame,
checks that its data pointer stayed identical, then sends the frame through
the usual transport. The producer checks that the transfer actually happened
on return. The crop and sink each retain a reader-side owner for the lifetime
of their view. The filtered output still has its own storage and the wire
frame still contains serialized metadata.

These checks apply to one CPU Buffer per message, a fresh allocation, a
single synchronous publish on the same thread, and the fixture’s three
separate processes. Choosing a pool before the input header stamp changes
where allocation time is charged. The measurement describes delivery from
the populated cloud through the filter to the sink. It excludes input
generation. Whole-group child CPU and peak RSS include startup and shutdown.

| Four-round comparison | Median (ms) | p95 (ms) | Median / native | p95 / native |
| --- | ---: | ---: | ---: | ---: |
| Native Agnocast | 0.406 | 0.689 | 1.000 | 1.000 |
| Shared crop input and both-edge codec selection | 0.560 | 0.739 | 1.379 | 1.073 |
| Also transfer both writer payloads | 0.499 | 0.761 | 1.229 | 1.104 |
| Also poll the two receiving routes directly | 0.472 | 0.696 | 1.161 | 1.010 |

All 960 frames passed. With the same receiver workers, transferring the
payloads lowered the pooled median by 61 µs. That arm still exceeded the
native-relative median limit. Combining transfer and direct polling met
both pooled limits, with one of four individual rounds meeting both.
[Per-frame latencies](owned-writer.csv).

## Independent confirmation

Repeat only the transfer-plus-poll candidate and native, alternating which
runs first over six fresh pairs. All 720 frames verified. Native measured
0.403/0.685 ms pooled median/p95. The candidate measured 0.467/0.770 ms,
or **1.161×/1.124× native**. This repeats the pooled engineering gate result
on this host. Two of six individual pairs met both limits. The individual
median ratios ranged from 1.075 to 1.256 and p95 ratios from 0.850 to 1.300.
[Confirmation frames](owned-writer-confirmation.csv).

Median total child CPU over each 60-frame group was 0.796 s for the
candidate and 1.293 s for native. Median largest-child peak RSS was
186.7 MiB and 151.4 MiB respectively. RSS counts shared mappings and
measures the largest child, so it cannot establish total physical memory
consumption across the three processes. [Group resource measurements](ownership-resources.csv).

For this workload, reducing codec lookup and retaining shared reader payloads
was insufficient at median. The measured writer transfer plus direct receiver
polling supplies a concrete path to the pooled target. A production API would
need an explicit publisher loan or equivalent exclusive ownership contract,
including cancellation, failure and fallback to ordinary publication.
The fixture supplies that contract through private synchronous hooks. The
shipped `rmw_publish` accepts a const caller-owned message. Stealing its
vector would change the caller’s data. Multiple subscribers, other Buffer
backends, gateway serialization and general executor behavior require their
own qualification before changing defaults.

### Reproduce the comparison

1. Use standalone revision `cdd1c0982` and the frozen native revision
   `abf8bea29` from the [matched build procedure](README.md). Use the same
   x86-64 machine, kernel module and corresponding heap hook for each runtime.
   Keep separate, dereferenced runfiles trees. Paths in the diagnostic diffs
   are relative to the metarepository root.
2. Apply [the endpoint selection and shared input diff](both-edges.diff) to a
   disposable standalone checkout with `patch -p1`. Rebuild the standalone
   RMW and production filter component. Install the RMW, filter and filter-base
   shared libraries in the isolated standalone prefix. Check each child’s
   loaded RMW and each role’s component against the intended files in
   `/proc/<pid>/maps`.
3. Ordinary standalone sets none of the experiment switches. Input selection
   sets `CROP_CACHE_INPUT_CODEC=1` and `CROP_READER_CACHE=1`. Both-edge
   selection adds `BENCH_CACHE_OUTPUT=1`. Shared input also sets
   `BENCH_CROP_VIEW=1`; the crop fails if it cannot retain the incoming
   Buffer owner. The direct-poll variant also sets `AGNOCAST_RMW_POLL_TOPIC`
   separately in each receiving process, to `/input` in the crop and
   `/output` in the sink. The ordinary endpoint uses its existing worker.
4. For each group start sink and crop, allow two seconds for initialization,
   then start the publisher. Send 60 ordered 512 KiB input clouds at 10 Hz.
   The crop retains half the points. The sink checks output size, sequence
   and every retained point’s bytes. Require all 60 frames and normal fixture
   shutdown. Take the median and nearest-rank p95 of frames 10–59 pooled
   across each arm. Latency starts at the header stamp after input generation
   and ends at sink callback entry. Payload verification runs after that
   timestamp. Compute ratios using the native control in the same series.
5. For six arms indexed in the order shown in the first table, run
   `0 1 5 2 4 3`, adding one modulo six to every index on each subsequent
   round. For four arms use `0 1 3 2` and cyclic shifts modulo four.
   Complete builds before starting timing.

For the writer comparison, apply [the ownership probe](owned-writer.diff)
on top of the first diff. Rebuild the RMW, filter and
`//bazel/tests/scoped_pointcloud_loans:standalone_endpoint_component`.
Install all four libraries in the frozen standalone prefix. Set
`BENCH_DONATE=1` for the two transfer arms. The shared-input control uses
the same binaries with this switch absent. Keep the source cloud size, crop
ratio, RMW, reader ownership and correctness checks fixed. Replacing a
hard-linked file in a snapshot requires a new inode, so copy to a temporary
file and rename it over the destination.

### Receive-only check with the ordinary middleware

Use the frozen ordinary standalone prefix from the matched build. Replace only
the crop filter and filter-base libraries with the disposable probe builds.
Keep the ordinary publisher, sink and RMW. Run all six permutations of native,
CPU crop and shared-input crop. Clear all codec, polling and writer probe
switches in every child. Only the shared-input crop sets `BENCH_CROP_VIEW=1`.
It requires a retained Agnocast owner on every input. In both standalone arms,
check the mapped RMW and component libraries in each process. Use the same
warmup, byte checks and statistics as above.

| Pipeline | Median (ms) | p95 (ms) |
| --- | ---: | ---: |
| Native Agnocast | 0.407 | 0.711 |
| Standalone, CPU crop input | 0.674 | 1.030 |
| Standalone, shared crop input | 0.644 | 0.937 |

All 1,080 frames verified. Accepting shared input reduced pooled median
by 30.5 µs and p95 by 93.2 µs. The shared-input path measured 1.581× native
median and 1.319× native p95. This isolates the application’s receive-side
choice with the existing Buffer transport. [Frame records](receive-only.csv).

The [per-writer comparison](writer-edges.md) tests the input and crop output
publishers independently with the same shared readers.
