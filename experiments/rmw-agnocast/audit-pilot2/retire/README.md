# Who releases the last subscription owner?

Run from the experiment root with the candidate from cafc8fa59, the matched
pilot driver and domain 89 free. The prototype lives under build/composition.

```bash
BASELINE=1 bash experiments/rmw-agnocast/audit-pilot2/retire/run.sh candidate
bash experiments/rmw-agnocast/audit-pilot2/retire/build.sh
bash experiments/rmw-agnocast/audit-pilot2/retire/run.sh self-retire
```

The [probe](check.cpp) checks the loaded libraries, then runs each scenario
in a separate process. The two initial modes are a background reader and
an opt-in direct reader. Registering a notification starts a worker even
on a direct reader. The driver, hook and ROS overlays remain the same.

## Two kinds of callback

A subscription callback receives a message on an executor thread. The
single, multi and events cases release the application's subscription
pointer in that callback. The executor still owns the subscription during
dispatch. Each case checks the loan address, payload, expired wrapper
and handle, and removal of the graph match after executor cleanup.
The multi-threaded and EventsCBG executors each use two threads.

A low-level notification receives a count on the middleware worker.
The last case locks a weak subscription reference in this notification.
A barrier makes the application relinquish its reference before the
notification drops its copy. This models an ownership race. Do not
block a middleware callback like this in application code. The raw case
registers through rcl with externally owned callback storage. The batch
case queues eight additional publications during the first notification
and drops the owner during the second.

In the installed build, Reader destruction calls TransportReader::stop.
The receiving thread then tries to join itself. The initial runs aborted
with Resource deadlock avoided. The replay translates that specific
uncaught system error into exit 86 in the test process. The runner checks
the expected status and rejects unrelated failures or timeouts.

## Controls

- Pin keeps an extra rcl handle on the main thread until the callback
  releases its copy of the wrapper. Clear keeps the wrapper itself alive,
  starts unregistration on another thread and removes the node from the
  executor. Shutdown adds a context shutdown during this overlap.
- Retain keeps a shared callback argument after the wrapper and executor
  have been destroyed. It sends 32 groups of eight more samples per
  subscription. The worker is allowed to drain each group before the next.
  The test inspects admission and queue depth under the context mutex,
  verifies the original payload and checks cleanup after final release.

The [deferred cleanup prototype](defer.patch) intercepts destruction
from the receive worker, skips remaining admissions and lets that worker
finish its current receive before releasing its own reader. Simply
skipping join would leave active receive frames referring to a destroyed
reader. The prototype changes when cleanup completes and uses a detached
thread for the final deletion. It does not establish a lifetime barrier
for context teardown or unloading the middleware library.

## Results and recommendation

[Final replay](results.txt) with the matched pilot driver. Counts span both
initial reader modes. A process exits on its first self-join failure.

| Scenario | Installed | Deferred prototype |
|---|---:|---:|
| Executor callback drops subscription | 120/120 | 120/120 |
| Clear overlaps active notification and node removal | 40/40 | 40/40 |
| Clear with context shutdown | 2/2 | 2/2 |
| Pin rcl handle through notification | 40/40 | 40/40 |
| Notification drops last owner, raw / rclcpp / queued batch | 6 processes terminated | 120/120 |

Both builds admitted 5,120 subsequent samples across 20 retained background
readers. Each pending queue stayed at depth eight at the final observation.
Direct readers admitted zero without a waiter. Each graph match lasted
through retention and disappeared after release. This finite run shows
continued work while the loan is held. It does not establish a leak.

Keep a strong owner outside the low-level notification. Ask that owner
to clear the callback and release the subscription on its own thread.
The notification must return without waiting for the owner to finish.
This avoids final destruction on the receive worker. The ordinary
executor callback does not require this workaround in the tested cases.

The prototype passed all 29 middleware tests. Keep it experimental until
the final cleanup can be joined before context and library teardown.
The installed rmw.h marks destruction as non-thread-safe. The tests
exercise controlled ownership transfer, not concurrent raw handle use.

## Joining workers before context finalization

After the commands above, run the following from the same checkout.
The installed package stays unchanged. The probe builds against the
private headers of each corresponding overlay.

```bash
bash experiments/rmw-agnocast/audit-pilot2/retire/join.sh
bash experiments/rmw-agnocast/audit-pilot2/retire/run.sh retire-join
bash experiments/rmw-agnocast/audit-pilot2/retire/slot.sh
bash experiments/rmw-agnocast/audit-pilot2/retire/run.sh retire-slot
bash experiments/rmw-agnocast/audit-pilot2/retire/group.sh
```

The [barrier test](barrier.cpp) uses independent publisher and subscriber
contexts. The first notification destroys its subscription and then waits
on a promise. Another subscription in the same context must disappear
from the graph while that callback is still blocked. Half of the trials
call rmw_shutdown from the first notification. The others do so from the
main thread. Shutdown signals that work should stop. The join belongs in
rmw_context_fini so the callback can still return.

A separate thread calls rmw_context_fini. We observe whether it is still
pending after 20 ms, release the callback and require completion within
two seconds. Each iteration checks graph matches, task count and descriptor
count against baseline. The [group test](group/check.cpp) also releases
16 workers together in each of 20 contexts. Its second case uses only a
KEEP_ALL loss event with a one-sample transient history limit.

[Results](join-results.txt) on the matched stack

| Check | Detached | [Cleanup thread](join.patch) | [Thread handoff](slot.patch) |
|---|---:|---:|---:|
| Finalization waited for callback | 0/40 | 40/40 | 40/40 |
| Independent peer retired | 40/40 | 40/40 | 40/40 |
| Last-owner cases | 120/120 | 120/120 | 120/120 |
| Simultaneous releases | — | 320/320 | 320/320 |
| Message-loss callback | — | First reader stranded | 20/20 |
| Middleware tests | 29/29 | 29/29 | 29/29 |

The cleanup thread starts on the first new-message callback registration.
A loss-only callback bypasses that registration. The probe detects the
remaining match after two seconds and exits 4 before finalization. The
runner checks for that specific result.

Prefer the thread handoff for further review. The worker records pending
retirement before returning from destruction, stops admitting further
samples, then moves its own thread handle out before deleting the reader.
Under a context mutex it exchanges that handle for the preceding worker's
handle. It joins the predecessor outside the lock. Finalization waits for
all handoffs and joins the last worker. No extra cleanup thread is needed.
One completed thread can retain its join resources per affected context
until the next handoff or finalization.

Both joinable variants reject finalization from the retiring worker itself.
A raw RMW caller successfully retried on another thread in both reader
modes. This does not establish automatic retry by rcl. The local
rcl/src/rcl/context.c cleanup path warns about possible leakage on RMW
finalization failure. Keep the final context owner outside the notification.
The probes did not exercise unloading a shared library or prove freedom
from races. No performance comparison was run.

## Final context owner in the notification

Use the slot build above as the control. The new overlay starts from the same
unmodified package. Run one script at a time.

```bash
bash experiments/rmw-agnocast/audit-pilot2/retire/context.sh retire-slot
bash experiments/rmw-agnocast/audit-pilot2/retire/final.sh
bash experiments/rmw-agnocast/audit-pilot2/retire/context.sh retire-final
bash experiments/rmw-agnocast/audit-pilot2/retire/run.sh retire-final
bash experiments/rmw-agnocast/audit-pilot2/retire/group.sh retire-final
bash experiments/rmw-agnocast/audit-pilot2/retire/loader.sh retire-final
```

The [context probe](context/check.cpp) keeps the sender on a separate
context. Each receiver drops its subscription and node and shuts down
from a low-level notification. Only the location of finalization changes.
A weak reference observes the private graph cache without extending its
lifetime. The probe also checks graph matches, tasks and descriptors.
The rcl error counter applies only to the C API.

[Results](final-results.txt) across both initial reader modes, 20 trials per cell

| Final owner | Slot control, live caches / extra descriptors | [Deferred finalization](final.patch), live caches / extra descriptors |
|---|---:|---:|
| rcl external | 0 / 0 | 0 / 0 |
| rcl inline | 20 / 0 | 0 / 0 |
| rclcpp external | 0 / 0 | 0 / 0 |
| rclcpp inline | 20 / 20 | 0 / 0 |

The slot control failed rcl_context_fini in every inline C trial. The
rcl cleanup path had already cleared the handle. Calling again returned
success but left the cache alive. The rclcpp context deleter logged the
failure and released the wrapper. Applications cannot rely on retry here.

In the new candidate the public handle and options are finalized immediately.
If the caller is itself retiring, the last retiring worker deletes the
private context after all affected readers are gone. It hands its own
joinable thread to a process-wide slot. The next such worker joins its
predecessor. Normal process exit drains the last slot. A blocked callback
can therefore delay exit. This design keeps one completed thread handle
process-wide in addition to the ordinary per-context slots. It starts
no additional worker.

All 29 middleware tests, 120 last-owner trials, 320 simultaneous releases
in groups of 16 and 20 loss-only notifications passed. External finalization
waited in 40/40 trials. In both initial modes a second blocked reader
outlived the finalizing reader and completed cleanup when released.

The [loader test](loader/check.cpp) uses a receiver linked against the
RMW API with an explicit library handle. A receiver linked with rclcpp
already had the implementation loaded at entry, invalidating that control.
A separate publisher waits for callback registration. RTLD_NOLOAD showed
that both empty and ordinary receiver controls unloaded. In 10/10 inline
trials the library stayed resident after dlclose and the task count returned
to baseline. In 10 more trials a process exit handler released the blocked
callback and an earlier handler observed it had returned. The first
self-finalization pins the RMW library until process exit via RTLD_NODELETE.
This does not protect application plugins or their callback storage.
The tests cover orderly exit from the main thread. They do not establish
safety for arbitrary concurrent plugin teardown or exit from a callback.

## Adopted reader cleanup and service delivery

The current source includes final.patch. The earlier overlay scripts and
BASELINE=1 measurements require the pre-adoption sources at cafc8fa59.
For the adopted replay use the current candidate build on the matched
driver, with domain 89 free. Run from the experiment root.

```bash
bash experiments/rmw-agnocast/audit-pilot2/retire/run.sh candidate
bash experiments/rmw-agnocast/audit-pilot2/retire/context.sh candidate
bash experiments/rmw-agnocast/audit-pilot2/retire/group.sh candidate
bash experiments/rmw-agnocast/audit-pilot2/retire/loader.sh candidate
bash experiments/rmw-agnocast/audit-pilot2/retire/rpc.sh
bash experiments/rmw-agnocast/audit-pilot2/retire/delivery.sh
```

[Adopted replay](adopted.txt) covers both reader modes. The package suite
now includes retirement and retirement_direct. Their callback invokes an
externally stored function. The first test version read captures from a
subscription-owned function after resetting the subscription and crashed
in both modes. Middleware lifetime management cannot keep those captures
alive. The corrected versions each passed 15 consecutive runs and the full
31-test suite. The context, group, barrier and loader results reproduced.

The [raw service probe](rpc/check.cpp) takes the request and response
inside their respective notifications. After one warmup it recreated the
same service and client 100 times. Waiting for the response to be taken
before retiring the service passed with both inline and external destruction.
Task and descriptor counts returned to baseline each time. Immediate inline
destruction missed the first reply. The unsynchronized external control
passed 100 times. These modes race client acquisition. Exit 4 records a
missing response and is accepted only in the immediate diagnostic cases.

The [two-process probe](rpc/delivery.py) removes the scheduling ambiguity.
A normal single-threaded rclcpp executor sends the response. The harness
stops only the child client after the server receives its request and
confirms the stop before allowing the response. The server process stays
alive through the client result. The application takes the reply only
after service removal in every case except the first.

| When the service is destroyed | Delivered | Client notification |
|---|---:|---:|
| After application take | 10/10 | 10/10 |
| After client notification, before take | 10/10 | 10/10 |
| Immediately, before client resumes | 0/10 | 0/10 |
| After 200 ms, still before client resumes | 0/10 | 0/10 |

The client waits 500 ms after resumption. The test records timeouts and
does not establish a general loss rate. Rpc destruction drops its reply
writers. The driver's remove_publisher returns unreferenced entries for
reclamation. An acquired loan survives that operation. Callback retirement
cannot preserve a reply which has no reader reference yet. This also
reproduces with service destruction outside the notification.

Keep the server alive until the client confirms completion if the last
reply matters. The notification marker here is a test synchronization
point. It is not a server-visible acknowledgment in ROS. A general
middleware guarantee would need bounded pending-delivery tracking and a
policy for disconnected clients. Avoid sleeping in the destructor.
