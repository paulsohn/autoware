# Native history admission experiment

This branch tests a transport primitive. The RMW still rejects KEEP_ALL writers.
Rebuild agnocastlib and its consumers together. For a native TypeErasedPublisher,
supply KEEP_ALL and a positive depth as the experimental sample budget.
The new command checks admission under the topic write lock before insertion.
An EAGAIN rejection consumes the attempted loan. Borrow again to retry once
readers have taken a batch. ENOSPC means transient history is full for this
writer's lifetime. A stock driver rejects the experimental command.

The cursor measures kernel receipt. An application can still overflow its
local queue. Late readers still have a finite depth, and ordinary publishers
can bypass admission. Admission scans reliable readers and unread entries
under the lock. Timing, mixed publishers, concurrent churn and resource
exhaustion need evaluation before considering adoption.

## Verification

Built the module against Ubuntu 7.0.0-43-generic headers with one job.
Built agnocastlib separately in the Clang 21 Release Lyrical overlay.
Compiled the ioctl test with assertions enabled from the repository root.

    g++ -static -std=c++17 -Isrc/core/agnocast/src/agnocastlib/include experiments/rmw-agnocast/native-history/history.cpp -o /tmp/history

In a disposable 512 MiB single-vCPU QEMU guest booted with the matching
kernel, mount devtmpfs, load the new module and run the static binary.
HISTORY PASS verified two writers sharing one reliable reader's three
slots, the first writer's own two-slot limit, retry after native receive,
and late replay of the first two retained samples after rejecting a third.
The guest exercised the ioctl directly. The modified C++ library was build
checked separately. The host continued using its stock module.
