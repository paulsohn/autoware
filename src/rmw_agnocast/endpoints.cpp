#include "endpoints.hpp"

#include <rclcpp/typesupport_helpers.hpp>
#include <rosidl_typesupport_introspection_cpp/field_types.hpp>

#include <rmw/error_handling.h>
#include <rcutils/sha256.h>
#include <rosidl_runtime_c/type_description/type_description__struct.h>
#include <sys/random.h>

#include <algorithm>
#include <cstdio>
#include <fstream>

namespace standalone::endpoints
{
namespace
{
using namespace rosidl_typesupport_introspection_cpp;

/// Inspect message fields recursively for a ROS buffer.
bool has_buffer(const MessageMembers & m)
{
  for (size_t i = 0; i < m.member_count_; ++i) {
    auto & f = m.members_[i];
    if (
      f.is_rosidl_buffer_ || (f.type_id_ == ROS_TYPE_MESSAGE &&
                              has_buffer(*static_cast<const MessageMembers *>(f.members_->data))))
      return true;
  }
  return false;
}

// Per subscription, across all reliability/durability routes. Keep the oldest unread loans.
constexpr size_t keep_all_sample_limit = 256;

/// Read the monotonic clock in nanoseconds for local expiry checks.
int64_t monotonic_ns()
{
  return std::chrono::duration_cast<std::chrono::nanoseconds>(
           std::chrono::steady_clock::now().time_since_epoch())
    .count();
}
/// Read the system clock in nanoseconds for ROS message timestamps.
int64_t system_ns()
{
  return std::chrono::duration_cast<std::chrono::nanoseconds>(
           std::chrono::system_clock::now().time_since_epoch())
    .count();
}
}  // namespace

void resolve_defaults(rmw_qos_profile_t & qos)
{
  if (qos.history == RMW_QOS_POLICY_HISTORY_SYSTEM_DEFAULT) {
    qos.history = RMW_QOS_POLICY_HISTORY_KEEP_LAST;
    if (!qos.depth) qos.depth = 10;
  }
  if (qos.reliability == RMW_QOS_POLICY_RELIABILITY_SYSTEM_DEFAULT)
    qos.reliability = RMW_QOS_POLICY_RELIABILITY_RELIABLE;
  if (qos.durability == RMW_QOS_POLICY_DURABILITY_SYSTEM_DEFAULT)
    qos.durability = RMW_QOS_POLICY_DURABILITY_VOLATILE;
  if (qos.liveliness == RMW_QOS_POLICY_LIVELINESS_SYSTEM_DEFAULT)
    qos.liveliness = RMW_QOS_POLICY_LIVELINESS_AUTOMATIC;
}
/// Reject QoS policies the native endpoint cannot honor.
static const char * validate_endpoint_qos(const rmw_qos_profile_t & qos, bool rpc)
{
  if (
    (qos.reliability != RMW_QOS_POLICY_RELIABILITY_RELIABLE &&
     qos.reliability != RMW_QOS_POLICY_RELIABILITY_BEST_EFFORT) ||
    (!rpc && !rmw_time_equal(qos.liveliness_lease_duration, RMW_DURATION_UNSPECIFIED) &&
     !rmw_time_equal(qos.liveliness_lease_duration, RMW_DURATION_INFINITE)) ||
    qos.liveliness != RMW_QOS_POLICY_LIVELINESS_AUTOMATIC)
    return "unsupported native endpoint QoS";
  if (
    ((qos.history != RMW_QOS_POLICY_HISTORY_KEEP_LAST || !qos.depth) &&
     (rpc || qos.history != RMW_QOS_POLICY_HISTORY_KEEP_ALL)) ||
    (qos.durability != RMW_QOS_POLICY_DURABILITY_VOLATILE &&
     qos.durability != RMW_QOS_POLICY_DURABILITY_TRANSIENT_LOCAL))
    return "standalone endpoint requires supported durability and KeepLast with positive depth";
  return nullptr;
}

void Endpoint::configure_deadline(bool publisher)
{
  if (deadline_period == INT64_MAX) return;
  if (internal) return;  // RPC has no public deadline event; its frames carry the offered deadline.
  if (members->has_any_key_member_)
    throw std::invalid_argument("finite deadlines require unkeyed topic endpoints");
  auto kind = publisher ? RMW_EVENT_OFFERED_DEADLINE_MISSED : RMW_EVENT_REQUESTED_DEADLINE_MISSED;
  auto event = std::shared_ptr<Event>(
    new Event{state(owner_node->context), topic, type, publisher, qos, kind});
  events.emplace(kind, event);
  deadline = std::make_shared<Deadline>(event);
  if (!publisher) {
    event->requested_timer = deadline;
    observe_event(owner_node, event);
  }
}

Endpoint::Endpoint(
  const rmw_node_t * owner, const rosidl_message_type_support_t * ts, const char * name,
  const rmw_qos_profile_t & requested, bool rpc)
: topic(name),
  application_ts(ts),
  owner_node(owner),
  internal(rpc),
  native_ts(ts),
  qos(requested),
  deadline_period(deadline_ns(requested.deadline))
{
  auto intro = get_message_typesupport_handle(ts, "rosidl_typesupport_introspection_cpp");
  if (!intro) {
    rmw_reset_error();
    auto c = get_message_typesupport_handle(ts, "rosidl_typesupport_introspection_c");
    if (!c || !ts->get_type_description_func)
      throw std::runtime_error("missing generated type support");
    const auto * desc = ts->get_type_description_func(ts);
    if (!desc) throw std::runtime_error("no message description");
    const auto type_name = desc->type_description.type_name.data;
    library = rclcpp::get_typesupport_library(type_name, "rosidl_typesupport_cpp");
    native_ts =
      rclcpp::get_message_typesupport_handle(type_name, "rosidl_typesupport_cpp", *library);
    intro = get_message_typesupport_handle(native_ts, "rosidl_typesupport_introspection_cpp");
    if (!intro) throw std::runtime_error("canonical C++ introspection unavailable");
  }
  members = static_cast<const MessageMembers *>(intro->data);
  host_cloud = std::string_view(members->message_namespace_) == "sensor_msgs::msg" &&
               std::string_view(members->message_name_) == "PointCloud2";
  // Buffer backends belong to the publishing process. Transport nested layouts with
  // their generated serializer; PointCloud2 retains its specialized host representation.
  cdr_wire = !host_cloud && has_buffer(*members);
  resolve_defaults(qos);
  if (const char * error = validate_endpoint_qos(qos, rpc)) throw std::runtime_error(error);
  type = std::string(members->message_namespace_) + "/" + members->message_name_;
  for (auto pos = type.find("::"); pos != std::string::npos; pos = type.find("::"))
    type.replace(pos, 2, "/");
  const bool timed_rpc = rpc && (deadline_ns(qos.deadline) != INT64_MAX ||
                                 deadline_ns(qos.liveliness_lease_duration) != INT64_MAX);
  if (qos.avoid_ros_namespace_conventions || timed_rpc) {
    if (topic.empty()) throw std::invalid_argument("empty native endpoint name");
    // Use a fixed-size component: RPC reply names can already approach the native name limit.
    rcutils_sha256_ctx_t sha;
    uint8_t digest[RCUTILS_SHA256_BLOCK_SIZE];
    rcutils_sha256_init(&sha);
    rcutils_sha256_update(&sha, reinterpret_cast<const uint8_t *>(topic.data()), topic.size());
    rcutils_sha256_final(&sha, digest);
    constexpr char digits[] = "0123456789abcdef";
    const char * prefix = !qos.avoid_ros_namespace_conventions ? "/_rmw_agnocast/timed_rpc/d"
                          : rpc                                ? "/_rmw_agnocast/raw_rpc/d"
                                                               : "/_rmw_agnocast/raw/d";
    route = std::string(prefix) + std::to_string(owner->context->actual_domain_id) + "/n";
    for (uint8_t byte : digest) {
      route += digits[byte >> 4];
      route += digits[byte & 15];
    }
    route += "/" + type;
  } else
    route = std::string(rpc ? "/_rmw_agnocast/rpc3/d" : "/_rmw_agnocast/v4/d") +
            std::to_string(owner->context->actual_domain_id) + topic + "/" + type;
  if (cdr_wire) route += "/cdr_v1";
  if (host_cloud) route += "/cpu_cloud_v1";
  // Route names are already absolute and domain-qualified. No second node or
  // native name remapping is needed for endpoint registration.
  node_name = owner->namespace_;
  if (node_name.empty() || node_name.back() != '/') node_name += '/';
  node_name += owner->name;
}

Endpoint::~Endpoint()
{
  deadline.reset();
  for (auto & entry : events) {
    auto & event = *entry.second;
    std::lock_guard lock(event.callback_mutex);
    event.callback = nullptr;
  }
}

rclcpp::QoS Endpoint::ros_qos(bool reader) const
{
  auto native = qos;
  if (qos.history == RMW_QOS_POLICY_HISTORY_KEEP_ALL) {
    if (!reader) throw std::invalid_argument("native publishers require KeepLast history");
    native.history = RMW_QOS_POLICY_HISTORY_KEEP_LAST;
    native.depth = keep_all_sample_limit;
  }
  native.avoid_ros_namespace_conventions = false;  // Already applied to the route.
  native.liveliness_lease_duration = {};  // Native automatic liveliness has no lease timer.
  native.deadline = {};
  native.lifespan = {};  // The RMW enforces publisher lifespan at receive and take.
  return rclcpp::QoS(rclcpp::QoSInitialization::from_rmw(native), native);
}

bool Writer::owns_payload(const std::vector<uint8_t> & bytes, const void * loan)
{
  if (!pool_end) {
    std::ifstream maps("/proc/self/maps");
    for (std::string line; std::getline(maps, line);) {
      unsigned long begin, end;
      char mode[5];
      if (
        std::sscanf(line.c_str(), "%lx-%lx %4s", &begin, &end, mode) == 3 &&
        std::string_view(mode) == "rw-s" && begin <= reinterpret_cast<uintptr_t>(loan) &&
        reinterpret_cast<uintptr_t>(loan) < end) {
        pool_begin = begin;
        pool_end = end;
        break;
      }
    }
  }
  if (bytes.empty()) return !bytes.capacity();
  const auto ptr = reinterpret_cast<uintptr_t>(bytes.data());
  return pool_begin <= ptr && ptr < pool_end && bytes.capacity() <= pool_end - ptr;
}

agnocast::ipc_shared_ptr<void> Writer::borrow()
{
  auto loan =
    native.borrow_loaned_message(std::max(members->size_of_, wire_size()) + sizeof(SampleHeader));
  try {
    members->init_function(loan.get(), rosidl_runtime_cpp::MessageInitialization::ALL);
  } catch (...) {
    native.cancel_message(std::move(loan), [](void * p) { ::operator delete(p); });
    throw;
  }
  return loan;
}

void Writer::publish_bytes(const rmw_serialized_message_t & bytes)
{
  auto loan = native.borrow_loaned_message(wire_size() + sizeof(SampleHeader));
  try {
    new (loan.get()) std::vector<uint8_t>(bytes.buffer, bytes.buffer + bytes.buffer_length);
  } catch (...) {
    native.cancel_message(std::move(loan), [](void * p) { ::operator delete(p); });
    throw;
  }
  send(std::move(loan));
}

/// Construct all owned fields while the thread is allocating from the publisher pool.
template<class Message>
static void send_cloud(Writer & writer, const Message & cloud)
{
  auto loan = writer.native.borrow_loaned_message(writer.wire_size() + sizeof(SampleHeader));
  HostCloud * wire = nullptr;
  try {
    wire = new (loan.get()) HostCloud(cloud);
    if (const char * path = std::getenv("AGNOCAST_VIEW_ADDRESS_FILE"))
      std::ofstream(path) << reinterpret_cast<uintptr_t>(wire->bytes.data());
  } catch (...) {
    writer.native.cancel_message(std::move(loan), [wire](void * p) {
      if (wire) wire->~HostCloud();
      ::operator delete(p);
    });
    throw;
  }
  writer.send(std::move(loan));
}

void Writer::publish_cloud(const Cloud & cloud)
{
  if (cloud.data.get_backend_type() != "cpu")
    throw std::runtime_error("standalone cloud transport currently requires CPU data");
  send_cloud(*this, cloud);
}

void Writer::publish_cloud(const sensor_msgs__msg__PointCloud2 & cloud)
{
  send_cloud(*this, cloud);
}

void Writer::destroy(void * p)
{
  if (cdr_wire)
    std::destroy_at(static_cast<std::vector<uint8_t> *>(p));
  else if (host_cloud)
    static_cast<HostCloud *>(p)->~HostCloud();
  else
    members->fini_function(p);
  ::operator delete(p);
}

void Writer::cancel(agnocast::ipc_shared_ptr<void> && loan)
{
  native.cancel_message(std::move(loan), [this](void * p) {
    members->fini_function(p);
    ::operator delete(p);
  });
}

void Writer::send(agnocast::ipc_shared_ptr<void> && loan)
{
  std::lock_guard lock(send_mutex);
  SampleHeader header{};
  std::memcpy(header.gid, gid.data, sizeof(header.gid));
  header.offered_deadline = deadline_period;
  header.sequence = ++sequence;
  header.stamp = system_ns();
  auto duration = rmw_time_total_nsec(qos.lifespan);
  if (duration) {
    auto now = monotonic_ns();
    if (duration < INT64_MAX - now) header.expiry = now + duration;
  }
  std::memcpy(static_cast<char *>(loan.get()) + wire_size(), &header, sizeof(header));
  native.publish(std::move(loan), [this](void * p) { destroy(p); });
  if (deadline) deadline->sample();
}

Writer::~Writer()
{
  if (published_loans)
    std::fprintf(
      stderr, "host-cloud publisher loans=%zu private_copies=%zu\n", published_loans,
      private_copies);
  for (auto & entry : borrowed) cancel(std::move(entry.second));
}

Writer::Writer(
  const rmw_node_t * owner, const rosidl_message_type_support_t * ts, const char * name,
  const rmw_qos_profile_t & q, const rmw_publisher_options_t & options, bool rpc)
: Endpoint(owner, ts, name, q, rpc),
  native(
    node_name,
    route + (qos.reliability == RMW_QOS_POLICY_RELIABILITY_RELIABLE ? "/r" : "/b") +
      (qos.durability == RMW_QOS_POLICY_DURABILITY_TRANSIENT_LOCAL ? "/t" : "/v"),
    ros_qos())
{
  configure_deadline(true);
  if (getrandom(gid.data, sizeof(gid.data), 0) != sizeof(gid.data))
    throw std::runtime_error("native publisher ID unavailable");
  gid.implementation_identifier = id;
  if (!rpc) lease.announce(owner, 'P', topic, type, ts->get_type_hash_func(ts), &qos, &gid);
  cloud_loans = host_cloud && !library && std::getenv("AGNOCAST_RMW_HOST_LOAN");
  handle = {id, this, topic.c_str(), options, (!library && typed_wire()) || cloud_loans};
}

void Reader::admit(Loan sample)
{
  bool rejected = false;
  {
    std::lock_guard lock(context->mutex);
    SampleHeader header;
    std::memcpy(
      &header, static_cast<const char *>(sample.get()) + wire_size(), sizeof(header));
    if (header.offered_deadline > deadline_period) return;
    if (header.expiry && monotonic_ns() >= header.expiry) return;
    if (filter.matches && !filter.matches(sample.get())) return;
    if (deadline) deadline->sample();
    if (admission_loss && ready() && pending.size() >= keep_all_sample_limit) {
      ++admission_loss->added;
      ++admission_loss->total;
      admission_loss->pending = true;
      rejected = true;
    } else {
      if (!admission_loss && pending.size() == qos.depth) pending.pop_front();
      pending.push_back({std::move(sample), header, system_ns(), ++sequence});
    }
  }
  if (direct && !rejected && !deadline) {
    // A wait set watching a direct reader always polls its native descriptors.
    // Other pollers may need the queued sample after this worker drains the route.
    std::lock_guard lock(context->signals_mutex);
    for (int fd : context->signals) {
      while (eventfd_write(fd, 1) == -1 && errno == EINTR) {
      }
    }
  } else {
    context->notify();
  }
  if (rejected) {
    std::lock_guard lock(admission_loss->callback_mutex);
    if (admission_loss->callback)
      admission_loss->callback(admission_loss->data, 1);
    else
      ++admission_loss->unreported;
    return;
  }
  std::lock_guard callback_lock(callback_mutex);
  if (callback)
    callback(callback_data, 1);
  else
    ++unreported;
}

Reader::Reader(
  const rmw_node_t * owner, const rosidl_message_type_support_t * ts, const char * name,
  const rmw_qos_profile_t & q, const rmw_subscription_options_t & options, bool rpc)
: Endpoint(owner, ts, name, q, rpc), context(state(owner->context))
{
  configure_deadline(false);
  if (qos.history == RMW_QOS_POLICY_HISTORY_KEEP_ALL) {
    admission_loss =
      std::shared_ptr<Event>(new Event{context, topic, type, false, qos, RMW_EVENT_MESSAGE_LOST});
    events.emplace(RMW_EVENT_MESSAGE_LOST, admission_loss);
  }
  const std::string backends =
    options.acceptable_buffer_backends ? options.acceptable_buffer_backends : "";
  host_view = host_cloud && !library && std::getenv("AGNOCAST_RMW_HOST_VIEW") &&
              (backends == "any" ||
               ("," + backends + ",").find(",agnocast_host_view,") != std::string::npos);
  if (
    !typed_wire() && options.content_filter_options &&
    options.content_filter_options->filter_expression &&
    *options.content_filter_options->filter_expression)
    throw std::runtime_error("cloud filters unsupported");
  if (options.content_filter_options) filter = Filter(*members, *options.content_filter_options);
  auto attach = [&](const std::string & suffix) {
    routes.push_back(std::make_shared<agnocast::IpcSubscription>(
      node_name, route + suffix, ros_qos(true), options.ignore_local_publications));
  };
  auto attach_durabilities = [&](const std::string & reliability) {
    attach(reliability + "/t");
    if (qos.durability == RMW_QOS_POLICY_DURABILITY_VOLATILE) attach(reliability + "/v");
  };
  attach_durabilities("/r");
  if (qos.reliability == RMW_QOS_POLICY_RELIABILITY_BEST_EFFORT) attach_durabilities("/b");
  handle.implementation_identifier = id;
  handle.data = this;
  handle.topic_name = topic.c_str();
  handle.options = options;
  handle.can_loan_messages = !library && typed_wire();
  handle.is_cft_enabled = bool(filter.matches);
  handle.is_cft_supported = typed_wire();
  if (!rpc) lease.announce(owner, 'S', topic, type, ts->get_type_hash_func(ts), &qos);
  const char * selected = std::getenv("AGNOCAST_RMW_POLL_TOPIC");
  direct = !rpc && selected && topic == selected;
  if (!direct) {
    stop_fd = eventfd(0, EFD_CLOEXEC | EFD_NONBLOCK);
    if (stop_fd < 0) throw std::system_error(errno, std::generic_category(), "create reader stop fd");
    try {
      thread = std::thread(&Reader::run, this);
    } catch (...) {
      close(stop_fd);
      throw;
    }
  }
}

void Reader::run() try {
  // At most four routes (reliability x durability). Poll in place so that
  // cancellation cannot be starved by a continuously readable route.
  std::vector<pollfd> descriptors(routes.size() + 1);
  const auto n = routes.size();
  for (size_t i = 0; i < n; ++i) descriptors[i] = {routes[i]->fd(), POLLIN, 0};
  descriptors[n] = {stop_fd, POLLIN, 0};
  for (;;) {
    if (poll(descriptors.data(), n + 1, -1) < 0) {
      if (errno == EINTR) continue;
      throw std::system_error(errno, std::generic_category(), "poll IPC routes");
    }
    if (descriptors[n].revents) return;
    for (size_t i = 0; i < n; ++i) {
      if (descriptors[i].revents & (POLLERR | POLLHUP | POLLNVAL))
        throw std::runtime_error("invalid IPC route descriptor");
    }
    acquire(descriptors.data());
  }
} catch (...) {
  {
    std::lock_guard lock(context->mutex);
    failure = std::current_exception();
  }
  context->notify();
}

rmw_ret_t Reader::report_failure() const
{
  try {
    std::rethrow_exception(failure);
  } catch (const std::bad_alloc &) {
    RMW_SET_ERROR_MSG("IPC reader allocation failed");
    return RMW_RET_BAD_ALLOC;
  } catch (const std::exception & error) {
    RMW_SET_ERROR_MSG(error.what());
  } catch (...) {
    RMW_SET_ERROR_MSG("unknown IPC reader failure");
  }
  return RMW_RET_ERROR;
}

void Reader::acquire(const pollfd * descriptors)
{
  // Several ROS wait sets may observe the same direct reader. Serialize the
  // drain and queue insertion so two batches cannot be delivered out of order.
  std::lock_guard lock(acquire_mutex);
  for (size_t i = 0; i < routes.size(); ++i) {
    if (!descriptors || (descriptors[i].revents & POLLIN))
      routes[i]->receive([this](Loan sample) { admit(std::move(sample)); });
  }
}

rmw_ret_t Reader::before_take()
{
  if (!direct) return RMW_RET_OK;
  {
    std::lock_guard lock(context->mutex);
    if (ready()) return RMW_RET_OK;
  }
  try {
    acquire();
  } catch (...) {
    std::lock_guard lock(context->mutex);
    failure = std::current_exception();
    return report_failure();
  }
  return RMW_RET_OK;
}

bool Reader::ready()
{
  while (!pending.empty() && pending.front().header.expiry &&
         monotonic_ns() >= pending.front().header.expiry)
    pending.pop_front();
  return !pending.empty();
}

Reader::~Reader()
{
  if (thread.joinable()) {
    while (eventfd_write(stop_fd, 1) < 0 && errno == EINTR) {
    }
    thread.join();
    close(stop_fd);
  }
}
}  // namespace standalone::endpoints

using namespace standalone::endpoints;

void standalone::append_routes(void * sub, std::vector<pollfd> & descriptors)
{
  auto & reader = *static_cast<Reader *>(sub);
  if (reader.direct)
    for (auto & route : reader.routes) descriptors.push_back({route->fd(), POLLIN, 0});
}
void standalone::acquire_routes(void * sub, const pollfd * descriptors, size_t count)
{
  auto & reader = *static_cast<Reader *>(sub);
  if (count != reader.routes.size()) throw std::logic_error("IPC wait set route mismatch");
  reader.acquire(descriptors);
}
bool standalone::ready(void * sub)
{
  auto & reader = *static_cast<Reader *>(sub);
  return reader.failure || reader.ready();
}
