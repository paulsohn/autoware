------------------------- MODULE ConnectionLoans -------------------------
EXTENDS Naturals, FiniteSets, Sequences

\* One publisher segment. Reader numbers are reusable service indices.
\* member is the registered port. owner is the port whose connection the
\* publisher still holds. Zero means absent. Two names suffice to tell
\* a replacement from an unretired port at the same index.
CONSTANTS ReaderCount, OffsetCount, Fault
ASSUME /\ ReaderCount \in Nat \ {0}
       /\ OffsetCount \in Nat \ {0}
       /\ Fault \in {"none", "carry", "duplicate", "evict", "forget"}

Readers == 1..ReaderCount
Offsets == 1..OffsetCount
Ports == 0..2

\* queued is a depth-one submission queue. held contains borrowed offsets.
\* done is a FIFO of returned offsets. used and refs are updated by the
\* sender independently of the positions from which we check accounting.
VARIABLES member, owner, dead, queued, held, done, used, refs, stopping
vars == <<member, owner, dead, queued, held, done, used, refs, stopping>>

Init ==
    /\ member = [r \in Readers |-> 1]
    /\ owner = member
    /\ dead = {}
    /\ queued = [r \in Readers |-> 0]
    /\ held = [r \in Readers |-> {}]
    /\ done = [r \in Readers |-> <<>>]
    /\ used = [r \in Readers |-> {}]
    /\ refs = [o \in Offsets |-> 0]
    /\ stopping = FALSE

Connected == {r \in Readers : member[r] # 0 /\ member[r] = owner[r]}
Live == Connected \ dead
Pending(r) == {done[r][i] : i \in DOMAIN done[r]}
Access(r) == held[r] \cup ({queued[r]} \ {0})

\* A send may still target a crashed reader before death is detected.
\* Safe overflow retires just the displaced queue entry for each recipient.
Send(o, targets) ==
    /\ ~stopping /\ refs[o] = 0 /\ targets \subseteq Connected
    /\ queued' = [r \in Readers |-> IF r \in targets THEN o ELSE queued[r]]
    /\ used' = [r \in Readers |->
         IF r \in targets THEN (used[r] \ {queued[r]}) \cup {o} ELSE used[r]]
    /\ refs' = [k \in Offsets |->
         LET evicted == {r \in targets : queued[r] = k}
         IN IF k = o THEN Cardinality(targets)
            ELSE IF Fault = "evict" /\ evicted # {} THEN 0
            ELSE refs[k] - Cardinality(evicted)]
    /\ UNCHANGED <<member, owner, dead, held, done, stopping>>

Take(r) ==
    /\ r \in Live /\ queued[r] # 0
    /\ held' = [held EXCEPT ![r] = @ \cup {queued[r]}]
    /\ queued' = [queued EXCEPT ![r] = 0]
    /\ UNCHANGED <<member, owner, dead, done, used, refs, stopping>>

\* Dropping a sample transfers its obligation to the completion queue.
\* A negative control puts a second copy behind the real return.
Return(r, o) ==
    /\ r \in Live /\ o \in held[r]
    /\ held' = [held EXCEPT ![r] = @ \ {o}]
    /\ done' = [done EXCEPT ![r] =
         IF Fault = "duplicate" THEN @ \o <<o, o>> ELSE Append(@, o)]
    /\ UNCHANGED <<member, owner, dead, queued, used, refs, stopping>>

\* An invalid offset never decrements refs. Membership alone cannot
\* distinguish two successive uses of the same offset.
Collect(r) ==
    /\ done[r] # <<>>
    /\ LET o == Head(done[r])
       IN /\ done' = [done EXCEPT ![r] = Tail(@)]
          /\ used' = [used EXCEPT ![r] = @ \ {o}]
          /\ refs' = IF o \in used[r] THEN [refs EXCEPT ![o] = @ - 1] ELSE refs
    /\ UNCHANGED <<member, owner, dead, queued, held, stopping>>

Crash(r) ==
    /\ ~stopping /\ member[r] # 0 /\ r \notin dead
    /\ dead' = dead \cup {r}
    /\ UNCHANGED <<member, owner, queued, held, done, used, refs, stopping>>

\* Reaping changes service membership only. The sender may still have
\* every outstanding offset, including queued and uncollected samples.
Reap(r) ==
    /\ r \in dead
    /\ member' = [member EXCEPT ![r] = 0]
    /\ dead' = dead \ {r}
    /\ UNCHANGED <<owner, queued, held, done, used, refs, stopping>>

Leave(r) ==
    /\ ~stopping /\ r \in Live /\ held[r] = {}
    /\ member' = [member EXCEPT ![r] = 0]
    /\ UNCHANGED <<owner, dead, queued, held, done, used, refs, stopping>>

Join(r) ==
    /\ ~stopping /\ member[r] = 0
    /\ member' = [member EXCEPT ![r] = IF owner[r] = 1 THEN 2 ELSE 1]
    /\ UNCHANGED <<owner, dead, queued, held, done, used, refs, stopping>>

\* A replacement can arrive between Reap and Refresh. Retire the entire
\* old connection before attaching the new one. No cooperation from the
\* old port is required. Its queue is unreachable after this step.
Refresh(r) ==
    /\ owner[r] # member[r]
    /\ owner' = [owner EXCEPT ![r] = member[r]]
    /\ refs' = [o \in Offsets |->
         IF o \in used[r] /\ ~(Fault = "forget" /\ o \in held[r])
         THEN refs[o] - 1 ELSE refs[o]]
    /\ used' = [used EXCEPT ![r] = {}]
    /\ queued' = [queued EXCEPT ![r] = 0]
    /\ held' = [held EXCEPT ![r] = {}]
    /\ done' = IF Fault = "carry" /\ member[r] # 0
               THEN done ELSE [done EXCEPT ![r] = <<>>]
    /\ UNCHANGED <<member, dead, stopping>>

Stop ==
    /\ ~stopping
    /\ stopping' = TRUE
    /\ UNCHANGED <<member, owner, dead, queued, held, done, used, refs>>

Consume(r) == Take(r) \/ \E o \in Offsets : Return(r, o)
Next ==
    \/ \E o \in Offsets, targets \in (SUBSET Readers) \ {{}} : Send(o, targets)
    \/ \E r \in Readers :
          Consume(r) \/ Collect(r) \/ Crash(r) \/ Reap(r) \/
          Leave(r) \/ Join(r) \/ Refresh(r)
    \/ Stop
    \/ stopping /\ UNCHANGED vars

\* Service is independent per port. Shutdown additionally assumes that
\* surviving readers finish their work. A live reader may otherwise hold
\* a sample indefinitely.
Base == Init /\ [][Next]_vars
        /\ \A r \in Readers : WF_vars(stopping /\ Consume(r))
Monitor == \A r \in Readers : WF_vars(Reap(r))
Updater == \A r \in Readers : WF_vars(Refresh(r))
Collector == \A r \in Readers : WF_vars(Collect(r))
Spec == Base /\ Monitor /\ Updater /\ Collector
NoMonitor == Base /\ Updater /\ Collector
NoRefresh == Base /\ Monitor /\ Collector
NoCollect == Base /\ Monitor /\ Updater

TypeOK ==
    /\ member \in [Readers -> Ports] /\ owner \in [Readers -> Ports]
    /\ dead \subseteq {r \in Readers : member[r] # 0}
    /\ queued \in [Readers -> 0..OffsetCount]
    /\ held \in [Readers -> SUBSET Offsets]
    /\ used \in [Readers -> SUBSET Offsets]
    /\ refs \in [Offsets -> 0..ReaderCount]
    /\ stopping \in BOOLEAN
    /\ \A r \in Readers : done[r] \in Seq(Offsets)

\* Check both the reader's own reservation and physical storage protection.
ReaderSafe == \A r \in Readers :
    /\ Access(r) \subseteq used[r]
    /\ \A o \in Access(r) : refs[o] > 0

Accounting ==
    /\ \A o \in Offsets : refs[o] = Cardinality({r \in Readers : o \in used[r]})
    /\ \A r \in Readers :
         /\ owner[r] = 0 => used[r] = {}
         /\ used[r] = Access(r) \cup Pending(r)
         /\ Cardinality(used[r]) = Cardinality(held[r]) + Len(done[r]) +
                                    (IF queued[r] = 0 THEN 0 ELSE 1)

Reaped == \A r \in Readers : (r \in dead) ~> (r \notin dead)
Retired == \A r \in Readers, p \in {1, 2} :
    (owner[r] = p /\ member[r] # p) ~> (owner[r] # p)
Collected == \A r \in Readers, o \in Offsets :
    (o \in Pending(r)) ~> (o \notin used[r])
Drains == stopping ~> (dead = {} /\ owner = member /\ \A o \in Offsets : refs[o] = 0)
=============================================================================
