# Shared-node type cache and first-use rosout allocations

The failing parallel probe shares one node between four threads. It uses the
same Image type on distinct topics. There are two independent effects.

## Registration count

The installed Lyrical rcl/node_type_cache.h marks register and unregister
as non-thread-safe. The implementation reads a count, changes a local copy
and writes it back. In interleave.cpp the test pauses each of three publisher
registrations after the real map lookup, then lets them complete one at a
time. A seed subscription already owns one registration. All three read 1
from the same map, so each writes 2 instead of reaching 4. Sequential
destruction removes the entry on the second close. The remaining publisher
and subscription report a missing hash at node_type_cache.c:219.
The test uses the count as the first size_t in the Lyrical private cache
entry. This instrumentation is specific to that layout.

Both confirm.txt (guest, modified driver) and confirmdds.txt (Cyclone DDS,
no heap hook) reproduce the error without traffic. Ordered registration
passes. Inspect stderr even for status 0. In nolog, rosout is disabled and
the error remains. No production patches are used to force the interleaving.

In cacheguest.txt, ordinary shared-node traffic failed once in three runs.
Serializing only type-cache register/unregister via guard.cpp gave 2,057
calls each way per run with no errors. Independent nodes and serialized
creation/destruction passed as well. Serializing only destruction happened
to pass but does not prevent the forced registration race.
The initial unforced Cyclone DDS stress runs (cachedds.txt) hit a separate
ddsi_fini typelib assertion in shared, locked and separate modes. These are
not passing controls. The small deterministic test isolates the cache error.

## Shared-pool residue

The guest records live bytes and blocks after shutdown at 250 ms and again
two seconds later if nonzero. Return code 3 means residual allocations.
The following controls use the same process setup with no Image publication.

| Mode | Live bytes | Blocks |
|---|---:|---:|
| Ordered registration | 0 | 0 |
| Forced overlap with rosout | 1216 | 6 |
| Forced overlap without rosout | 0 | 0 |
| One ordinary error log | 1216 | 6 |
| 64 ordinary error logs | 1216 | 6 |
| Resolve Log C dispatch before logging | 640 | 3 |
| Resolve Log C++ dispatch before logging | 576 | 3 |
| Resolve both before logging | 0 | 0 |

The C application message path in rmw_publish borrows before it serializes
the C message and deserializes it to native C++. First-use dispatch
initialization therefore occurs while the heap hook directs allocations
to the shared pool. This is a per-process first-use effect for this type
in these runs. It does not establish indefinite growth or a retained
Image sample. The probe only changes when the existing codec is resolved.

## Replay

Use the history experiment's prepared Lyrical build, guest, and driver.
Copy cache/, cache.sh, cachedds and interdds into the existing
build/early/generic/life-19183e3 directory under autoware-buffer-clean.
From this directory run the builds and controls sequentially.

    bash cachebuild
    bash fullruntime interdds
    bash fullruntime cachedds

Use the experiment memory guard for the guest. From the repository root,
with the existing /tmp/rmw-life guest prepared as in the parent fixture:

    x=../autoware-buffer-clean/build/early/generic/life-19183e3
    d=experiments/rmw-agnocast/standalone/workload-results/history-19183e3/cache-diagnosis
    cp "$x/cacheinstall/loan_reliability/bin/check" /tmp/rmw-life/guest/cache
    cp "$x/cacheinstall/loan_reliability/lib/"{libcache_lock,libinterleave}.so /tmp/rmw-life/guest/
    bash experiments/buffer/run-limited.sh bash /tmp/rmw-life/vm "$PWD/$d/confirm"
    bash experiments/buffer/run-limited.sh bash /tmp/rmw-life/vm "$PWD/$d/cacheguest"

The initial stress logs predate the addition of the warm-up modes and
registration count print. The guest script reports each case separately.

## Codec resolution before a publisher loan

The experimental RMW now resolves both generated handles when C messages
need conversion to native C++ objects. Plain typed C++ publication needs no
CDR lookup. Serialized input resolves the native codec before borrowing.
No changes to the heap hook, driver or rcl are required for this fix.

Rebuild the experimental RMW with the parent fixture, refresh its guest
library bundle with `bash runtime deps`, and rebuild the cache probe as
above. Replace confirm with codec-check in the guest invocation. The
serialized case publishes a hand-encoded String so test setup does not
preload the serializer. Delivery must decode to "abc".

[All nine guest cases](codec-final.txt) returned zero live blocks at the
250 ms checkpoint, including the first log, 64 logs, and serialized input.
The forced lost-update cases still emit missing-hash errors by design.
Status zero there only describes the pool check. The [25 RMW contracts](codec-contracts.txt)
passed independently on the stock 2.4.1 driver with the experimental RMW.
