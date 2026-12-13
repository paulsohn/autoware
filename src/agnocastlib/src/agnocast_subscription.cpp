#include "agnocast/agnocast_subscription.hpp"

#include <sys/eventfd.h>

#include <array>
#include <system_error>

namespace agnocast
{
IpcSubscription::IpcSubscription(
  const std::string & node_name, const std::string & topic, const rmw_qos_profile_t & qos,
  bool ignore_local)
: topic_name_(topic)
{
  ioctl_add_subscriber_args args{};
  args.topic_name = {topic_name_.c_str(), topic_name_.size()};
  args.node_name = {node_name.c_str(), node_name.size()};
  args.qos_depth = ipc_depth(qos);
  args.qos_is_transient_local = qos.durability == RMW_QOS_POLICY_DURABILITY_TRANSIENT_LOCAL;
  args.qos_is_reliable = qos.reliability == RMW_QOS_POLICY_RELIABILITY_RELIABLE;
  args.ignore_local_publications = ignore_local;

  // A late joiner must probe retained history even if the publisher stays idle.
  notify_eventfd_ = eventfd(args.qos_is_transient_local ? 1 : 0, EFD_CLOEXEC | EFD_NONBLOCK);
  if (notify_eventfd_ < 0) {
    throw std::system_error(errno, std::generic_category(), "create IPC event descriptor");
  }
  args.eventfd = notify_eventfd_;
  if (ioctl(agnocast_fd, AGNOCAST_ADD_SUBSCRIBER_CMD, &args) < 0) {
    const int error = errno;
    close(notify_eventfd_);
    throw std::system_error(error, std::generic_category(), "register IPC subscription");
  }
  id_ = args.ret_id;
}

IpcSubscription::~IpcSubscription()
{
  ioctl_remove_subscriber_args args{};
  args.topic_name = {topic_name_.c_str(), topic_name_.size()};
  args.subscriber_id = id_;
  if (ioctl(agnocast_fd, AGNOCAST_REMOVE_SUBSCRIBER_CMD, &args) < 0) {
    RCUTILS_LOG_ERROR_NAMED(logger, "remove IPC subscription: %s", strerror(errno));
  }
  close(notify_eventfd_);
}

uint32_t IpcSubscription::get_publisher_count() const
{
  ioctl_get_publisher_num_args args{};
  args.topic_name = {topic_name_.c_str(), topic_name_.size()};
  if (ioctl(agnocast_fd, AGNOCAST_GET_PUBLISHER_NUM_CMD, &args) < 0) {
    RCUTILS_LOG_ERROR_NAMED(logger, "AGNOCAST_GET_PUBLISHER_NUM_CMD failed: %s", strerror(errno));
    close(agnocast_fd);
    exit(EXIT_FAILURE);
  }
  return args.ret_publisher_num;
}

void IpcSubscription::notify()
{
  while (eventfd_write(fd(), 1) < 0) {
    if (errno == EINTR) continue;
    if (errno == EAGAIN) return;  // The counter is already readable.
    throw std::system_error(errno, std::generic_category(), "signal IPC subscription");
  }
}

void IpcSubscription::receive(const std::function<void(Loan)> & admit)
{
  eventfd_t counter;
  while (eventfd_read(fd(), &counter) < 0) {
    if (errno == EINTR) continue;
    if (errno == EAGAIN) return;  // Another waiter already drained this event.
    throw std::system_error(errno, std::generic_category(), "read IPC subscription");
  }

  std::array<publisher_shm_info, MAX_PUBLISHER_NUM> publishers;
  ioctl_receive_msg_args batch{};
  batch.topic_name = {topic_name_.c_str(), topic_name_.size()};
  batch.subscriber_id = id_;
  batch.pub_shm_info_addr = reinterpret_cast<uint64_t>(publishers.data());
  batch.pub_shm_info_size = publishers.size();
  {
    // The kernel reports a new mapping only once per process. No other reader
    // may obtain an address in that mapping before it is installed.
    std::lock_guard lock(mmap_mtx);
    if (ioctl(agnocast_fd, AGNOCAST_RECEIVE_MSG_CMD, &batch) < 0)
      throw std::system_error(errno, std::generic_category(), "receive IPC batch");
    for (uint32_t i = 0; i < batch.ret_pub_shm_num; ++i) {
      const auto & pub = publishers[i];
      map_read_only_area(pub.pid, pub.shm_addr, pub.shm_size);
    }
  }

  // Each returned entry already holds a kernel reference. Transfer ownership
  // before calling into the RMW and release unclaimed entries on exceptions.
  uint16_t next = 0;
  try {
    if (batch.ret_call_again) notify();
    while (next < batch.ret_entry_num) {
      Loan sample(
        reinterpret_cast<const void *>(batch.ret_entry_addrs[next]), topic_name_, id_,
        batch.ret_entry_ids[next]);
      ++next;
      admit(std::move(sample));
    }
  } catch (...) {
    for (; next < batch.ret_entry_num; ++next)
      release_subscriber_reference(topic_name_, id_, batch.ret_entry_ids[next]);
    throw;
  }
}

}  // namespace agnocast
