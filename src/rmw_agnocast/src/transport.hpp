#pragma once

#include <agnocast/agnocast_publisher.hpp>
#include <rclcpp/qos.hpp>
#include <rmw/types.h>
#include <poll.h>

#include <memory>
#include <string>
#include <vector>

namespace rmw_agnocast
{
namespace endpoints __attribute__((visibility("hidden")))
{
struct Reader;
using Loan = agnocast::ipc_shared_ptr<const void>;

/// Own one native publisher for the lifetime of its RMW writer.
class TransportWriter
{
public:
  agnocast::TypeErasedPublisher publisher;

  /// Register the resolved writer route with its ROS node name.
  TransportWriter(
    const rmw_node_t & owner, const std::string & route, const std::string & type,
    const rclcpp::QoS & qos);
};

/// Manage native subscriptions independently of the RMW queue and ROS callback policy.
class TransportReader
{
public:
  struct Registrations;

  /// A retained view must release its loan before the last route registration.
  struct ViewOwner
  {
    std::shared_ptr<const Registrations> registrations;
    Loan sample;
  };

  /// Prepare a private receiver. No callback runs until start().
  explicit TransportReader(Reader & reader);
  /// Release the stopped worker and drop this reader's registration references.
  ~TransportReader();
  /// Attach a resolved route to the reader's admission callback.
  void attach(const std::string & route, bool ignore_local);
  /// Start background delivery or prepare synchronous dispatch from a ROS wait set.
  void start(bool direct);
  /// Join the worker before the reader's queue and callbacks are destroyed.
  void stop();
  /// Return the registrations and loan needed by a Buffer view that can outlive its reader.
  std::shared_ptr<ViewOwner> retain(const Loan & sample) const;
  /// Sum native publisher counts for internal RPC routes.
  size_t publisher_count() const;
  /// Append route descriptors in the order expected by acquire_ready().
  void append_routes(std::vector<pollfd> & descriptors) const;
  /// Probe the receiver without blocking for a direct take.
  void acquire();
  /// Dispatch signaled routes, including any coalesced batch continuations.
  void acquire_ready(const pollfd * descriptors, size_t count);

private:
  /// Wait for signaled routes or shutdown and report worker failures to the reader.
  void run();
  /// Serialize admission across wait sets. A null list probes every route.
  void drain(const pollfd * descriptors);

  Reader & reader_;
  struct Worker;
  std::shared_ptr<Registrations> registrations_;
  std::unique_ptr<Worker> worker_;
};
}  // namespace endpoints
}  // namespace rmw_agnocast
