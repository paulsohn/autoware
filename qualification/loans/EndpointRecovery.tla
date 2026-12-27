------------------------- MODULE EndpointRecovery -------------------------
EXTENDS Naturals

\* Project the pool onto one slot. Reader numbers are stable endpoint names.
\* Every reuse of that slot increments a bounded generation within a cycle.
CONSTANTS ReaderCount, Generations, Epochs, Policy, Channel, Recovery
ASSUME /\ ReaderCount \in Nat \ {0}
       /\ Generations \in Nat \ {0}
       /\ Epochs \in Nat \ {0}
       /\ Policy \in {"generation", "tag", "current", "peer", "fenced"}
       /\ Channel \in {"direct", "delay", "duplicate"}
       /\ Recovery \in {"quiesce", "trustExit", "eventOnly"}

Readers == 1..ReaderCount
Epoch == 0..(Epochs - 1)
None == <<0, 0, 0>>

\* cpu records real obligations (queued or borrowed). pins is the
\* provider's independent ledger. A release can be in transit between them.
VARIABLES status, epoch, generation, busy, cpu, pins, packet, device, stopping, waiting
vars == <<status, epoch, generation, busy, cpu, pins, packet, device, stopping, waiting>>

Live == {r \in Readers : status[r] = "live"}
Devices == {r \in Readers : device[r] # "idle"}
Tag(r) == <<r, epoch[r], generation>>

Init ==
    /\ status = [r \in Readers |-> "live"]
    /\ epoch = [r \in Readers |-> 0]
    /\ generation = 0
    /\ busy = FALSE
    /\ cpu = {}
    /\ pins = {}
    /\ packet = None
    /\ device = [r \in Readers |-> "idle"]
    /\ stopping = FALSE
    /\ waiting = {}

Publish(targets) ==
    /\ ~stopping /\ ~busy /\ generation < Generations
    /\ targets \subseteq Live
    /\ generation' = generation + 1
    /\ busy' = TRUE
    /\ cpu' = targets /\ pins' = targets
    /\ UNCHANGED <<status, epoch, packet, device, stopping, waiting>>

\* At the wrap boundary publication is closed. An ordered transport marker
\* must follow every outstanding release for the endpoint, including messages
\* from earlier incarnations. A client cannot implement this by polling.
AtWrap == ~busy /\ generation = Generations

Acknowledge(r) ==
    /\ ~stopping /\ AtWrap /\ r \in waiting
    /\ Policy # "peer" \/ r \in Live
    /\ packet[1] # r \/ (Policy = "current" /\ packet[2] # epoch[r])
    /\ waiting' = waiting \ {r}
    /\ UNCHANGED <<status, epoch, generation, busy, cpu, pins, packet, device, stopping>>

Wrap ==
    /\ ~stopping /\ AtWrap /\ waiting = {}
    /\ generation' = 0
    /\ UNCHANGED <<status, epoch, busy, cpu, pins, packet, device, stopping, waiting>>

\* A single arbitrarily delayed packet can coexist with immediate releases.
\* Delay holds the original. Duplicate processes one copy immediately.
Return(r, mode) ==
    /\ r \in (cpu \cap Live)
    /\ mode = "now" \/ (~stopping /\ packet = None)
    /\ mode # "delay" \/ Channel # "direct"
    /\ mode # "duplicate" \/ Channel = "duplicate"
    /\ cpu' = cpu \ {r}
    /\ pins' = IF mode = "delay" THEN pins ELSE pins \ {r}
    /\ packet' = IF mode = "now" THEN packet ELSE Tag(r)
    /\ UNCHANGED <<status, epoch, generation, busy, device, stopping, waiting>>

Deliver ==
    /\ packet # None
    /\ LET r == packet[1]
           match == packet[3] = generation /\
                    (Policy = "generation" \/ packet[2] = epoch[r])
       IN pins' = IF match THEN pins \ {r} ELSE pins
    /\ packet' = None
    /\ UNCHANGED <<status, epoch, generation, busy, cpu, device, stopping, waiting>>

Crash(r) ==
    /\ ~stopping /\ r \in Live
    /\ status' = [status EXCEPT ![r] = "dead"]
    /\ UNCHANGED <<epoch, generation, busy, cpu, pins, packet, device, stopping, waiting>>

\* Confirmation of death retires CPU access, but says nothing about work
\* submitted before the process could register its completion event.
Reap(r) ==
    /\ status[r] = "dead"
    /\ status' = [status EXCEPT ![r] = "reaped"]
    /\ cpu' = cpu \ {r}
    /\ pins' = pins \ {r}
    /\ device' = IF device[r] = "submitted"
                 THEN [device EXCEPT ![r] = "orphan"] ELSE device
    /\ UNCHANGED <<epoch, generation, busy, packet, stopping, waiting>>

Restart(r) ==
    /\ ~stopping /\ status[r] = "reaped"
    /\ status' = [status EXCEPT ![r] = "live"]
    /\ epoch' = [epoch EXCEPT ![r] = (@ + 1) % Epochs]
    /\ UNCHANGED <<generation, busy, cpu, pins, packet, device, stopping, waiting>>

\* A provider-visible reservation exists by the time the device can read.
\* The completion event may be registered later. Device state belongs to
\* this slot, even when the original endpoint name has been reused.
Submit(r) ==
    /\ ~stopping /\ r \in (cpu \cap Live) /\ device[r] = "idle"
    /\ device' = [device EXCEPT ![r] = "submitted"]
    /\ UNCHANGED <<status, epoch, generation, busy, cpu, pins, packet, stopping, waiting>>

RegisterEvent(r) ==
    /\ r \in Live /\ device[r] = "submitted"
    /\ device' = [device EXCEPT ![r] = "tracked"]
    /\ UNCHANGED <<status, epoch, generation, busy, cpu, pins, packet, stopping, waiting>>

Complete(r) ==
    /\ device[r] = "tracked"
    /\ device' = [device EXCEPT ![r] = "idle"]
    /\ UNCHANGED <<status, epoch, generation, busy, cpu, pins, packet, stopping, waiting>>

\* Requires independent provider evidence that the old work can no longer
\* touch this allocation. No device API is assumed to implement this yet.
ConfirmQuiescence(r) ==
    /\ Recovery = "quiesce" /\ device[r] = "orphan"
    /\ device' = [device EXCEPT ![r] = "idle"]
    /\ UNCHANGED <<status, epoch, generation, busy, cpu, pins, packet, stopping, waiting>>

Recycle ==
    /\ busy /\ pins = {}
    /\ \A r \in Devices : Recovery = "trustExit" /\ device[r] = "orphan"
    /\ busy' = FALSE
    /\ waiting' = IF generation = Generations /\ Policy \in {"current", "peer", "fenced"}
                  THEN Readers ELSE {}
    /\ UNCHANGED <<status, epoch, generation, cpu, pins, packet, device, stopping>>

Stop ==
    /\ ~stopping
    /\ stopping' = TRUE
    /\ UNCHANGED <<status, epoch, generation, busy, cpu, pins, packet, device, waiting>>

Cleanup ==
    \/ Deliver
    \/ Recycle
    \/ \E r \in Readers :
         Reap(r) \/ Return(r, "now") \/ RegisterEvent(r) \/
         Complete(r) \/ ConfirmQuiescence(r)

\* A finite set of releases and acknowledgments can drain while publication
\* is closed. A dead peer need not restart. Shutdown never resets the counter.
FenceStep ==
    /\ ~stopping /\ AtWrap
    /\ Deliver \/ Wrap \/ \E r \in Readers : Acknowledge(r)

Next ==
    \/ \E targets \in (SUBSET Readers) \ {{}} : Publish(targets)
    \/ Wrap
    \/ \E r \in Readers : Acknowledge(r)
    \/ \E r \in Readers : Crash(r) \/ Restart(r) \/ Submit(r)
    \/ \E r \in Readers, mode \in {"delay", "duplicate"} : Return(r, mode)
    \/ Stop
    \/ Cleanup
    \/ stopping /\ UNCHANGED vars

\* No live reader can add work to an abandoned slot. Give service to
\* releases, completions and relevant reaps even during normal operation.
\* Reaping an unrelated, repeatedly restarting reader must not count.
Abandoned == busy /\ (cpu \cap Live) = {}
RetireStep ==
    /\ Abandoned
    /\ \/ Deliver
       \/ Recycle
       \/ \E r \in Readers :
            \/ (r \in pins \/ device[r] = "submitted") /\ Reap(r)
            \/ RegisterEvent(r) \/ Complete(r) \/ ConfirmQuiescence(r)

ShutdownOnly == Init /\ [][Next]_vars
                /\ WF_vars(stopping /\ Cleanup)
                /\ WF_vars(FenceStep)
Spec == ShutdownOnly /\ WF_vars(RetireStep)

TypeOK ==
    /\ status \in [Readers -> {"live", "dead", "reaped"}]
    /\ epoch \in [Readers -> Epoch]
    /\ generation \in 0..Generations
    /\ busy \in BOOLEAN /\ stopping \in BOOLEAN
    /\ cpu \subseteq Readers /\ pins \subseteq Readers
    /\ packet \in ({None} \cup (Readers \X Epoch \X (1..Generations)))
    /\ waiting \subseteq Readers
    /\ device \in [Readers -> {"idle", "submitted", "tracked", "orphan"}]

HostSafe == cpu \subseteq pins /\ (pins # {} => busy)
DeviceSafe == Devices # {} => busy
Accounting ==
    /\ \A r \in pins : status[r] # "reaped"
    /\ \A r \in (pins \ cpu) : packet = Tag(r)
    /\ (busy => generation > 0)
    /\ (waiting # {} => AtWrap)

Reclaims == Abandoned ~> ~busy
CanWrap == AtWrap ~> (generation = 0 \/ stopping)
Drains == stopping ~> (~busy /\ packet = None /\ \A r \in Readers : status[r] # "dead")
=============================================================================
