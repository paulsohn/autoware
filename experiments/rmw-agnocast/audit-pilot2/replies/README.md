# Can a short grace period protect the final service reply?

This is a historical follow-up to the [service teardown probe](../retire/README.md).
Keep [the patch](window.patch) out of the middleware. It holds up to 32
retiring reply routes for 500 ms each. The driver can protect a sample once
a reader acquires it. Until then, removing its writer can discard it.

Use the matched Lyrical candidate overlay, pilot driver and free domain 89
from the earlier probe. Run from the experiment checkout. The build script
copies the middleware to an ignored build directory before applying the patch.

```bash
bash experiments/rmw-agnocast/audit-pilot2/replies/build.sh
bash experiments/rmw-agnocast/audit-pilot2/replies/run.sh
bash experiments/rmw-agnocast/audit-pilot2/replies/confirm.sh
```

The harness pauses the client after the request reaches the server and
resumes it at the selected point. [Recorded outcomes](results.txt) count a
reply only when the client receives it. Exit 4 means the client timed out.

| Client resumes | Original | Grace period |
|---|---:|---:|
| Before service removal, server waits for notification | 5/5 | 5/5 |
| Just after removal | 0/5 | 5/5 |
| 200 ms after removal | 0/5 | 5/5 |
| 800 ms after removal | 0/5 | 0/5 |
| After server process exit | 0/5 | 0/5 |

Rapid service recreation also saturated the window. Both versions timed
out in the immediate inline destruction case. A grace period shifts the
failure boundary and consumes resources without confirming delivery.

The separate application control keeps the service alive while waiting for
a receipt containing the reply token. A matching receipt confirms that the
client took the reply. A wrong token or a vanished client leaves the result
unknown. This requires application cooperation and cannot prove that the
client completed any subsequent work.
