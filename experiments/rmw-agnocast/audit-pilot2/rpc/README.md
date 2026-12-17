# Service match counts during endpoint churn

Run `bash experiments/rmw-agnocast/audit-pilot2/rpc/run.sh` after the
candidate build on the matched driver with domain 89 free.

A long-lived client checked readiness before creation, during service
availability and after destruction. Each server lifetime also included
two successive temporary clients. Sending the second response made the
server check whether the first response publisher still had a subscriber.
All 100 cycles and 200 request/reply checks [passed](results.txt).

The driver returns zero matches on a missing topic. Its count handlers
can still reject bad arguments or fail copying the result. The transport
currently exits on an ioctl error. Ordinary disappearance did not trigger
that path. No count errors were injected. If this path becomes recoverable,
distinguish an unavailable count from zero matches, keep existing reply
routes on uncertainty and propagate the error from service readiness.
