#pragma once

#include "filter.hpp"
#include "graph.hpp"
#include "host_cloud.hpp"
#include "transport.hpp"

#include <rclcpp/qos.hpp>
#include <rcpputils/shared_library.hpp>

#include <chrono>
#include <deque>
#include <exception>
#include <map>

namespace standalone
{
namespace endpoints __attribute__((visibility("hidden")))
{
using rosidl_typesupport_introspection_cpp::MessageMembers;

// Per subscription, across all reliability/durability routes. Keep the oldest unread loans.
inline constexpr size_t keep_all_sample_limit = 256;

/// Read the monotonic clock in nanoseconds for local expiry checks.
inline int64_t monotonic_ns()
{
  return std::chrono::duration_cast<std::chrono::nanoseconds>(
           std::chrono::steady_clock::now().time_since_epoch())
    .count();
}
/// Read the system clock in nanoseconds for ROS message timestamps.
inline int64_t system_ns()
{
  return std::chrono::duration_cast<std::chrono::nanoseconds>(
           std::chrono::system_clock::now().time_since_epoch())
    .count();
}

/// Replace default QoS policy values with the native endpoint settings.
void resolve_defaults(rmw_qos_profile_t & qos);

struct Endpoint
{
  std::string topic, type, route;
  const rosidl_message_type_support_t * application_ts;
  const rmw_node_t * owner_node;
  std::map<rmw_event_type_t, std::shared_ptr<Event>> events;
  std::mutex events_mutex;
  Lease lease;
  std::shared_ptr<Deadline> deadline;
  bool internal;
  bool host_cloud{};
  bool cdr_wire{};
  /// Return whether the wire object uses the native ROS C++ message layout.
  bool typed_wire() const { return !host_cloud && !cdr_wire; }
  /// Return the size of the wire object itself, excluding separately allocated payloads.
  size_t wire_size() const
  {
    return host_cloud ? sizeof(HostCloud)
           : cdr_wire ? sizeof(std::vector<uint8_t>)
                      : members->size_of_;
  }
  /// Set up deadline tracking for this endpoint's requested or offered interval.
  void configure_deadline(bool publisher);
  std::shared_ptr<rcpputils::SharedLibrary> library;
  const rosidl_message_type_support_t * native_ts;
  const MessageMembers * members;
  rmw_qos_profile_t qos;
  const int64_t deadline_period;
  /// Resolve the native representation and type support for the requested ROS endpoint.
  Endpoint(
    const rmw_node_t * owner, const rosidl_message_type_support_t * ts, const char * name,
    const rmw_qos_profile_t & requested, bool rpc);
  /// Stop deadline tracking and detach callbacks before releasing endpoint state.
  ~Endpoint();
  /// Translate the endpoint QoS into the history settings used by the native route.
  rclcpp::QoS ros_qos(bool reader = false) const;
};
struct SampleHeader
{
  uint8_t gid[RMW_GID_STORAGE_SIZE];
  int64_t offered_deadline;
  int64_t expiry;
  int64_t stamp;
  uint64_t sequence;
};
struct QueuedSample
{
  Loan loan;
  SampleHeader header;
  int64_t received;
  uint64_t sequence;
  /// Build RMW message metadata from the queued sample's publication and reception records.
  rmw_message_info_t info() const
  {
    rmw_message_info_t out{};
    out.source_timestamp = header.stamp;
    out.received_timestamp = received;
    out.publication_sequence_number = header.sequence;
    out.reception_sequence_number = sequence;
    out.publisher_gid.implementation_identifier = id;
    std::memcpy(out.publisher_gid.data, header.gid, sizeof(header.gid));
    return out;
  }
};
struct Writer : Endpoint
{
  TransportWriter transport;
  rmw_gid_t gid{};
  std::mutex send_mutex;
  uint64_t sequence{};
  rmw_publisher_t handle{};
  std::mutex mutex;
  // The RMW caller receives a raw pointer. Keep its owning handle until publish or return.
  std::map<void *, agnocast::ipc_shared_ptr<void>> borrowed;

  bool cloud_loans{};
  size_t published_loans{}, private_copies{};
  uintptr_t pool_begin = 0, pool_end = 0;
  /// Linux maps this writer's native loan and its shared vector storage in one VMA.
  bool owns_payload(const std::vector<uint8_t> & bytes, const void * loan);
  /// Allocate and initialize a native loan suitable for the writer's message representation.
  agnocast::ipc_shared_ptr<void> borrow();
  /// Publish serialized message bytes in a native shared-memory loan.
  void publish_bytes(const rmw_serialized_message_t & bytes);
  /// Construct the host representation of a point cloud in a native loan and publish it.
  void publish_cloud(const Cloud & cloud);
  /// Publish a validated C cloud whose data is an ordinary byte sequence.
  void publish_cloud(const sensor_msgs__msg__PointCloud2 & cloud);
  /// Destroy the message according to its wire representation and release its storage.
  void destroy(void * p);
  /// Return an unpublished loan and destroy its application-side contents.
  void cancel(agnocast::ipc_shared_ptr<void> && loan);
  /// Set publication metadata and transfer the loan to the native publisher.
  void send(agnocast::ipc_shared_ptr<void> && loan);
  /// Cancel any loans the application still holds when the publisher is destroyed.
  ~Writer();
  /// Create the native publisher and expose its supported loan mode through the RMW handle.
  Writer(
    const rmw_node_t * owner, const rosidl_message_type_support_t * ts, const char * name,
    const rmw_qos_profile_t & q, const rmw_publisher_options_t & options, bool rpc = false);
};
struct Reader : Endpoint
{
  Context * context;
  rmw_subscription_t handle{};
  uint64_t sequence{};
  // Native subscriptions must still exist when queued and held loans release their references.
  TransportReader transport;
  // Protected by context->mutex, like the queue. A failed receiver must wake waiters.
  std::exception_ptr failure;
  std::deque<QueuedSample> pending;
  std::shared_ptr<Event> admission_loss;
  Filter filter;
  std::recursive_mutex callback_mutex;
  rmw_event_callback_t callback{};
  const void * callback_data{};
  size_t unreported{};

  // A successful loaned take moves ownership here until the subscriber returns the pointer.
  std::map<const void *, Loan> held;
  bool direct{};
  bool host_view{};
  /// Register native routes for the requested QoS and configure how samples enter the reader queue.
  Reader(
    const rmw_node_t * owner, const rosidl_message_type_support_t * ts, const char * name,
    const rmw_qos_profile_t & q, const rmw_subscription_options_t & options, bool rpc = false);
  /// Apply RMW admission policy and notify waiters for one native loan.
  void admit(Loan sample);
  /// Store the first receive error and wake wait sets even if no sample arrived.
  void fail(std::exception_ptr error);
  /// Report the stored failure on the calling ROS thread with context->mutex held.
  rmw_ret_t report_failure() const;
  /// A direct reader has no background spin thread. Acquire native samples if its queue is empty.
  void before_take();
  /// Caller holds context->mutex. Checking readiness also discards expired samples at the front.
  bool ready();
  /// Stop native acquisition and join the worker before releasing queued samples.
  ~Reader();
};
}  // namespace endpoints
}  // namespace standalone
