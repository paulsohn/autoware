# Which connection owns a returned offset?

**Keep a return with the connection that issued the loan.** A service
index can be reused while the sender still owns a queue for the old
reader. Two publishers can also issue the same offset in different
segments. Resolving a return through the current occupant of the index
can therefore retire an unrelated sample.

These two small TLA+ models follow the [iceoryx2 source review and IPC
replay](PROVIDERS.md). They check protocol rules under explicit assumptions.
The negative controls deliberately break those rules. They describe
hypothetical designs and make no claim that iceoryx2 exhibits those faults.

## One publisher, replaceable readers

[ConnectionLoans](ConnectionLoans.tla) keeps two identities per service
index. `member` is the port registered with the service. `owner` is the
reader port for which the sender still holds a connection. Each index uses
two abstract port names plus zero for absence. A newly registered port
must differ from the old connection's owner until that connection is gone.

For each connection, an outstanding offset is in exactly one position.

| Position | How it leaves |
|---|---|
| Depth-one submission queue | Take transfers it to the reader. Overflow releases only this connection's displaced offset. |
| Borrowed by the reader | The reader drops the sample and appends its offset to a FIFO of completions. |
| Completion waiting at the sender | Collection removes the offset from the outstanding set and decrements the segment reference count. |

The `used` set tracks all three positions independently of the queues.
An offset is available for a new send only when its segment count `refs`
is zero. One send can target several readers. `ReaderSafe` checks each
queued or borrowed offset against its own connection and the segment.
`Accounting` compares the outstanding set and its size with the three
positions, then recomputes each reference count across connections.

A crash stops reader actions. Until cleanup, a sender can still send to
the dead port. Reaping removes its membership. The sender can collect old
returns before refresh. On refresh it releases every remaining member of
the old outstanding set once and discards the old queues. A replacement
may have registered in the meantime. Its first sample starts with an
empty connection even if the sender never saw the vacancy.

Weak fairness of three distinct actions per index supports three progress
claims during operation. A dead reader is eventually reaped, an outdated
connection is eventually retired, and a returned offset eventually leaves
the outstanding set through collection or retirement. During shutdown we
also assume surviving readers finish their work. Only then must the model
drain. No progress bound applies to a live reader holding a sample.

## One reader, replaceable publishers

[PublisherRestart](PublisherRestart.tla) uses a single numerical offset
in each of two segments. A set of publisher origins therefore identifies
the outstanding loans. The model combines publisher departure and
observation of its replacement in one action. It permits holding both
samples at once. A return goes to the original connection. The old
publisher can no longer collect. The reader can discard that connection
and its pending completions once no queued or borrowed sample needs it.

`MappingSafe` requires every queued or borrowed origin to remain mapped
and reserved. The model keeps an old name unavailable until retirement.
With both mappings occupied another replacement must wait. This admission rule leaves the
implementation's expired connection buffer overflow policy outside the
model.

## Checks and results

Run `bash qualification/loans/check` using the [shared setup](README.md#reproduce).
The runner saves configurations and complete traces. On 2026-12-27 TLC
completed the following searches with empty queues and no violations.

| Case | Bounds | Generated | Distinct |
|---|---|---:|---:|
| [connections](ConnectionLoans.cfg) | Two reader indices, two offsets | 262,431 | 51,538 |
| offsets | One reader index, three offsets | 4,669 | 1,366 |
| [publishers](PublisherRestart.cfg) | One reader, two origins, one offset each | 239 | 80 |

The two-reader search exercises shared offsets and overflow. Three offsets
allow a single connection to have a queued sample, a held sample and a
return in flight together. The publisher search permits the simultaneous
old and new borrows exercised by the IPC replay.

All ten negative controls failed the expected property. The runner omits
exact accounting in controls where an earlier bookkeeping failure would
hide the lifetime or progress failure.

| Control | What TLC exposed | Property |
|---|---|---|
| carry | An old completion survives connection replacement and clears the new reader's reservation. | ReaderSafe |
| repeatOffset | A duplicate clears a subsequent use of the offset on the same connection. | ReaderSafe |
| evict | Sending to both readers then overwriting just one queue frees the other reader's sample. | ReaderSafe |
| forget | Retirement skips a crashed reader's borrow and the segment count stays positive. | Drains |
| noMonitor | The dead reader stays registered. | Reaped |
| noRefresh | The sender keeps a departed reader's connection. | Retired |
| noCollect | A returned offset remains outstanding. | Collected |
| currentOrigin | The old sample's return releases the new publisher's queued sample. | MappingSafe |
| unmap | The receiver removes a retired segment during a borrow. | MappingSafe |
| waitForWriter | The receiver waits forever for a departed writer to collect a return. | Drains |

For example, `carry` needs just one index and one offset. Send, take and
return the offset. Let the reader leave normally before collection.
Register a replacement, refresh and send the same offset again. If refresh
kept the old completion, collection now finds a valid outstanding offset
and clears the replacement's pin. The reference design destroys that
queue with its connection. Within a single connection the design also
assumes one completion per borrow. Membership alone cannot detect a
duplicate once the same offset is outstanding again.

## Limits

The searches assume atomic actions, accurate death detection, stable
mapping identity while borrowed and exclusive ownership of each queue.
The reader model permits interleaving collection of individual returns
with sending. It abstracts queue capacity, synchronization inside a send
and the order of sender maintenance calls. The publisher model omits
the interval between death and detection. The models do not jointly
explore both sides crashing or simultaneous loss of the service itself.
They do not verify the provider source or establish device completion.

Use the [endpoint model](RECOVERY.md) for identity wrap and delayed
external packets. The connection models instead require retirement to
make every old return unreachable before reusing a name. For a new
transport, verify that condition and define what happens when the
retired connection buffer fills before relying on these results.
