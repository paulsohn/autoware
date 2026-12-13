#pragma once

#include "agnocast/agnocast_smart_pointer.hpp"

#include <system_error>

namespace agnocast
{
/// Enter shared allocation mode on this thread until the loan is resolved.
void increment_borrowed_publisher_num();

/// Own one kernel publisher. The RMW supplies the destructor for each payload type.
class TypeErasedPublisher final
{
public:
  /// Register a resolved topic and its owning ROS node.
  TypeErasedPublisher(
    const std::string & node_name, const std::string & topic, const rmw_qos_profile_t & qos);
  ~TypeErasedPublisher();
  TypeErasedPublisher(const TypeErasedPublisher &) = delete;
  TypeErasedPublisher & operator=(const TypeErasedPublisher &) = delete;

  /// Count local kernel subscriptions to this route.
  uint32_t get_subscription_count() const;
  /// Allocate raw payload storage and keep nested allocations in the same pool.
  ipc_shared_ptr<void> borrow_loaned_message(size_t size);

  /// Invalidate all aliases before returning an unpublished loan.
  template <typename Deleter>
  void cancel_message(ipc_shared_ptr<void> && message, Deleter && deleter)
  {
    if (!message || !message.matches_topic(topic_name_)) {
      RCUTILS_LOG_ERROR_NAMED(logger, "Invalid message to cancel.");
      close(agnocast_fd);
      exit(EXIT_FAILURE);
    }

    void * delete_ptr = message.get();

    message.invalidate_all_references();

    decrement_borrowed_publisher_num();

    deleter(delete_ptr);

    message.reset();
  }

  /// Transfer the loan and reclaim any older payloads released by the kernel.
  template <typename Deleter>
  void publish(ipc_shared_ptr<void> && message, Deleter && deleter)
  {
    if (!message || !message.matches_topic(topic_name_)) {
      RCUTILS_LOG_ERROR_NAMED(logger, "Invalid message to publish.");
      close(agnocast_fd);
      exit(EXIT_FAILURE);
    }

    const uint64_t msg_virtual_address = reinterpret_cast<uint64_t>(message.get());

    message.invalidate_all_references();

    decrement_borrowed_publisher_num();

    ioctl_publish_msg_args publish_msg_args{};
    try {
      publish_msg_args = publish_core(msg_virtual_address);
    } catch (const std::system_error &) {
      // Only pre-insertion rejections can safely return the payload to the pool.
      deleter(reinterpret_cast<void *>(msg_virtual_address));
      message.reset();
      throw;
    }

    for (uint32_t i = 0; i < publish_msg_args.ret_released_num; i++) {
      void * release_ptr = reinterpret_cast<void *>(publish_msg_args.ret_released_addrs[i]);
      deleter(release_ptr);
    }

    message.reset();
  }

private:
  /// Submit a shared address and return the kernel reclamation list.
  ioctl_publish_msg_args publish_core(uint64_t msg_virtual_address);
  bool keep_all_;
  std::string topic_name_;
  topic_local_id_t id_;
};
}  // namespace agnocast
