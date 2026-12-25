# Generic Buffer v3 qualification, 2026-12-25

Experimental worktree experiment/p5-image at b75c3b6 with the packed
candidate applied to rmw_agnocast. The local Buffer frame now uses
`/buffer_v3`. All local participants need matching builds, including
recorders and local gateway workers. The network still carries ordinary
ROS messages. No kernel, heaphook, transport, executor or gateway changes.

## Ownership and fallback review

A plan caches offsets derived from generated introspection, never live
message pointers. It accepts fixed positions for byte Buffers, ordinary
strings and primitive spans, including nested fixed arrays. A dynamic
sequence of nested messages rejects the plan. The existing recursive
conversion serializes its metadata with empty payload slots and restores
the sequence lengths before installing the separate payloads.

The packed writer counts string lengths, checks size, and stores strings
as counted bytes alongside primitive spans. A failed construction cancels
the transport loan. Only a validated surrendered pool vector can move.
Other byte fields copy into publisher-owned storage. On read the decoder
checks payload count, lengths and complete consumption. Serialized output
restores a prepared frame before producing ordinary CDR, including if a
prepared frame has no payload entries so its count check cannot be skipped.
Views alias one retained sample. A reused destination retires previously
installed backends outside the queue lock. Full CDR publications from
Python or an import remain ordinary CPU messages on a C++ take.

## Reproduction

Use the existing Lyrical focus fixture with packed, packed-init, build-packed,
boot-packed and the matched 2.4.1+rmw.2 driver 87B998E64119975CFE16348.
Run from build/image/focus with fresh output directories. The preparation
script overlays the current RMW sources onto a copy of the prior fixture.
The test packages are explicitly copied into this isolated workspace.
COLCON_IGNORE keeps them out of default project discovery.

```bash
q=../../../qualification/image/focus/v3
bash "$q/prepare"
bash "$q/probe-build"
bash "$q/run" v3-final-rmw_cyclonedds_cpp rmw_cyclonedds_cpp
bash "$q/run" v3-final-rmw_zenoh_cpp rmw_zenoh_cpp
bash "$q/run" v3-isolation isolation
```

The single-job Release colcon build used Clang 21 and -O3. Generated ROS
type support warned about offsetof on non-standard-layout types. The
matching guest passed all 43 required RMW contracts including Buffer IPC,
pressure, C support, disabled loans and retirement. The built RMW and
fixture source trees matched the experimental checkout. inputs.sha256
identifies the tested files relative to focus.

## Results

Both network choices passed in separate local containers with loopback
networking and manual static gateway routes. Batch uses a fixed pair of
Tile elements. Series uses a changing sequence of zero to three Tiles.
Both also have an independent auxiliary Buffer. The test checks the
writer plan and generated codec to distinguish packed Batch from
recursive Series. The publishers alternate ordinary and loaned writes.
The C++ consumers verify all fields, zero-length payloads, long and short
strings, fixed numeric arrays and three retained views after destination
reuse and subscription teardown.

Python typed and raw readers, a local Python publisher, C++ CPU and shared
readers, and C++ readers for the local Python and imported copies passed.
The network peer returned each exported sample on a separate import topic.
Both return paths supplied private CPU data to readers accepting views.
The local ros2 bag recorder selected MCAP without a storage override.
Deserializing each bag recovered frames 1 through 8 exactly once in order
for both types. Unnumbered startup probes use index zero and may repeat.
The final files contained 16 and 18 messages respectively including those
probes. Minimum sampled MemAvailable was 13203 MiB. Driver references
returned to zero.

This is functional qualification only. It does not measure latency,
verify different physical hosts, or replace the
full regression and endurance campaigns.

## Local route isolation

The previous packed experiment reused candidate C's `/buffer_v2`
suffix despite storing a different frame layout. Use `/buffer_v3` for
packed frames. The isolation check requires the original C installation
under build/image/focus/C. It verifies the loaded library path for each
of four Python processes sharing one domain, device and IPC namespace.
Each version publishes four tagged samples per topic. Both the Image
topic and the long PointCloud2 topic (hashed transport route) delivered
only the four same-version samples to each reader. Both String readers
received all eight samples. The graph reported two subscribers for each
topic because endpoint matching does not check the private wire suffix.
This isolates incompatible frames without providing mixed-version Buffer
interoperability. See isolation.txt for the observed deliveries.
