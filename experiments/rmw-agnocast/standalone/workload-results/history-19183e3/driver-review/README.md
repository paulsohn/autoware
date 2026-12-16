# Driver timing and lifecycle review at 34fe66e52

## Timing

One Lyrical Release (-O3) userspace and two-vCPU KVM guest, six blocks,
one per permutation of the three drivers. Stock is 2.4.1 from standalone
63b5ad9. History is 9f2ca5c97 with teardown support and earlier diagnostic
instrumentation. Recycled is 34fe66e52, which adds subscriber slot reuse.
The first difference includes tracing changes. The second isolates the
slot change. These runs do not use the exit.patch candidate.

All 18 boots completed with ordered sequence numbers. The table reports
medians of six run medians and six run p95s in microseconds. CPU is the
median combined process CPU time per published message in microseconds.
All payloads occupy 256 bytes, only the sequence and timestamp are touched.
Delivery starts immediately before publish and ends at reader admission.
It excludes loan preparation, application copies and executor scheduling.

| Driver | 1 reader at 1 kHz | 4 readers at 1 kHz | CPU 1 / 4 | Tight loop release 1 / 4 (median ns) |
|---|---|---|---|---|
| Stock | 13.49 / 28.23 | 20.70 / 36.27 | 18.96 / 29.76 | 341 / 361 |
| History | 13.98 / 27.15 | 20.98 / 35.21 | 19.05 / 29.64 | 361 / 386 |
| Recycled | 14.19 / 28.22 | 18.86 / 32.92 | 19.16 / 26.32 | 361 / 366 |

Each local loop warms up 2,000 times then runs 30,000 publications without
sleep. Acquisition includes eventfd and receive through callback entry.
Release measures the last local reference reset. The paced test warms up
200 times then runs 1,500 publications across two processes. Four readers
are four subscriptions served sequentially in a single sink. CPU excludes
kernel workers and hypervisor costs. report.py prints ns, within-block
deltas and the number of positive deltas. CPU values are per publication.

Compared with history only, slot reuse did not consistently increase release
or paced delivery. Compared with stock, median paired local release rose
15.5 and 14.5 ns. Four-reader local release p95 rose in all six blocks
(median paired increase 30 ns). Local four-reader delivery p95 was 8.35,
10.25 and 10.19 us across configurations, but the final driver was slower
than stock in only three paired blocks. This is a tail to recheck on bare
metal. No inference about full Autoware latency or improvement from fan-out.

## Safety findings

1. owners-before.txt shows that abrupt writer death leaves one unusable
   publisher slot while a reader holds a sample across exit, releases it
   and remains subscribed. The reader then fills the table. Active and
   pending cases both admitted 1,023. Graceful close admitted 1,024.
   pre_handler_publisher_exit leaves removed false or awaiting_owner true.
   The pressure sweep skips either condition. The guest-only exit.patch
   marks the dead owner retired without reclaiming referenced samples.
   All nine cases in owners-after.txt admitted 1,024. The sweep still
   happens at capacity. This patch needs broader regression testing.
2. pins.txt uses a generated UInt64 type with a counting finalizer. The
   shared object stays mapped while a loan survives publisher destruction.
   After release the worker runs it once and drops its module handle, also
   when rclcpp shutdown precedes loan return. A finalizer linked into the
   executable instead fails RTLD_NOLOAD acquisition. The RMW logs an error
   and returns success from publisher destruction, with zero finalizations.
   Treat the main executable as process-lifetime code only after verifying
   module identity. Do not assume every failed dlopen is safe to ignore.
   The first fixture accidentally exported duplicate counter symbols from
   the executable. Making the test helpers local removed that interposition.
3. The worker joins at library teardown and cannot wait indefinitely for
   remote readers. Context shutdown and actual library unload differ.
   Arbitrary unload with pending loans and allocation failure during queue
   creation remain unqualified. remove_publisher_batch also conflates an
   unsupported ioctl with other failures. Explicit diagnostics are needed.
4. The earlier 8,192-reader test covers stale release and slot reuse under
   the global lock. The native test links the existing Lyrical port of
   Agnocast 2.4.1, not the experimental transport. A typed publisher and
   repeated take subscriptions delivered 4,200 correct values on recycled.
   The other drivers hit ENOSPC after 4,095. Cyclone supplied init options,
   with native discovery and bridging off. This is one native API path,
   not a complete native compatibility suite. Logs retain checkpoints and
   failure status, omitting repeated preload warnings.

## Reproduction

Start with the ../qualification and ../id-lifetime guest fixtures. Keep
the module directories stock-module, kmod and id-module under /tmp/rmw-life.
The vm copies stockvm, vm, id-vm select those directories respectively.
Use the same guest kernel for each build. Compare hashes in binaries.txt.
Copy each of timing, owner, pin and native alongside its matching .sh file
into the life-19183e3 build directory. Run each using the earlier colcon
build wrapper with the corresponding script in place of probe.sh. Copy
each NAMEinstall/loan_reliability/bin/check to guest/overlay/NAME. Also
copy pininstall/loan_reliability/lib/libfinalizer.so to guest/overlay.
For native copy nativelib contents and the native check binary to guest/native.

Run bash compare from the experiment root with an empty timing log set
in /tmp/rmw-life. The script reuses completed logs in that scratch area.
Run python3 report.py to summarize. Use the memory guard with id-vm for
owners and pins, and each driver for legacy. For the candidate only,
copy the id-module sources into exit-module, apply exit.patch with -p1,
rebuild with make -j1 in that directory, select it in a copy of id-vm and
run owners three times. Check each RESULT and admission count, since guest
poweroff does not propagate child failures. The host module is unchanged.
