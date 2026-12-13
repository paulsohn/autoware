// Exercise the prototype driver inside an isolated guest. The kernel stores
// these pool addresses as opaque tokens. No payload is dereferenced.
#include <agnocast/agnocast_ioctl.hpp>

#include <fcntl.h>
#include <sys/eventfd.h>
#include <unistd.h>

#include <cassert>
#include <cerrno>
#include <cstdio>

using namespace agnocast;

int main()
{
  const int fd = open("/dev/agnocast", O_RDWR);
  assert(fd >= 0);
  ioctl_add_process_args process{};
  assert(ioctl(fd, AGNOCAST_ADD_PROCESS_CMD, &process) == 0);
  for (bool durable : {false, true}) {
    const name_info topic{durable ? "/late" : "/live", 5};
    ioctl_add_publisher_args writer{};
    writer.topic_name = topic;
    writer.node_name = {"/writer", 7};
    writer.qos_depth = 2;
    writer.qos_is_transient_local = durable;
    assert(ioctl(fd, AGNOCAST_ADD_PUBLISHER_CMD, &writer) == 0);

    ioctl_add_subscriber_args reader{};
    reader.topic_name = topic;
    reader.node_name = {"/reader", 7};
    reader.eventfd = eventfd(0, EFD_NONBLOCK);
    reader.qos_depth = 3;
    reader.qos_is_transient_local = durable;
    reader.qos_is_reliable = true;
    auto subscribe = [&] { assert(ioctl(fd, AGNOCAST_ADD_SUBSCRIBER_CMD, &reader) == 0); };
    auto second = writer;
    if (!durable) {
      second = {};
      second.topic_name = topic;
      second.node_name = {"/second", 7};
      second.qos_depth = 2;
      assert(ioctl(fd, AGNOCAST_ADD_PUBLISHER_CMD, &second) == 0);
    }
    auto send = [&](int index) {
      ioctl_publish_msg_args msg{};
      msg.topic_name = topic;
      msg.publisher_id = index >= 4 ? second.ret_id : writer.ret_id;
      msg.msg_virtual_address = process.ret_addr + index * 64;
      return ioctl(fd, AGNOCAST_TRY_KEEP_ALL_CMD, &msg);
    };
    if (!durable) subscribe();
    assert(send(1) == 0);
    assert(send(2) == 0);
    assert(send(3) == -1 && errno == (durable ? ENOSPC : EAGAIN));
    if (durable) {
      subscribe();
    } else {
      // The two writers share the reader's remaining slot.
      assert(send(4) == 0);
      assert(send(5) == -1 && errno == EAGAIN);
    }
    publisher_shm_info mappings[2]{};
    ioctl_receive_msg_args batch{};
    batch.topic_name = topic;
    batch.subscriber_id = reader.ret_id;
    batch.pub_shm_info_addr = reinterpret_cast<uint64_t>(mappings);
    batch.pub_shm_info_size = 2;
    assert(ioctl(fd, AGNOCAST_RECEIVE_MSG_CMD, &batch) == 0);
    assert(batch.ret_entry_num == (durable ? 2 : 3));
    assert(batch.ret_entry_addrs[0] == process.ret_addr + 64);
    assert(batch.ret_entry_addrs[1] == process.ret_addr + 128);
    if (durable) {
      assert(send(3) == -1 && errno == ENOSPC);
    } else {
      assert(batch.ret_entry_addrs[2] == process.ret_addr + 256);
      assert(send(3) == 0);
      assert(send(5) == 0);
    }
  }
  puts("HISTORY PASS");
}
