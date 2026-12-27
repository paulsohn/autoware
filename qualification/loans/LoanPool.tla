---------------------------- MODULE LoanPool ----------------------------
EXTENDS Naturals, FiniteSets

CONSTANTS SlotCount, ReaderCount, WriterCount, Fault
ASSUME /\ SlotCount \in Nat \ {0}
       /\ ReaderCount \in Nat \ {0}
       /\ WriterCount \in 1..SlotCount
       /\ Fault \in {"none", "latePin", "earlyRelease", "skipWait"}

Slots == 1..SlotCount
Readers == 1..ReaderCount
Kinds == {"queue", "callback", "retained", "device"}
Empty == <<0, 0>>

\* Each reader has one position of each kind. A position holds a
\* descriptor, not the storage. A bit distinguishes successive uses.
VARIABLES phase, generation, producing, refs, handles, stopping
vars == <<phase, generation, producing, refs, handles, stopping>>

Init ==
    /\ phase = [s \in Slots |-> "free"]
    /\ generation = [s \in Slots |-> 0]
    /\ producing = {}
    /\ refs = [s \in Slots |-> 0]
    /\ handles = [k \in Kinds |-> [r \in Readers |-> Empty]]
    /\ stopping = FALSE

\* Faults change only the protocol. The checks below always count all
\* outstanding obligations, including a device read after callback return.
Pinned(k) ==
    /\ ~(Fault = "latePin" /\ k = "queue")
    /\ ~(Fault = "earlyRelease" /\ k = "device")

Reserve(s) ==
    /\ ~stopping
    /\ phase[s] = "free"
    /\ Cardinality({i \in Slots : phase[i] = "writing"}) < WriterCount
    /\ phase' = [phase EXCEPT ![s] = "writing"]
    /\ generation' = [generation EXCEPT ![s] = 1 - @]
    /\ UNCHANGED <<producing, refs, handles, stopping>>

\* Seal and publish to any nonempty subset. KEEP_LAST(1) overwrites just
\* those queue positions. Their old pins are released in the same step.
Publish(s, targets, async) ==
    /\ ~stopping
    /\ phase[s] = "writing"
    /\ phase' = [phase EXCEPT ![s] = "sealed"]
    /\ producing' = IF async THEN producing \cup {s} ELSE producing
    /\ handles' = [handles EXCEPT !["queue"] =
        [r \in Readers |-> IF r \in targets THEN <<s, generation[s]>>
                           ELSE handles["queue"][r]]]
    /\ refs' = IF Pinned("queue") THEN
          [i \in Slots |-> refs[i] + (IF i = s THEN Cardinality(targets) ELSE 0)
                          - Cardinality({r \in targets : handles["queue"][r][1] = i})]
        ELSE refs
    /\ UNCHANGED <<generation, stopping>>

\* Take exposes readable bytes, so producer completion must precede it.
\* In the correct protocol the queue pin simply becomes the callback pin.
Take(r) ==
    LET d == handles["queue"][r]
    IN  /\ ~stopping
        /\ d # Empty
        /\ handles["callback"][r] = Empty
        /\ Fault = "skipWait" \/ d[1] \notin producing
        /\ handles' = [handles EXCEPT !["queue"][r] = Empty, !["callback"][r] = d]
        /\ refs' = IF Pinned("queue") THEN refs
                   ELSE [refs EXCEPT ![d[1]] = @ + 1]
        /\ UNCHANGED <<phase, generation, producing, stopping>>

\* Retaining a sample or submitting an asynchronous device read adds
\* an independent obligation. Neither is ended by the callback returning.
Acquire(r, k) ==
    LET d == handles["callback"][r]
    IN  /\ ~stopping
        /\ d # Empty
        /\ handles[k][r] = Empty
        /\ handles' = [handles EXCEPT ![k][r] = d]
        /\ refs' = IF Pinned(k) THEN [refs EXCEPT ![d[1]] = @ + 1] ELSE refs
        /\ UNCHANGED <<phase, generation, producing, stopping>>

\* For a device position this action represents confirmed completion.
\* CPU handles can also be retired individually after confirmed owner death.
Release(r, k) ==
    LET d == handles[k][r]
    IN  /\ d # Empty
        /\ handles' = [handles EXCEPT ![k][r] = Empty]
        /\ refs' = IF Pinned(k) THEN [refs EXCEPT ![d[1]] = @ - 1] ELSE refs
        /\ UNCHANGED <<phase, generation, producing, stopping>>

FinishWrite(s) ==
    /\ s \in producing
    /\ producing' = producing \ {s}
    /\ UNCHANGED <<phase, generation, refs, handles, stopping>>

\* Cancellation assumes the writer has stopped accessing the allocation.
\* Once sealed, only the count and producer event authorize recycling.
Free(s) ==
    /\ phase[s] = "writing" \/
       (phase[s] = "sealed" /\ refs[s] = 0 /\ s \notin producing)
    /\ phase' = [phase EXCEPT ![s] = "free"]
    /\ UNCHANGED <<generation, producing, refs, handles, stopping>>

Stop ==
    /\ ~stopping
    /\ stopping' = TRUE
    /\ UNCHANGED <<phase, generation, producing, refs, handles>>

Work ==
    \/ \E s \in Slots : Reserve(s)
    \/ \E s \in Slots, targets \in (SUBSET Readers) \ {{}}, async \in BOOLEAN :
        Publish(s, targets, async)
    \/ \E r \in Readers : Take(r)
    \/ \E r \in Readers, k \in {"retained", "device"} : Acquire(r, k)

Cleanup ==
    \/ \E r \in Readers, k \in Kinds : Release(r, k)
    \/ \E s \in Slots : FinishWrite(s) \/ Free(s)

Idle == \A s \in Slots : phase[s] = "free"

Next ==
    \/ Work
    \/ Stop
    \/ Cleanup
    \/ stopping /\ Idle /\ UNCHANGED vars

\* After stopping, no new work enters. Every cleanup step then strictly
\* reduces the number of handles, pending writes or occupied slots.
UnfairSpec == Init /\ [][Next]_vars
Spec == UnfairSpec /\ WF_vars(stopping /\ Cleanup)
Drains == stopping ~> Idle

TypeOK ==
    /\ phase \in [Slots -> {"free", "writing", "sealed"}]
    /\ generation \in [Slots -> 0..1]
    /\ producing \subseteq Slots
    /\ refs \in [Slots -> 0..(ReaderCount * Cardinality(Kinds))]
    /\ handles \in [Kinds -> [Readers -> ({Empty} \cup (Slots \X (0..1)))]]
    /\ stopping \in BOOLEAN

Live(k) ==
    \A r \in Readers :
        LET d == handles[k][r]
        IN d # Empty => (phase[d[1]] = "sealed" /\ generation[d[1]] = d[2])

QueueSafe == Live("queue")
DeviceSafe == Live("device")
HostSafe == Live("callback") /\ Live("retained")
Ready ==
    \A r \in Readers, k \in Kinds \ {"queue"} :
        handles[k][r][1] \notin producing

\* Independently reconstruct the number of reservations from live handles.
Accounting ==
    /\ \A s \in producing : phase[s] = "sealed"
    /\ \A s \in Slots :
         refs[s] = Cardinality({p \in Kinds \X Readers :
                                  handles[p[1]][p[2]][1] = s})

=========================================================================
