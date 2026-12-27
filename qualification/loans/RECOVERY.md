# When is a loan identifier safe to reuse?

**Prefer direct retirement when the provider can finish it synchronously.**
If releases travel through queues, require a provider guarantee that a
release from an earlier cycle cannot reach the new one. A larger counter
delays a collision. It gives no bound on how long an old release can survive.

[EndpointRecovery.tla](EndpointRecovery.tla) is a second, deliberately
smaller model of [shared loans](README.md). It explores proposed protocol
semantics. The counterexamples below are model traces, not reports of
reproduced bugs in Agnocast, ROS or CUDA.

## Scenario

One slot serves two reader names. Each name has a bounded incarnation
number. Each publication has a bounded slot generation. Tiny counters
force the model to explore multiple wraps. Readers can leave and rejoin
independently. A reader has one combined CPU obligation for this publication.
The parent model separates queue, callback and retained handles.

- **Crash** stops the reader. The provider still holds its reservations.
  **Reap** confirms termination and retires its CPU reservation.
  **Restart** reuses the name with an incremented incarnation.
- **Return** finishes CPU access. It can retire the pin directly, delay
  the release or retire it immediately and leave a duplicate in transit.
  **Deliver** applies the old message later using the selected tag check.
- **Submit** reserves device access before work can run. **RegisterEvent**
  makes a completion event available to the provider. **Complete** observes
  it. If the reader died between submission and registration, the model
  marks the device work as orphaned. Only independent confirmation that
  the old work can no longer access the allocation releases that reservation.
- **Recycle** returns storage to the pool. At the generation limit the
  provider closes publication on this slot. **Acknowledge** certifies that
  an endpoint's older releases have passed an ordered transport barrier.
  **Wrap** reopens the counter only after all required acknowledgments.

The model keeps actual CPU obligations (`cpu`) separate from the provider's
ledger (`pins`). A stale release fails `HostSafe` as soon as it removes a
pin still needed by a reader. The test does not need to wait for a write
to reclaimed memory.

## How a duplicate retires the wrong loan

This failure needs neither a crash nor a lost message. The slot is implicit.

| Step | Reader 1, incarnation 0 |
|---|---|
| 1 | Publish generation 1. The reader releases it. The provider accepts the release, but a duplicate remains in transit. |
| 2 | Recycle the slot. Publish generation 2, release it and recycle again. |
| 3 | Wrap and publish generation 1 again. The new reader obligation is live. |
| 4 | Deliver the old duplicate. Reader name, incarnation and generation all match. The provider removes the new pin. |

With duplicates disabled, an original delayed release can also arrive
after confirmed death has already retired its pin. Checking the incarnation
rejects that message until the incarnation itself repeats. Even a barrier
that covers only the currently attached incarnation can miss older traffic.

## Evidence and assumptions

Run [the common checker](README.md#reproduce) to reproduce the controls
and the [reference configuration](EndpointRecovery.cfg). Each trace and
generated configuration stays in the output directory printed at startup.
The runner requires the expected TLC exit code and property for each case.

| Control | Expected failure |
|---|---|
| `generation` | A delayed release matches after one restart and generation reuse. |
| `tag` | The same failure returns after both numbers wrap. |
| `current` | Acknowledging only the attached incarnation lets a pre-restart message escape the barrier. |
| `duplicate` | An extra copy of an accepted release matches again without a restart. |
| `peer` | A live-peer acknowledgment can be unavailable indefinitely. The counter cannot reset. |
| `trustExit` | Reaping after submission permits reuse while the device still has access. |
| `eventOnly` | The missing completion event prevents shutdown from draining. |
| `shutdownOnly` | An abandoned slot can stay busy indefinitely before shutdown. |

All three positive configurations completed on 2026-12-27. The searches
covered two readers, two possible incarnation values and one physical slot.

| Release path | Generation values | States generated | Distinct states |
|---|---:|---:|---:|
| Direct, no delayed messages | 2 | 20,053 | 4,840 |
| Provider barrier, delayed and duplicate messages | 2 | 169,037 | 29,888 |
| Same barrier, longer cycle | 3 | 339,193 | 58,992 |

The model permits one arbitrary release in transit alongside direct returns.
The barrier covers both endpoint names, even if one has died. It must
account for previous incarnations too. The guard on `Acknowledge` models a
provider's ordered completion guarantee. A local empty queue, a timeout or
a simple acknowledgment from a replacement client does not establish it.

Three progress properties matter separately.

- **Reclaims.** After the last live CPU reader leaves, the slot eventually
  becomes free. In the negative trace both readers died and were reaped.
  One then restarted and crashed repeatedly while nobody recycled the slot.
  Weak fairness of relevant retirement work rules this out. Unrelated churn
  does not count as retirement progress.
- **CanWrap.** A free slot at its last generation eventually resets or the
  system stops. Weak fairness of the barrier steps assumes the provider
  eventually services pending traffic and issues enabled acknowledgments.
  Requiring an acknowledgment from a live peer can leave no continuously
  enabled way to complete the barrier.
- **Drains.** After Stop, all reservations and pending releases drain and
  dead endpoints are reaped. Shutdown need not reopen admission. The test
  assumes weak fairness of cleanup. It gives no time bound.

The model assumes accurate confirmation of CPU owner death, an independent
way to confirm device quiescence and eventual service of the above actions.
A real provider must justify these assumptions. Where proof of quiescence
is unavailable, quarantine the allocation and report the capacity loss.
Do not convert a timeout into permission to reuse storage.

## Next implementation checks

1. Trace a provider's actual release path. Establish whether a return can
   remain in flight past reap, or an earlier release can be repeated.
   If neither can happen, use the direct case as the comparison. Avoid
   adding a barrier to the common path without evidence of a need.
2. For a queued provider, hold one release, restart twice, force generation
   reuse in a test fixture and verify that the new reader stays pinned.
   Repeat with a duplicate and no restart. Test concurrent retirement of
   the last CPU and device references.
3. Terminate a consumer after device submission but before event
   registration. Document which provider operation establishes quiescence,
   how it survives endpoint restart and what happens if that operation fails.

The model does not cover a failed provider, delayed death notifications,
unbounded network traffic, duplicated device completions, producer crashes,
or multiple simultaneous publications in different slots. Model those
separately before generalizing the result.
