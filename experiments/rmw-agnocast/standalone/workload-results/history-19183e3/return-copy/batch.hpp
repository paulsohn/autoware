#include <memory>
#include <sys/mman.h>
#include <sys/ioctl.h>
#include <unistd.h>
#include <iostream>
#include <string>
#include <system_error>

namespace agnocast
{
static void check_call(int result, const char * what)
{
  if (result < 0) throw std::system_error(errno, std::generic_category(), what);
}

static bool copy_test(int count, int fail_batch, bool split = false)
{
  const std::string topic = "/copy_" + std::to_string(count) + "_" + std::to_string(fail_batch);
  const std::string node = "/writer";
  ioctl_add_publisher_args add{};
  add.topic_name = {topic.c_str(), topic.size()};
  add.node_name = {node.c_str(), node.size()};
  add.qos_depth = count;
  add.qos_is_transient_local = true;
  check_call(ioctl(agnocast_fd, AGNOCAST_ADD_PUBLISHER_CMD, &add), "register");
  const auto id = add.ret_id;
  increment_borrowed_publisher_num();
  auto values = std::make_unique<uint64_t[]>(count);
  decrement_borrowed_publisher_num();
  for (int i = 0; i < count; ++i) {
    ioctl_publish_msg_args msg{};
    msg.topic_name = {topic.c_str(), topic.size()};
    msg.publisher_id = id;
    msg.msg_virtual_address = reinterpret_cast<uint64_t>(&values[i]);
    check_call(ioctl(agnocast_fd, AGNOCAST_PUBLISH_MSG_CMD, &msg), "publish");
    if (msg.ret_released_num) throw std::runtime_error("history was evicted");
  }

  const auto len = sysconf(_SC_PAGESIZE);
  using Batch = ioctl_remove_publisher_and_release_args;
  Batch request{};
  request.publisher.topic_name = {topic.c_str(), topic.size()};
  request.publisher.publisher_id = id;
  const auto size = split ? len * 2 : len;
  const bool cow = fail_batch == -2;
  int fd = -1;
  if (cow) {
    // The input is readable. The first output write needs a private page.
    fd = memfd_create("request", MFD_CLOEXEC);
    check_call(fd, "memfd_create");
    check_call(ftruncate(fd, size), "ftruncate");
    if (write(fd, &request, sizeof(request)) != sizeof(request)) throw std::runtime_error("write");
  }
  void * page = mmap(nullptr, size, PROT_READ | PROT_WRITE,
    MAP_PRIVATE | (cow ? 0 : MAP_ANONYMOUS), fd, 0);
  if (page == MAP_FAILED) throw std::runtime_error("mmap");
  if (cow) close(fd);
  auto * boundary = static_cast<char *>(page) + (split ? len : 0);
  auto * batch = reinterpret_cast<Batch *>(boundary - (split ? offsetof(Batch, ret_released_addrs) : 0));
  if (!cow) *batch = request;
  int received = 0;
  int error = 0;
  bool valid = true;
  for (int i = 0; i < count; ++i) {
    if (i == fail_batch) {
      check_call(mprotect(boundary, len, PROT_READ), "read-only");
      if (ioctl(agnocast_fd, AGNOCAST_REMOVE_PUBLISHER_AND_RELEASE_CMD, batch) != -1 ||
          errno != EFAULT) throw std::runtime_error("expected EFAULT");
      check_call(mprotect(boundary, len, PROT_READ | PROT_WRITE), "restore");
    }
    if (ioctl(agnocast_fd, AGNOCAST_REMOVE_PUBLISHER_AND_RELEASE_CMD, batch) < 0) {
      error = errno;
      break;
    }
    for (unsigned j = 0; j < batch->ret_released_num; ++j) {
      if (received >= count || batch->ret_released_addrs[j] !=
          reinterpret_cast<uint64_t>(&values[received])) valid = false;
      ++received;
    }
    if (!batch->ret_more) break;
  }
  check_call(munmap(page, size), "munmap");
  std::cout << "samples=" << count << " split=" << split << " fault_batch=" << fail_batch << " returned=" << received
            << " ordered=" << valid << " retry_errno=" << error << std::endl;
  return !error && valid && received == count;
}
}  // namespace agnocast
