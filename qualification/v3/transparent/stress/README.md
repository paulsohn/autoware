# Routed publisher loan reliability

Use a disposable guest. The fixture fills the publisher's virtual pool with
sparse allocations. It does not write the payloads of those allocations.
Keep the guest memory limit and the per-process timeout.

Start after the [Route build](../README.md#reproduce) has produced
`build/transparent/ws` and passed its contracts. Both arms copy that
workspace. The only difference is the installed `LoanedMessage` template
used to compile two test executables. The fixed arm applies
[the rclcpp patch](logger.patch). All middleware libraries are reused.

From the repository root, reproduce the failure in a fresh directory.

```bash
bash qualification/v3/transparent/stress/stage control
cd build/route-control
source ./env
./v3/vm final reliability
grep '^mode=' final/console
cd ../..
```

The control guest should fail. Look for exit 134 and `std::bad_alloc` in
`final/logs/{cancel,fill,borrow,unwind}`. A VM startup failure or timeout
does not reproduce the defect.

Run the corrected build from the repository root.

```bash
bash qualification/v3/transparent/stress/stage fixed
cd build/route-fixed
source ./env
./v3/vm final reliability
./v3/vm confirm reliability
cmp final/inputs.sha256 confirm/inputs.sha256
./v3/vm pressure pressure
cat final/status confirm/status pressure/status
```

Expect three `passed` lines. Each guest verifies its inputs, driver,
runtime readiness and teardown. Check `console` and `logs/` under each
output directory. A missing-pool diagnostic is expected in the deliberately
interrupted mapping test.

## What the checks establish

* Four workers each borrow twice per iteration for 512 iterations. A
  neighbor publishes one loan and cancels the other in alternating order.
  Both the hook counter and a real allocation must show that routing ends
  only after the last completion. These writers have no readers.
* Eight separate processes exercise 128 full-pool cycles apiece. They
  cancel, grow a string, borrow again, publish private storage with and
  without another outstanding loan, unwind an exception, publish a fully
  shared message and hand off to a worker. The private-storage cases must
  fail cleanly when there is no room to copy. The fully shared payload
  must still arrive at the same address. The worker alternates publish
  and cancel. Every cycle ends with a fresh publish, content check, address
  check and return on the same topic.
* The allocator probe verifies that even a one-byte request fails. The
  total requested bytes depend on placement and retained history. After
  32 warmup cycles the minimum and maximum must repeat over three more
  32-cycle windows. This checks for drift in this workload. It cannot
  establish the absence of all leaks or predict resident memory.
* The lifecycle fixture fills a borrowed 256 KiB string in the pool.
  The reader retains it across writer destruction. Separate processes
  cover writer death, reader death and a missing publisher pool. The
  pressure guest repeats local teardown alongside a native control with
  physical memory reserved.

The [journal](../../JOURNAL.md#routed-loan-reliability) records measured
outcomes. This is a bounded reliability check. Applications must still
handle allocation failures and observe the [allocation caveat](../README.md#allocation-caveat).
