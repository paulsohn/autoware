# Transport extraction decisions

Compare the 3.0.0 tag with the separate 2.4.1 release and Pilot 5
`b75c3b6`. The latter includes a private adaptation of the unmerged
memfd proposal. Comparing only upstream release tags misses that change.

| Area | Evidence in 3.0.0 | First implementation |
| --- | --- | --- |
| ROS compatibility | #1715–1718, #1730, #1741 | Build unchanged against Lyrical. Retire our native compatibility overlay. |
| Loans and tests | #1732–1736 include both publisher exception fixes, tf2 counter checks, shared memory diagnostics and the subscriber fixture | Retain the upstream implementation and tests. |
| Exit handling | #1605 and #1606 precede the release | Do not replay them. Test owner death separately from tracepoint teardown. |
| Isolation | #1705 and #1706 partition kernel tables and locks per IPC namespace | Keep upstream locks. Namespace partitioning does not establish the lifetime of a named pool or isolate a shared /dev/shm mount. |
| Pool allocation | The heaphook src tree is unchanged from 2.4.1. The package and version check changed. | Use the matching 3.0.0 binary. The hook needs libagnocast.so, initialize_agnocast and agnocast_get_borrowed_publisher_num. |
| Mapping | agnocast.cpp uses shm_open and an unlink daemon. No descriptor handoff in agnocast_ioctl_abi.h. | Keep named pools in the control. Check reader churn, late mapping, owner death and resource errors. The old descriptor reservation test requires a different ABI. |
| History | REMOVE_PUBLISHER returns no payload addresses. #1767 changes bridge history. | Measure writer destruction with held and returned loans. Require bounded growth before selecting the stock driver. |
| Subscriber slots | current_pubsub_id increments up to 15,936 and indexes the reference bitmap. | Run churn with one live subscriber, including the boundary. Never recycle a handle with an outstanding reference. |
| Allocation pressure | receive and take still use kcalloc for up to 1,024 mapping records. Each is 24 bytes. | Validate the previous allocation failure case. Do not assume the graph query kvcalloc changes cover receive. |
| Mapping synchronization | Upstream mmap_mtx covers the ioctl and first mapping, including concurrent access to a single reader. | Keep the critical section intact. Handle failed grants and wakeups explicitly in the RMW. |
| ROS overlays | The native build does not exercise our RMW shutdown and loan ownership contracts. | Revalidate rcl, rclcpp and Python fixes with the RMW after extraction. |

## Split boundary

1. Keep the shared ABI header from agnocast_ioctl_wrapper. The original CMake
   requires rclcpp. Drop the unused link and package dependency so the transport
   can build without that client library. Avoid maintaining a second ABI.
2. Move process registration, domain capture, the pool mapping lock,
   unlink worker, borrow counter and reference operations into the shared
   library. Preserve the stock heap hook's dynamic linkage. Native bridge
   startup and agent selection stay in the client. Keep the upstream
   ordering around heap initialization and the bridge child allocator.
3. Separate endpoint registration and delivery from the native type registry,
   QoS conversion, tracing, bridge notifications and executor dispatch.
   Keep the native client and RMW independently buildable. Verify link
   dependencies and rerun native tests before attaching the RMW.
4. Test missing guarantees separately. Prefer a stock-compatible solution
   where it provides the same ownership guarantee. Put any required
   driver change in its own commit with the failing control. Do not reuse
   the 2.x private ioctl numbers. The new bridge assigns ordinals 35–37
   with its own encodings.
5. Qualify the RMW contracts, gateway, recorder and failure cases first.
   Compare native coupled and split on the same runtime before timing
   the RMW. Keep the packed Buffer experiment isolated. Run endurance
   on the frozen stack after functional and timing qualification.

## First decisions after the component trials

Carry forward the slot fix, descriptor close and wrapper cleanup into
the extraction trials. Preserve a stock-compatible split control.
The immediate history operation is sufficient for returned samples.
The RMW also needs an owner that survives outstanding loans. Keep that
protocol separate until a reader can return its last loan and the owner
can finalize the sample exactly once. Do not retain a borrowed lambda,
block indefinitely in a publisher destructor or use a timer to guess
when a remote reader is finished. See the [control results](JOURNAL.md).

The [opt-in trial](JOURNAL.md#opt-in-retirement) demonstrated the
last-release protocol for explicit callers. Ordinary native teardown
must keep its final-sample behavior. Use the opt-in path for the RMW
worker trial. Keep the original native build as a separate control.
