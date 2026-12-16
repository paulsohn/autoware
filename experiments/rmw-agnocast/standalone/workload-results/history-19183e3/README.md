# Publisher removal and registration exhaustion

Tested against frozen 19183e39f and the experimental teardown port. The host
kept the packaged 2.4.1 driver. The guest loaded the experimental 2.4.1
driver with ioctl 35. Both used Lyrical Release and the packaged heap hook.
These are lifetime probes, not timing runs.

## Reproduction

Use the provisioned colcon laptop fixture from ../retention-19183e3.
The host scripts assume its sibling autoware-buffer-clean checkout.
Create build/early/generic/life-19183e3 there with group write permission.
Copy this directory's probe and scripts there alongside fresh copies of
src/{agnocast_buffer,rmw_agnocast} and src/core/agnocast/src/agnocastlib
from the experimental branch. From this results directory run:

    bash build
    sed 's@life-19183e3/build.sh@life-19183e3/probe.sh@' build | bash
    bash runtime deps
    bash runtime stock
    bash runtime slotstock
    bash runtime frozen

For the guest, copy the experimental agnocast_kmod tree to /tmp/rmw-life/kmod,
build with make -j1 there and supply the matching unpacked Ubuntu kernel at
/tmp/aw-reclaim/kernel/boot/vmlinuz-* (tested 7.0.0-44-generic). The vm
script uses KVM, static BusyBox, cpio and the dependency bundle from deps.
Run bash vm "$PWD/run" and bash vm "$PWD/slots" separately under the
repository memory guard. Inspect the STATUS lines, since guest poweroff
alone is not evidence of success. The initial run and stock probes preceded
the addition of the early and slots modes. The frozen control runs only
those two modes against the original libraries and verifies the RMW binary
with cmp. The new explicit teardown symbol is used only in the direct
transport modes, which must use the experimental userspace library.

## Findings

- vm.txt shows zero live allocations after shutdown for ordinary, loan,
  take, native, cancel, steady and RPC at depths 1 and 4. The direct path
  destroyed all 256 payloads. The stock driver fallback retained about
  128 MiB at depth 4 for ordinary, loan and take (stock.txt).
- Keeping each 1 MiB view across publisher and subscription destruction
  preserved its contents. Releasing it later left 16,783,360 bytes in
  64 live blocks after 16 iterations and shutdown on the patched driver.
- slots.txt, slotstock.txt and frozen.txt keep one subscriber alive and
  publish a single 256-byte image per publisher. Releasing the view before
  publisher teardown completed 1,030 iterations on all three. Releasing
  just after teardown failed to register publisher 1,025 on all three,
  despite zero matched writers at the last checkpoint. Status 134 comes
  from an uncaught rclcpp exception in the probe. The registration failed
  with ENOBUFS, not an allocation failure.
- insert_publisher_info limits the topic to 1,024 publisher records.
  Removal preserves records with outstanding readers. The final reader
  release clears a reference bit but does not retire the publisher or
  return the payload to its owner. A fix must preserve live views, keep
  the correct destruction routine alive and recycle retired registrations.
  The separate monotonic topic-local ID limit of 4,096 was not reached.
