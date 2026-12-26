#pragma once
#include "stats.hpp"
#include <sensor_msgs/msg/image.hpp>
#include <sensor_msgs/msg/point_cloud2.hpp>
#include <sys/socket.h>
#include <sys/wait.h>
#include <array>
#include <cstring>
#include <optional>
#include <span>
#include <thread>

// This out-of-band channel deliberately keeps the scheduling protocol constant.
// One reader retains its previous sample through receipt of the next one.
struct Channel {
  int fd;
  template <class T> void post(const T &t) const {
    static_assert(std::is_trivially_copyable_v<T>);
    require(send(fd, &t, sizeof t, MSG_NOSIGNAL) == sizeof t, "post");
  }
  template <class T> T take() const {
    T t{};
    require(recv(fd, &t, sizeof t, 0) == sizeof t, "receive");
    return t;
  }
};
using Bytes = std::span<const uint8_t>;
struct Identity {
  unsigned major, minor;
  unsigned long inode, offset;
  bool operator==(const Identity &) const = default;
};
inline Identity identity(const void *p) {
  uintptr_t lo, hi, addr = reinterpret_cast<uintptr_t>(p);
  char permissions[5]{};
  Identity id{};
  std::ifstream maps("/proc/self/maps");
  std::string line;
  while (getline(maps, line)) {
    if (std::sscanf(line.c_str(), "%lx-%lx %4s %lx %x:%x %lu", &lo, &hi, permissions, &id.offset,
                    &id.major, &id.minor, &id.inode) == 7 &&
        lo <= addr && addr < hi) {
      require(permissions[3] == 's' && id.inode, "expected a file-backed shared mapping");
      id.offset += addr - lo;
      return id;
    }
  }
  throw std::runtime_error("mapping");
}
struct Packet {
  int i;
  size_t size;
  int64_t start, ready;
  Identity id{};
  uint64_t generation{}, extent{};
  int pid{};
  unsigned index{};
  char path[128]{};
};
struct Sample {
  Bytes bytes;
  std::shared_ptr<const void> owner;
};
inline constexpr int warm = 10, rounds = 60;
inline void fill(uint8_t *data, Packet &p) {
  memset(data, p.i, p.size);
  p.ready = now_ns();
  if (p.i < warm)
    p.id = identity(data);
}
inline void verify(Bytes s, int i) {
  require(!s.empty() && std::all_of(s.begin(), s.end(), [=](uint8_t v) { return v == i; }),
          "payload");
}
template <class Provider> void publish(Channel channel, size_t size) {
  typename Provider::Writer writer;
  require(channel.take<int>() == -1, "ready");
  Usage start;
  for (int i = 0; i < rounds; i++) {
    if (std::getenv("PACED"))
      usleep(55000);
    Packet p{i, size, now_ns()};
    writer.put(p);
    channel.post(p);
    require(channel.take<int>() == i, "ack");
    if (i == warm - 1)
      start = Usage();
  }
  Usage done;
  channel.post(done.cpu() - start.cpu());
  channel.post(done.ru.ru_minflt - start.ru.ru_minflt);
  channel.post(done.ru.ru_maxrss);
}
template <class Provider, class Message> void subscribe(Channel channel, pid_t pid, size_t size) {
  typename Provider::Reader reader;
  std::vector<int64_t> prep, delivery, copy, total;
  std::optional<Sample> previous;
  std::vector<uint8_t> scratch(size);
  Usage start;
  int64_t cold = 0;
  size_t alignment = 64;
  channel.post(-1);
  for (int i = 0; i < rounds; i++) {
    Packet p = channel.take<Packet>();
    require(p.i == i && p.size == size, "order");
    if (i == 2)
      usleep(std::getenv("PACED") ? 150000 : 25000);
    auto sample = reader.get(p);
    require(sample.bytes.size() == size, "length");
    Sample held;
    {
      Message msg;
#ifdef EXPLICIT_PROVIDER
      // Keep the stock provider and its ReadHandle together.
      auto h = reader.bind(msg.data, sample, p);
      Bytes read(h->get_ptr(), size);
#else
      using Buffer = decltype(msg.data);
      msg.data = Buffer::borrow_cpu(sample.bytes, sample.owner);
      Bytes read = msg.data.read_view();
#endif
      auto view = now_ns();
      std::memcpy(scratch.data(), read.data(), size);
      auto copied = now_ns();
      require(read.data() == sample.bytes.data(), "unexpected materialization");
      if (i < warm && p.id.inode)
        require(identity(read.data()) == p.id, "different payload");
      alignment = std::min(alignment, uintptr_t(read.data()) & -uintptr_t(read.data()));
      if (!i)
        cold = view - p.ready;
      if (i >= warm) {
        prep.push_back(p.ready - p.start);
        delivery.push_back(view - p.ready);
        copy.push_back(copied - p.ready);
        total.push_back(view - p.start);
      }
      verify(scratch, i);
      if (previous)
        verify(previous->bytes, i - 1);
#ifdef EXPLICIT_PROVIDER
      held = {read, h};
#else
      auto retained = msg.data.retain_view();
      require(retained.span().data() == read.data(), "retain copied");
      held = {retained.span(), std::make_shared<decltype(retained)>(retained)};
      if (i == 1) {
        auto writable = msg.data.write_view();
        writable[0] = 0;
        require(held.bytes.front() == 1 && writable.data() != held.bytes.data(), "detachment");
      }
#endif
    }
    sample = {};
    previous = std::move(held);
    verify(previous->bytes, i);
    if (i == warm - 1)
      start = Usage();
    channel.post(i);
  }
  Usage end;
  auto cpu = channel.take<int64_t>();
  auto faults = channel.take<long>();
  auto peak = channel.take<long>();
  int status;
  require(waitpid(pid, &status, 0) == pid && status == 0, "writer exit");
  verify(previous->bytes, rounds - 1);
  previous.reset();
  std::cout << size << ',' << cold / 1000.;
  for (auto &v : {prep, delivery, copy, total})
    report(v);
  resources(start, end);
  std::cout << ',' << cpu << ',' << faults << ',' << peak << ',' << alignment << '\n';
}
template <class Provider> int exchange(int argc, char **argv) {
  require(argc == 2, "expected image or cloud");
  const bool image = std::string(argv[1]) == "image";
  const size_t size = image ? 4194304 : 1048576;
  int ends[2];
  require(!socketpair(AF_UNIX, SOCK_SEQPACKET, 0, ends), "socketpair");
  pid_t pid = fork();
  require(pid >= 0, "fork");
  alarm(30);
  if (!pid) {
    close(ends[0]);
    publish<Provider>({ends[1]}, size);
    _exit(0);
  }
  close(ends[1]);
  if (image)
    subscribe<Provider, sensor_msgs::msg::Image>({ends[0]}, pid, size);
  else
    subscribe<Provider, sensor_msgs::msg::PointCloud2>({ends[0]}, pid, size);
  return 0;
}
