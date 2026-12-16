# Publisher history when copying the result fails

The experimental remove-and-release ioctl returns at most three addresses
at a time. Before this change, removal happened before the driver knew
whether it could deliver the addresses. With eight messages, losing the
second batch left the caller with five addresses and a successful final
ioctl. A missing last batch instead left no publisher to retry.

Select entries under the write lock. Commit their removal only when the
entire result has been copied. The first copy cannot service a page fault
under the lock. On a fault, write a request with empty output outside the
lock to prepare writable pages, then rescan once under the lock. A reader
may have changed its references in between. Even a failed copy can update
part of the output. Ignore all result fields on error.

## Reproduction

Use the [qualification guest](../qualification/README.md), the Release
userspace from 10d99cb32 and the memory guard. Use separate copies of
agnocast_kmod from 10d99cb32 and the candidate. Run `make -j1` in each
kernel directory with the guest kernel headers. If the first invocation
misses agnocast_main.o, repeat it. Load modules only in fresh guests.

From this directory run `bash prepare "$x"` with the absolute life-19183e3
scratch path. In the [reader build procedure](../id-lifetime/README.md)
substitute copytest.sh for readers.sh. Copy copyinstall/loan_reliability/bin/check
into the guest at /overlay/copy-test. Pass this directory's absolute check
path to each guest launcher. Use identical userspace and vary only the
module copy source. Inspect every result and END, including on the old
driver where failure is intentional.

- The fixture registers a publisher directly and publishes addresses in
  its local pool. It compares each returned address to the next expected
  element, then frees the backing array itself. There are no readers.
- A fault batch of -1 is an ordinary control. A value of -2 uses a writable
  private mapping of a file so the first write needs copy-on-write.
- Nonnegative indices select the batch for a read-only result. Split cases
  protect only the page containing the address array. Restore permissions,
  retry and require each original address exactly once in order.

For regression checks pass return-errors/check, driver-review/owners,
id-lifetime/test and qualification/{crash,run,all} separately to the new
guest. Inspect individual case statuses. Guest shutdown alone does not
indicate success.

## Outcome and scope

All eight ordinary and copy-on-write controls passed with either module.
All 14 read-only or split-page cases failed on the earlier module and
passed on the new one. See before.txt, after.txt and regression.txt.
The experiment used Linux 7.0.0-44. The change preserves ioctl layout.
It does not make permanent invalid pointers recoverable or change the
legacy userspace fallback on terminal errors. No spontaneous copy fault
was observed in ordinary ROS traffic.

The fork branch fix/reclaim-publisher-history introduces the equivalent
ioctl for native publishers. At 12cd7096 a failed copy followed by normal
teardown destroyed one of four messages. At ee75036e all four ran.
The guest passed seven publisher-count and five generic publisher tests
with Jazzy and Cyclone DDS. The three upstream bash suites were not run.
