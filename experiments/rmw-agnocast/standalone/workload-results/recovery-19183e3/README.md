# Allocation recovery and shutdown under traffic

2026-12-16, Lyrical laptop, stock Agnocast 2.4.1, 16 GiB virtual pool.
Standalone source 19183e39f60d594ddc4e6a6b1b6426d9595ef52b.
Keep the 8 MiB reservation limit. No production changes were required.
The [release](release-final.txt) and [UBSan](ub-final.txt) results below
count the final run of each build only. The probe verified the loaded
middleware path in each process.

## What failed and what recovered

The probe reserved untouched blocks through the real heap hook in
publisher allocation mode, first 64 MiB and then 1 MiB until refused.
This leaves room for small control allocations. It tests fragmentation
or insufficient contiguous space for a payload, not physical OOM,
a full tmpfs, or exhaustion of every small allocation.

Each build passed 50 forced publication failures. In 25, reservation
already failed at borrow. In 25, the loan held the full 8 MiB before
pressure began. A 2 MiB payload forced a copy in both cases. Each
publish returned RMW_RET_BAD_ALLOC, ordinary allocations used the
private heap again, and the same publisher immediately recovered an
8 MiB reservation and delivered the correct image after pressure ended.
No failed image was observed. In another 50 cases the unreserved loan
itself survived pressure relief and published successfully by copying.
The next loan recovered its full reservation each time.

## Endpoint lifetime

Each build passed 50 fresh subscriber contexts per executor, five
subscriptions per context. A publisher in another context kept sending.
After callback entry the test released its subscription reference while
the callback held the image. At the fifth callback it alternated context
shutdown and executor cancellation followed by shutdown. All final
callbacks completed and spin returned for single-threaded, two-worker
multi-threaded and two-worker EventsCBG executors. The repeated logging
initialization warning came from creating contexts in the same process.
This exercises ownership release under traffic. Callback overlap depends
on scheduling. The test does not destroy raw handles in use or assert
lossless streaming during endpoint churn.

## Memory

The [two-process release soak](soak.txt) used the previous
[loan probe](../reliability-19183e3/probe/check.cpp) with acknowledgement
cleanup for 18,000 batches in about 200 seconds. It verified 72,020
images including four views checked after writer exit and subscription
destruction. Another 18,000 loans were cancelled. Across 189 samples
from second 10 onward, shared memory stayed at 220.14 MiB and anonymous
memory ranged from 91.25 to 92.29 MiB. Container peak was 351.32 MiB.
No cgroup OOM events occurred. This checks sustained churn over minutes.
An overnight test and many simultaneous publishers remain open.

## Reproduction

These scripts reuse the prepared colcon fixture from the
[release run](../final-19183e3/README.md) and the prior loan probe.
From the autoware-buffer-clean fixture root, with the standalone clone
and experiment checkout as siblings, use a fresh output directory.

```bash
w=build/early/generic/recovery-19183e3
d=../autoware-rmw-transport/experiments/rmw-agnocast/standalone/workload-results/recovery-19183e3
mkdir -m775 "$w"
cp -r "$d/probe" "$d"/*.sh "$w/"
cp -r ../rmw_agnocast/src/rmw_agnocast "$w/"
bash "$w/soak.sh" 18000
bash "$w/test.sh" build
bash "$w/test.sh" release pool single multi events
bash "$w/sanitize.sh"
bash "$w/test.sh" ub pool single multi events
```

Clang 21 Release, one compile job. Only the middleware was instrumented
with UBSan, with recovery disabled. No undefined behavior was reported.
The [ThreadSanitizer startup check](tsan.txt) failed before the test
because of an incompatible address layout. Host ASLR and container
restrictions were left unchanged. There is no race detector result.
The startup check preceded the final probe path assertion and extra
fallback loop. The archived script includes the required path argument.

Release SHA256 62ef1c6cd3dbade33c104fce29dd7446e2d271a74a0176381feb26d3c5e4cd70

UBSan SHA256 7ef65d3e2c57b1191ddc54af18f9143d9009bacd3904ea7135b0b2c23ce365ba
