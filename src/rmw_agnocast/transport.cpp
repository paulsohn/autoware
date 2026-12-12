#include "endpoints.hpp"

#include <agnocast/agnocast_executor.hpp>
#include <agnocast/node/agnocast_node.hpp>
#include <agnocast/node/agnocast_only_single_threaded_executor.hpp>

#include <algorithm>
#include <thread>

namespace standalone::endpoints
{
namespace
{
/// Only the transport needs a native node. ROS has already resolved all topic names.
std::shared_ptr<agnocast::Node> make_node(const rmw_node_t & owner)
{
  static std::once_flag once;
  std::call_once(once, [] { agnocast::init(0, nullptr); });
  rclcpp::NodeOptions options;
  options.use_global_arguments(false).start_parameter_services(false).use_clock_thread(false);
  return std::make_shared<agnocast::Node>(owner.name, owner.namespace_, options);
}

struct PublisherRegistration
{
  std::shared_ptr<agnocast::Node> node;
  agnocast::TypeErasedPublisher publisher;

  /// Construct the node first so it outlives the publisher, even on partial initialization.
  PublisherRegistration(
    const rmw_node_t & owner, const std::string & route, const std::string & type,
    const rclcpp::QoS & qos)
  : node(make_node(owner)),
    publisher(
      node.get(), route, type, qos, {},
      agnocast::PublisherRole::AgnocastOnly)
  {
  }
};

class PollSubscription : public agnocast::Subscription<void>
{
public:
  using agnocast::Subscription<void>::Subscription;
  /// Return the native notification descriptor that the wait set can poll.
  int fd() const { return notify_eventfd_; }
};

class PollExecutor : public agnocast::AgnocastOnlySingleThreadedExecutor
{
public:
  /// Consume a signaled route and run any continuations queued by native message delivery.
  void acquire_ready(const std::pair<uint32_t, agnocast::CallbackInfo> & registration);
  /// Register callback groups and prepare the native poll descriptors.
  void prepare();
  /// Dispatch available native subscription work without blocking.
  void acquire();
};

void PollExecutor::acquire_ready(const std::pair<uint32_t, agnocast::CallbackInfo> & registration)
{
  const auto & [id, info] = registration;
  eventfd_t count;
  while (eventfd_read(info.notify_eventfd, &count) < 0) {
    if (errno == EINTR) continue;
    if (errno == EAGAIN) return;  // A concurrent take already drained this notification.
    throw std::runtime_error("cannot read ready Agnocast route");
  }
  agnocast::receive_and_execute_message(
    id, my_pid_, info, ready_agnocast_executables_mutex_, ready_agnocast_executables_);
  // A kernel receive may schedule a continuation for a coalesced burst.
  agnocast::AgnocastExecutable next;
  while (get_next_ready_agnocast_executable(next)) execute_agnocast_executable(next);
}

void PollExecutor::prepare()
{
  add_callback_groups_from_nodes_associated_to_executor();
  epoll_manager_->prepare_epoll(
    [this](const auto & group) { return is_callback_group_associated(group); });
}

void PollExecutor::acquire()
{
  agnocast::AgnocastExecutable executable;
  if (get_next_agnocast_executable(executable, 0)) {
    do {
      execute_agnocast_executable(executable);
    } while (get_next_ready_agnocast_executable(executable));
  }
}

}  // namespace

std::shared_ptr<agnocast::TypeErasedPublisher> open_publisher(
  const rmw_node_t & owner, const std::string & route, const std::string & type,
  const rclcpp::QoS & qos)
{
  auto registration = std::make_shared<PublisherRegistration>(owner, route, type, qos);
  // Alias the publisher so its node stays alive without another control block.
  return {registration, &registration->publisher};
}

struct TransportReader::Registrations
{
  std::shared_ptr<agnocast::Node> node;
  std::vector<std::shared_ptr<PollSubscription>> routes;

  /// Initialize Agnocast before the executor registers its shutdown eventfd.
  explicit Registrations(const rmw_node_t & owner) : node(make_node(owner)) {}
};

// A retained sample needs the subscriptions, but must never keep a spinning executor alive.
struct TransportReader::Worker
{
  PollExecutor executor;
  std::vector<std::pair<uint32_t, agnocast::CallbackInfo>> ready_routes;
  std::mutex acquire_mutex;
  std::thread thread;
};

TransportReader::TransportReader(const rmw_node_t & owner)
: registrations_(std::make_shared<Registrations>(owner)), worker_(std::make_unique<Worker>())
{
}

TransportReader::~TransportReader() = default;

void TransportReader::attach(Reader & reader, const std::string & route, bool ignore_local)
{
  agnocast::SubscriptionOptions options;
  options.ignore_local_publications = ignore_local;
  registrations_->routes.push_back(std::make_shared<PollSubscription>(
    registrations_->node.get(), route, reader.type, reader.ros_qos(true),
    [&reader](Loan sample) { reader.admit(std::move(sample)); }, options,
    agnocast::SubscriptionRole::AgnocastOnly));
}

void TransportReader::start(bool direct)
{
  auto & executor = worker_->executor;
  executor.add_node(registrations_->node);
  if (direct) {
    executor.prepare();
    const char * exact_route = std::getenv("AGNOCAST_RMW_READY_ROUTE");
    if (exact_route && std::string_view(exact_route) == "1") {
      // Each registration belongs to this reader's private native node. Its callback only
      // admits a loan to the RMW queue. ROS callback-group dispatch stays with rclcpp.
      std::lock_guard lock(agnocast::id2_callback_info_mtx);
      for (const auto & route : registrations_->routes) {
        const auto & registry = agnocast::id2_callback_info;
        auto it = std::find_if(registry.begin(), registry.end(), [&](const auto & entry) {
          return entry.second.notify_eventfd == route->fd();
        });
        if (it == registry.end()) throw std::runtime_error("missing Agnocast route registration");
        worker_->ready_routes.push_back(*it);
      }
    }
  } else
    worker_->thread = std::thread([this] { worker_->executor.spin(); });
}

void TransportReader::stop()
{
  worker_->executor.cancel();
  if (worker_->thread.joinable()) worker_->thread.join();
}

std::shared_ptr<TransportReader::ViewOwner> TransportReader::retain(const Loan & sample) const
{
  return std::make_shared<ViewOwner>(ViewOwner{registrations_, sample});
}

size_t TransportReader::publisher_count() const
{
  size_t count = 0;
  for (const auto & route : registrations_->routes) count += route->get_publisher_count();
  return count;
}

void TransportReader::append_routes(std::vector<pollfd> & descriptors) const
{
  for (const auto & route : registrations_->routes) descriptors.push_back({route->fd(), POLLIN, 0});
}

void TransportReader::acquire()
{
  std::lock_guard lock(worker_->acquire_mutex);
  worker_->executor.acquire();
}

void TransportReader::acquire_ready(const pollfd * descriptors, size_t count)
{
  for (size_t i = 0; i < count; ++i) {
    if (!(descriptors[i].revents & POLLIN)) continue;
    std::lock_guard lock(worker_->acquire_mutex);
    if (worker_->ready_routes.empty()) {
      worker_->executor.acquire();
      return;
    }
    worker_->executor.acquire_ready(worker_->ready_routes[i]);
  }
}
}  // namespace standalone::endpoints
