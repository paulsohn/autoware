# Host deployment validation

> **Pilot 4 development branch.** See [reconstruction and guest tests](PILOT4.md).
> The Pilot 3 installation and compatibility instructions apply only to the tagged release.
> Do not use the Pilot 3 driver with this checkout.

Tested on 2026-12-16 from standalone 8d2b5fc with this branch's packaging
and diagnostic changes. No host driver installation is required for the
guest tests. See [the host procedure](TUTORIAL.md#3-install-the-host-runtime)
and [diagnostic tests](src/rmw_agnocast/test/README.md#runtime-diagnostic).

## Package lifecycle

Use an isolated Ubuntu 24.04 amd64 guest with DKMS, build-essential,
debhelper, dh-dkms and kernel headers. Keep the stock package available
before replacing it. Use a disposable guest for failure injection.

1. Build the binary package with the tutorial commands. On 7.0.0-43-generic,
   install it with no previous driver, load it and check the device.
   Reboot into that kernel, load it again and check protocol 2.4.1 and
   the deferred history capability. Holding an open device descriptor
   must prevent ordinary module removal.
2. Install 7.0.0-44-generic headers, run `dkms autoinstall -k 7.0.0-44-generic`,
   check the new module with `modinfo -k 7.0.0-44-generic -F version agnocast`
   and boot that kernel. Load the module and confirm version 2.4.1+rmw.1.
3. Unload and use apt to replace the local package with upstream
   agnocast-kmod-v2.4.1 2.4.1-1. Verify the stock module. Reverse the
   replacement and verify the patched module.
4. Build a second test package by incrementing the local release in both
   dkms.conf and debian/changelog. Upgrade with the device held open.
   Check the new on-disk release and unchanged loaded release. Close the
   descriptor, reload and confirm the new version.
5. In another disposable source copy increment both versions again and
   add a deliberate compilation error to agnocast_main.c. Verify that
   package configuration fails and the active release remains loaded.
   Reinstall the saved good package before unloading or rebooting.
   Check that reloading works. This recovery requires intervention.
6. Unload, purge rmw-agnocast-kmod and verify that DKMS has no Agnocast
   registration and modinfo cannot resolve the module. Reinstall upstream
   and check compatibility mode.

All six checks passed under KVM. Each boot explicitly loaded the module.
Automatic boot loading, Secure Boot enrollment and other kernel families
were outside this check.

## ROS validation

The clean build used an empty colcon workspace with the standalone source
and a pre-provisioned Ubuntu 26.04 Lyrical underlay. It used GCC 15,
Release and one job. Omit the Clang-only compiler and GCC path options
from the tutorial for this compiler. All nine packages built. Rebuild
rmw_agnocast and rmw_agnocast_gateway with BUILD_TESTING enabled, source
the overlay and run the two CTest directories serially with the released
2.4.1 hook. No Autoware overlay was sourced.

The same userspace passed 25 middleware and two gateway tests on both the
stock host and the patched guest. The installed diagnostic passed ready,
compatibility and missing-device checks in their respective environments.

The patched guest also passed the following checks.

- Run the example talker and listener, list the topic and nodes without
  the CLI daemon, record /topic and inspect the default MCAP with bag info.
  Send SIGINT directly to the recorder and wait for metadata. A group
  timeout invocation exited 137 without metadata. Direct SIGINT and
  GNU timeout with --foreground both allowed finalization.
- In a single rclpy node create a depth-one String publisher, publish
  4 KiB and destroy it 1,200 times on one topic. Alternately kill and
  replace the example subscriber and publisher twice each, check renewed
  reception and let the last pair initialize before graceful shutdown.
  This verifies progress, not a bound on retained memory.
- Relay String messages through a manual export and import for each of
  Cyclone DDS and Zenoh. Verify receipt on the remapped topic. The guest
  used loopback, a local Zenoh router and a localhost hosts entry.
  Cross-host networking remains unverified.
