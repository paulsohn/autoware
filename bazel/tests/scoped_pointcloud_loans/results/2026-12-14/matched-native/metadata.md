# PointCloud2 metadata publication

The C++ standalone input publisher separates the byte Buffer from the message
metadata. Each observed frame carried **197 bytes of serialized metadata** and
**524,288 bytes of separate payload**. The source used was `e1e5743c7`. These
diagnostic runs use the same machine, QoS, crop, RCL probes and warmup rule as
the [matched native comparison](README.md).

## Before the writer

Alternate the production library with a temporarily timed `rmw_publish` in
six pairs. All 720 frames passed. In the 300 steady-state traced frames, the
median publish call was 86.07 µs (108.41 µs in the control). The following
values are individual interval medians within the traced arm.

| Interval | Median (µs) |
| --- | ---: |
| RCL entry to first RMW timestamp | 1.13 |
| Set up serialization scratch and local variables | 0.53 |
| Construct temporary metadata message | 0.97 |
| Copy metadata fields and collect the Buffer reference | 4.63 |
| Serialize metadata | 30.82 |
| Publish the serialized metadata and separate payload | 46.25 |
| Writer return to RCL return | 1.21 |

Every traced row had one 512 KiB field. Each set of seven intervals sums
to its enclosing RCL duration. [Paired frame records](metadata.csv).

## Inside the serializer

In six further standalone groups (360 verified frames), the median
`rmw_serialize` duration was 33.83 µs. Resolving the generated Fast CDR
callbacks took 25.52 µs, computing the serialized size took 2.54 µs,
resizing the output took 0.56 µs, and encoding plus returning took 4.52 µs.
The remaining 0.69 µs was entry to the first codec timestamp. This lookup
selects the generated serializer for the message type; it runs before the
encoder visits the metadata. [Serializer frame records](codec.csv).

## Reproduction

Follow the [writer experiment procedure](README.md#cost-of-copying-the-512-kib-input-into-the-writer-pool)
using a fresh copy of the RMW module. Apply [metadata-timing.diff](metadata-timing.diff)
with `patch -p1`. Build the RMW target with the module override and switch only
its DSO in the frozen runfiles. Set `CROP_METADATA_TRACE` to a new absolute
CSV filename per group. Run native x86_64 standalone groups in alternating
control/traced pairs. Then apply [codec-timing.diff](codec-timing.diff) on top,
rebuild, and run six traced groups. Both probes store timestamps in memory
and write after the 60th successful input publication.

For each group check the mapped publisher RMW and all 60 consecutive
payload-verified frames. Join stamp, RCL and RMW rows in frame order. Check
that each RCL call contains its writer intervals, each serialization call
contains its codec intervals, and the byte counts match. Retain frames 10–59
of each group for the pooled median and nearest-rank p95.

## Select type support once on the input writer

Apply the [experimental input-writer selection](input-codec-selection.diff)
to the doubly instrumented module, rebuild and freeze the DSO. Run six pairs
using that same binary, setting `CROP_CACHE_INPUT_CODEC=1` in the cached
groups and unsetting it in the ordinary groups. The input writer resolves its
generated C++ type-support handle at construction. The existing serializer
receives that handle on subsequent publications. The crop's output writer,
readers and public serialization API use their ordinary paths.

| Standalone interval | Ordinary median (µs) | Cached median (µs) |
| --- | ---: | ---: |
| Resolve codec callbacks | 23.93 | 0.73 |
| Serialize metadata, including lookup | 31.69 | 8.65 |
| Input rcl_publish | 101.80 | 71.81 |
| Publisher stamp to crop entry | 236.74 | 214.83 |
| End to end | 655.40 | 659.46 |

The callback lookup, serialization and publish medians fell in all six pairs.
The diagnostic end-to-end medians varied in both directions. All 720 frames
passed. This switch is confined to the fixture's C++ Buffer input writer.
General adoption would need a writer-owned resolved handle with the correct
C/C++ selection, fallback and lifetime across supported publisher types.
[Selection comparison frames](codec-selection.csv).

## End-to-end check without timing probes

Apply only `input-codec-selection.diff` to a clean temporary RMW module and
rebuild. Use the original production crop and endpoints, with no RCL or
writer timing probes. Run the frozen native control, ordinary standalone
and cached standalone in all six permutations, one fresh 60-frame group per
mode in each permutation. For both standalone modes use the same DSO and
toggle only the input-writer environment switch. Check the mapped publisher
DSO, frame order, payload and shutdown. All 1,080 frames verified.

| End-to-end latency | Median (ms) | p95 (ms) | Median / native | p95 / native |
| --- | ---: | ---: | ---: | ---: |
| Native Agnocast | 0.417 | 0.657 | 1.000× | 1.000× |
| Ordinary standalone | 0.713 | 1.054 | 1.708× | 1.603× |
| Standalone with cached input selection | 0.697 | 1.152 | 1.671× | 1.752× |

The cached median was lower in four rounds and higher in two. Its pooled p95
was higher than ordinary standalone. The evidence supports avoiding repeated
lookup on this writer; the end-to-end result still exceeds the 1.20× native
threshold on both measures. [Uninstrumented frame records](selection-gate.csv).
