# Scoped allocation for dynamic publisher loans

> **Evidence correction.** The original measurements below used the stock
> driver and are excluded from pilot qualification. Use the [matched pilot
> replay](../matched/README.md) for conclusions. Compatibility mode is reserved
> for explicit comparisons with native Agnocast.

This is an isolated alternative to staging. The [RMW patch](loan.patch)
applies to the staged checkout. It borrows the generated object in shared
memory and closes the thread-local allocation scope before returning it.
A writer can opt in when filling dynamic members on any one thread.

```cpp
auto loan = publisher->borrow_loaned_message();
fill_shared([&] { fill_path(loan.get()); });
publisher->publish(std::move(loan));
```

The [test helper](experiment.hpp) uses agnocastlib directly. All allocations
on that thread during the callback can enter the pool. Keep unrelated work
outside it. The scope ends even if the callback throws. A worker can receive
a moved loan before filling it or after the callback has returned. The
publisher must stay alive and the application must give up access at publish.

The RMW checks storage at publish time. It traverses actual nested sequence
elements and strings and checks their combined address range against the
single contiguous writable pool. This assumes valid generated C++ objects
and standard contiguous containers. A mapping check cannot establish
object lifetime. Empty dynamic sequences and packed bool sequences fall
back to copying. A private nested allocation triggers a copy of the entire
message even if other fields are shared. Fixed layouts skip traversal.
The byte Buffer path is unchanged.

## Reproduce

Run the [staged comparison](../README.md#quick-comparison-of-dynamic-publisher-loans)
first. From the experiment root, with a fresh build/composition/scoped
directory and free domains 89 and 90, run

```bash
bash experiments/rmw-agnocast/audit-pilot2/scoped/replay.sh
```

The build uses the existing Lyrical container, sequential colcon Release
builds and memory guard. It runs the 27 contract tests, then 18 lifecycle
probes. The Path process checks the expected RMW, client and transport
libraries. The first three worker cases each move 60 loans to a fresh
thread for filling and publishing, verify all 64 poses in another process
and recheck the previous retained message.

- `worker` fills inside the scope. All three addresses must match.
- `replace` swaps in one private string at index 32 after leaving the
  scope. All three addresses must differ, including the unchanged last string.
- `private` fills without the helper. It must also take the copy path.

The timed comparison uses same-thread fill and publication. Four orders
balance launch position and immediate predecessor at each frequency.
`old` is the frozen RMW, `staged` is the correctness candidate, `scoped`
uses the alternative with the helper, and `plain` uses the same alternative
with the original application code. No native Agnocast arm. These tests
use stock 2.4.1 compatibility mode and do not qualify the integrated stack.

## Precompute the fields to inspect

After the first comparison, run

```bash
bash experiments/rmw-agnocast/audit-pilot2/scoped/planned.sh
```

The [second patch](planned.patch) is relative to the original staged
implementation, independent of the first patch. Build an allocation
inspection plan once per writer. Flatten scalar submessages into offsets
and keep array accessors for runtime lengths and nested element traversal.
For Path, this avoids walking every pose's timestamp, position and
orientation. Still check every frame ID and the current vector allocation.
The plan stores metadata only. Reusing a previous publication's pointer
checks would miss replacement between borrow and publish.

The second run starts with the RMW contract suite and the same three
cross-process worker cases on the new library. It reuses the existing
Path application binary. In the balanced order, `planned` replaces
`plain`. Compare arms within the same run because the host can change
speed between runs. Each sample file includes the three worker checks as
block zero. The summary excludes them and the first ten timed samples of
each launch. All metrics are in µs, grouped as median and p95 for fill,
publish, publish-to-callback and construction-to-callback. The latter two
intervals overlap the publish call. The paired summaries compare four
launches per arm and frequency.

### First comparison

[Samples](first.csv) and [summary](first.txt). The full traversal preserved
shared addresses in all scoped cases. However, the median of paired publish
call differences from the original loan was +6.38 µs at 10 Hz and +7.98 µs
at 50 Hz. Without opting into scoped fill, a private Path required a copy
and the median publish call took 28.71 and 21.92 µs respectively, compared
with 25.45 and 17.69 µs for staging. Requiring users to opt in to get the
benefit also adds a dependency on the allocation helper.

### Second comparison

[Samples](planned.csv) and [summary](planned.txt). Both alternative builds
passed 27/27 RMW scenarios. Each passed 180 worker deliveries and 1,920
same-thread deliveries with the expected addresses and content. Each table
cell pools 200 warmed samples, in µs, median/p95.

| RMW loan | Publish 10 Hz | Publish 50 Hz | Start to callback 10 Hz | Start to callback 50 Hz |
|---|---:|---:|---:|---:|
| Frozen | 16.26/28.58 | 9.63/13.81 | 73.23/130.95 | 48.07/67.72 |
| Staged | 26.15/45.99 | 19.04/45.82 | 86.27/143.53 | 57.90/101.13 |
| Scoped, full traversal | 23.51/42.16 | 15.95/29.71 | 83.38/149.21 | 59.05/92.32 |
| Scoped, planned traversal | 19.90/35.04 | 10.54/15.93 | 77.18/130.89 | 51.14/69.09 |

Precomputation with scoped fill improved median publish time over staging
in all eight pairs. The median paired savings were 5.84 µs at 10 Hz and
7.82 µs at 50 Hz. Construction-to-callback medians improved in five
pairs. The pooled results are encouraging, but individual launch tails
vary substantially. Do not infer a speedup for other message layouts,
unmodified callers or native Agnocast. The unchanged caller used full
inspection in the first run. A planned-inspection fallback cost comparison
remains open. Keep this as an experimental opt-in pending API review and
integrated validation.
