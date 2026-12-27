------------------------- MODULE PublisherRestart -------------------------
EXTENDS Naturals

\* Receiver projection of the same protocol. One subscriber, one service
\* slot, two independent publisher segments each with the SAME offset.
\* A set of origins thus represents a set of (connection, offset) pairs.
CONSTANT Fault
ASSUME Fault \in {"none", "current", "unmap", "wait"}
Origins == {1, 2}

VARIABLES current, mapped, queued, held, done, used, stopping
vars == <<current, mapped, queued, held, done, used, stopping>>

Init ==
    /\ current = 1 /\ mapped = {1}
    /\ queued = {} /\ held = {} /\ done = {} /\ used = {}
    /\ stopping = FALSE

\* Abstract the end of a publisher and observation of its replacement
\* into one step. A name cannot be reused while its old mapping exists.
Replace(p) ==
    /\ ~stopping /\ p \notin mapped
    /\ current' = p /\ mapped' = mapped \cup {p}
    /\ UNCHANGED <<queued, held, done, used, stopping>>

Send ==
    /\ ~stopping /\ current \notin used
    /\ queued' = queued \cup {current}
    /\ used' = used \cup {current}
    /\ UNCHANGED <<current, mapped, held, done, stopping>>

Take(p) ==
    /\ p \in queued
    /\ queued' = queued \ {p}
    /\ held' = held \cup {p}
    /\ UNCHANGED <<current, mapped, done, used, stopping>>

Return(p) ==
    /\ p \in held
    /\ held' = held \ {p}
    /\ done' = done \cup {IF Fault = "current" THEN current ELSE p}
    /\ UNCHANGED <<current, mapped, queued, used, stopping>>

Collect ==
    /\ current \in done
    /\ done' = done \ {current}
    /\ used' = used \ {current}
    /\ UNCHANGED <<current, mapped, queued, held, stopping>>

\* A disconnected publisher cannot process completions. Once all local
\* access ends, the receiver can discard the connection and its queue.
Retire(p) ==
    /\ p \in mapped \ {current} /\ p \notin queued
    /\ Fault = "unmap" \/ p \notin held
    /\ Fault # "wait" \/ p \notin done
    /\ mapped' = mapped \ {p}
    /\ done' = done \ {p}
    /\ used' = used \ {p}
    /\ UNCHANGED <<current, queued, held, stopping>>

Stop ==
    /\ ~stopping /\ stopping' = TRUE
    /\ UNCHANGED <<current, mapped, queued, held, done, used>>

Cleanup == Collect \/ \E p \in Origins : Take(p) \/ Return(p) \/ Retire(p)
Next == Send \/ (\E p \in Origins : Replace(p)) \/ Cleanup \/ Stop
        \/ (stopping /\ UNCHANGED vars)
Spec == Init /\ [][Next]_vars /\ WF_vars(stopping /\ Cleanup)

TypeOK ==
    /\ current \in mapped /\ mapped \subseteq Origins /\ stopping \in BOOLEAN
    /\ queued \subseteq Origins /\ held \subseteq Origins
    /\ done \subseteq Origins /\ used \subseteq Origins
MappingSafe == queued \cup held \subseteq mapped \cap used
Accounting ==
    /\ used \subseteq mapped /\ used = queued \cup held \cup done
    /\ queued \cap held = {} /\ (queued \cup held) \cap done = {}
Drains == stopping ~> (mapped = {current} /\ used = {})
=============================================================================
