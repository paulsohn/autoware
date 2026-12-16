# Per-node type cache overlay

Use the existing Lyrical runtime and test dependencies in autoware-buffer-clean.
The scripts use build/early/generic/rcl-cache as scratch and the memory-limited
full-990eb5c runner. Copy these scripts and probe there. Export the standalone
63b5ad9 src and examples directories under standalone, copy standalone/src/rcl
to rcl, and export the rcl directory from Rolling 813cd1e under rolling.
From the scratch directory run sequentially

    bash checks
    bash host rolling-build test_node_type_cache
    bash host rolling-test test_node_type_cache --gtest_repeat=10
    bash host rolling-build test_get_type_description_service
    bash host rolling-test test_get_type_description_service
    bash host release
    bash host probe-build
    bash host ab
    bash host examples-only
    bash host serial-control
    bash host pool-control

For the negative control use pristine Lyrical 10.4.6 with only the new test
file and run the concurrent_registrations_preserve_the_count case. See red.txt.
The two patched source trees passed all five cache tests ten times each
and all three service tests on Linux with Lyrical dependencies and Cyclone.
This does not cover a native Rolling installation or Windows.

The probe forces three same-type publisher creations after a seed subscription.
The interleaver bounds its wait so a locked reader can proceed. Inspect the loaded
library, counts and destruction errors even if the process exits successfully.
Stock Lyrical 10.4.5 read 1/1/1 and failed to unregister in all three runs
on each middleware. Standalone 10.4.6 read 1/2/3 with no such errors.
The standalone examples exchanged a message. The strict shutdown check still
exited 3 on the stock driver. Both serial controls retained 17 blocks (3552 bytes),
as did all three patched parallel runs. Stock parallel runs retained 29 (5856 bytes).
The original smoke stopped there, so examples-only runs the message check separately.

For the separate experimental guest, put the built librcl.so, probe check and
libinterleave.so in the guest overlay directory and pass guest-check to the
existing vm runner. Confirm /overlay/librcl.so in the trace. All three forced,
three shared-node traffic and one separate-node traffic runs ended with zero
live pool allocations. This guest includes experimental lifecycle and codec
changes. Its shutdown results do not apply to the standalone release.
