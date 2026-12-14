# Input reader cost in the crop pipeline

The crop subscribes to the 512 KiB input with the ordinary CPU Buffer backend.
For this C++ subscription, `take_locked` restores CDR metadata into the local
message, locates its Buffer field, and assigns the shared payload to the
destination CPU buffer. The output subscriber's shared-view path has different
ownership semantics.

## Inside a successful take

The reader spent more time assigning the payload to the CPU Buffer than on
any other measured interval. Ordinary decoder lookup was the second largest.
Each row below reports pooled medians in microseconds over 300 steady-state
frames per mode.

| Interval | Ordinary reader | Cached input reader |
| --- | ---: | ---: |
| Enter RCL take to first RMW timestamp | 2.65 | 2.88 |
| Reader preparation, then context lock acquisition | 0.05 + 0.04 | 0.05 + 0.03 |
| Select sample and prepare metadata view | 1.96 | 2.11 |
| Enter deserializer to first codec timestamp | 0.37 | 0.42 |
| Resolve generated decoder | 26.02 | 0.67 |
| Decode metadata and return | 5.45 | 6.32 |
| Locate destination Buffer | 0.67 | 0.65 |
| Assign 512 KiB payload to CPU Buffer | 36.90 | 36.39 |
| Finish take and release context lock | 5.59 | 5.60 |
| Final RMW timestamp to RCL return | 0.34 | 0.38 |
| Whole rcl_take | 81.13 | 55.96 |

The take median fell in every pair, by 11.31–34.80 µs. The pooled p95 fell
from 173.71 to 119.40 µs. All 720 frames verified. RCL take begins after
the executor decides to take a sample, so these timings exclude the preceding
wake-up and scheduling delay. [Per-frame read timings](reader.csv).

## How to reproduce

1. Start at `34e232ae8` with the [matched native and standalone fixtures](README.md).
   Copy the standalone RMW module to a temporary directory. Apply
   [reader-codec-selection.diff](reader-codec-selection.diff) and
   [reader-timing.diff](reader-timing.diff) there with `patch -p1`. Build
   `@rmw_agnocast_standalone//:rmw_agnocast` using the standalone configs and
   module override from the [writer procedure](README.md#cost-of-copying-the-512-kib-input-into-the-writer-pool).
   Select that library in a private copy of the frozen standalone runfiles.
2. Use the same timed crop and RCL input probe as in the matched experiment.
   In both arms, set `CROP_READER_TRACE` to a fresh absolute CSV path per
   group. Alternate six pairs with the same binary. In the cached groups set
   `CROP_READER_CACHE=1`; unset it in the ordinary groups. This switch
   selects the generated C++ handle once at construction of the crop's input
   reader. The publisher and output reader use ordinary type support.
3. Check the mapped RMW in the filter process, payload correctness, order and
   shutdown. Join the 60 successful reader rows with RCL take and crop
   timestamps for the same ordered frames. Check timestamp containment,
   require 197 bytes of metadata and one 524,288-byte payload with CPU
   assignment, and verify that the intervals sum to each enclosing take.
   Store all frames and use frames 10–59 per group for pooled median and
   nearest-rank p95.
4. To check end-to-end latency without timing probes, apply only the
   reader-selection diff to a fresh copy of the module. Use the original crop,
   endpoints and the frozen native control. Run all six permutations of native,
   ordinary standalone and cached standalone. Both standalone arms use the
   same RMW binary. Select the cache only in its assigned groups.

## End-to-end gates

With only the input reader's selection enabled, ordinary standalone measured
0.663/0.943 ms median/p95, reader-cached standalone measured 0.653/0.916 ms,
and native measured 0.393/0.633 ms. Reader-cached median was lower than
ordinary in four of six rounds. Its 1.661× median and 1.447× p95 both exceeded
the 1.20× native threshold. [Reader-only gate frames](reader-gate.csv).

For a separate combined comparison, apply the [input writer selection](input-codec-selection.diff)
alongside the reader selection to a clean RMW module. Use the same three-mode
rotation with a fresh native control. For the cached standalone groups set
both `CROP_CACHE_INPUT_CODEC=1` and `CROP_READER_CACHE=1`; unset both in the
ordinary groups. Only the publisher and subscriber of `/input` select their
generated type support early. The output edge uses ordinary lookup.

| Combined comparison | Median (ms) | p95 (ms) |
| --- | ---: | ---: |
| Native | 0.394 | 0.672 |
| Ordinary standalone | 0.653 | 0.961 |
| Standalone with both input handles cached | 0.635 | 0.882 |

The combined path was faster at median in four of six rounds. Its pooled
median/p95 were 1.610×/1.312× native; both exceed 1.20×. Each uninstrumented
comparison verified 1,080 ordered frames with zero drops. Use the native
control from the corresponding rotation when calculating ratios.
[Combined gate frames](combined-input-gate.csv).
