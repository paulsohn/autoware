# Image allocation replay and Path publication boundary

This is a functional experiment on b75c3b6 and Image candidate C. No guest
timings enter the latency report. No benchmark library, installed heap hook,
host driver or tracked middleware source was changed for this investigation.

## Reproduce

Work from build/image/focus after the 105-launch run. The diagnostic guest
uses the same kernel and module 87B998E64119975CFE16348 as quiet25, 2 GiB RAM,
two vCPUs and no network. The guest mounts the focus directory read-only at
/ws and a new output directory at /logs. Use the qualification guest init
with its CTest mount omitted for the allocation runs. Copy native/install
to guest-native/install to avoid resolving the host symlink inside the VM.

Apply observe.patch to a temporary copy of agnocast_heaphook. Build that copy
with cargo build --release --offline -j1. Keep the filename
/trace/libagnocast_heaphook.so inside the guest. Only the publisher uses
this library. Each record on descriptor 9 has four native 64-bit fields,
operation (1 allocate, 0 free, 2 reallocate), address, request and alignment.
The consumer uses the regular hook and returns the observed addresses.
Use guest as the guest run script for alloc-all. Only complete VM_PASS
runs count. The trace writes affect execution time.

Run these commands from build/image/focus after collecting the guest data.

```bash
q=../../../qualification/image/focus/reuse
CARGO_TARGET_DIR="$PWD/reuse-build" cargo build --manifest-path "$q/Cargo.toml" --offline -j1
python3 -B "$q/replay.py"
python3 -B "$q/verify_controls.py"
```

The replay uses cached rlsf 0.2.3, the x86-64 heap hook layout and the
original 28-by-64 TLSF configuration. It verifies every allocation offset
relative to the first one. The 12 traces match. No reallocation event was
needed. Native retains four samples at process exit in these traces.
For all six Image traces the receiver's 74 payload offsets exactly matched
the original quiet25 run as well.

## Interpreting the replay

The shim adds 8 bytes for a saved pointer and 16 for alignment. TLSF adds
16 for its header and rounds to 32 bytes. For a 4 MiB request, the block is
4 MiB + 64. The 64 subdivisions per power of two give a 64 KiB class width
at this boundary. Free-list insertion rounds down while lookup rounds up
to a class guaranteed to fit. An isolated returned block can therefore
be skipped until neighbors coalesce. For 4 MiB minus 64 bytes, the rounded
block is exactly 4 MiB. The simple allocation-only model reproduces five
versus six regions with four frames held. Run reuse-build/debug/pool_reuse
with arguments 4194240 74 4 0 and 4194304 74 4 0 to compare.

The full C trace includes a 152-byte frame and 21-, 64- and 24-byte
allocations for primitive bytes, two string objects and the payload list.
Changing their order alone left the 11266-page result unchanged in all
six orders. Modeling the string objects inside the frame reduced it to
6145 pages. These variants model the allocation sequence only. They do
not establish a latency gain. The alternative of rounding the payload to
a TLSF class would couple middleware behavior to allocator details.

## Independent controls

Apply packed.patch on top of C in an isolated colcon workspace. It stores
primitive bytes and length-prefixed strings in the same metadata vector
and uses a flag to distinguish ordinary CDR. This is a different internal
wire layout on its own route. Only a matching writer and reader may use it.
The example has no Image-specific constants. It adds length validation and
an extra sizing pass, so publication and restoration still need timing.

Apply labels.patch to a separate copy of the 74-frame timing source and
build only its two Path executables. These write phase markers to fd 9
before borrowing, before publish, and after publish. Use controls as the
guest run script for alloc-control. Compare 512 poses with label lengths
0, 9 and 80. The original frame IDs are artificial 80-byte strings on
every pose. Do not extrapolate their cost to all Path publishers.

## Dec 25 results

All 43 RMW contracts passed in an isolated guest with the packed variant.
The five observed page counts from controls.txt match the prior Pilot 5
counts exactly. At 4 MiB the result is 6145 distinct payload pages, down
from 11266 for C. This is a footprint measure, not RSS or a latency result.

The 512-pose control registered one 49152-byte shared pose array per
frame in every configuration. Native allocated it during preparation.
Pilot 5 allocated it inside publish. An 80-character label added 512
shared allocations of 81 bytes each in that same respective phase.
Empty and nine-character labels added none. All 74 frames matched in
each of six cases. This covers publisher shared allocations only. The
Pilot 5 application first fills a local loan, then the writer creates
a shared copy for a nested dynamic type. Native fills shared storage
directly. Both delivery and preparation-plus-delivery remain useful.

The next quiet window uses clean-labels with no trace hooks or markers.
Run prepare-labels and stage only for a new fixture. The prepared
build/image/focus/follow directory passed offline preflight, manifest,
order and loader checks. Run python3 -Bu run.py NEW_DIRECTORY there
only during a quiet period. Four rounds compare native, p5, C and packed
on Image at 10/50 Hz and native versus p5 on 512 poses with each of
three label lengths. Group Path results by probe. The original 105-run
report script expects a different matrix. Keep the new 56 runs separate.

## Quiet follow-up, December 25

Ran `python3 -Bu run.py follow25` in build/image/focus/follow. All 56
launches completed in four matched rounds. Minimum sampled MemAvailable
was 16918 MiB. The final manifest matched. The patched driver remained
loaded and idle. No receive allocation failure appeared in the logs.
Run `python3 follow_report.py PATH_TO_FOLLOW25` to regenerate follow25.csv.
Ratios and differences are medians of within-round comparisons. Startup
and steady-state statistics cover the first 24 and remaining 50 frames.

Packed versus C at 50 Hz improved delivery median in four rounds and
p95 in three. Paired ratios were 0.910 and 0.887. At 10 Hz each won
two rounds on both statistics. Compared with native, packed delivery
was 1.664/1.614 at 10 Hz and 1.107/1.461 at 50 Hz. The corresponding
total ratios were 1.093/0.925 and 1.005/0.984. Keep packed as the lead
candidate. This test does not isolate which reliability change affected
timing, since they were held constant.

For each round subtract native median from p5 median for each label length,
then subtract the empty-label gap from the 80-character gap. The delivery
difference widened in all four rounds (median 15.01 us). Preparation
shifted the other way (median -11.78 us). The change in total gap was
mixed (median +0.81 us, range -9.3 to +21.1 us). Empty labels still left
25.30 us delivery and 29.72 us total median gaps. Prioritize separating
pose vector construction and copying from notification and take costs.
