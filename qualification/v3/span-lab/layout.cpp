#include "exchange.hpp"
#include <diagnostic_msgs/msg/diagnostic_array.hpp>
#include <nav_msgs/msg/path.hpp>
#include <rclcpp/serialization.hpp>
#include <rclcpp/serialized_message.hpp>
#include <sys/mman.h>
#include <string_view>

// One immutable owner pins every offset, regardless of mapping address.
template <class T> struct Relative {
  uint32_t offset, count;
};
struct Arena {
  uint8_t *data;
  size_t limit;
  size_t used{}, copied{}, strings{};
  template <class T> std::span<T> allocate(size_t n, Relative<T> &ref) {
    auto aligned = (used + alignof(T) - 1) & ~(alignof(T) - 1);
    require(aligned <= limit && n <= (limit - aligned) / sizeof(T), "capacity");
    ref = {uint32_t(aligned), uint32_t(n)};
    used = aligned + sizeof(T) * n;
    auto *p = reinterpret_cast<T *>(data + aligned);
    std::uninitialized_value_construct_n(p, n);
    return {p, n};
  }
  template <class T> T &root() {
    Relative<T> ref;
    return allocate(1, ref)[0];
  }
};
struct View {
  std::shared_ptr<const void> owner;
  Bytes bytes;
  template <class T> std::span<const T> operator()(Relative<T> field) const {
    auto [offset, n] = field;
    require(offset <= bytes.size() && n <= (bytes.size() - offset) / sizeof(T), "extent");
    auto *p = bytes.data() + offset;
    require(reinterpret_cast<uintptr_t>(p) % alignof(T) == 0, "alignment");
    return {reinterpret_cast<const T *>(p), n};
  }
  template <class T> const T &root() const { return (*this)(Relative<T>{0, 1})[0]; }
};
template <class T>
  requires std::is_arithmetic_v<T>
void pack(Arena &a, T &dst, const T &src) {
  dst = src;
  a.copied += sizeof(T);
}
template <class T>
  requires std::is_arithmetic_v<T>
void unpack(const View&, T &dst, const T &src) {
  dst = src;
}
void pack(Arena &a, Relative<char> &dest, const std::string &src) {
  auto s = a.allocate(src.size(), dest);
  std::copy(src.begin(), src.end(), s.begin());
  a.copied += s.size();
  a.strings += s.size();
}
void unpack(const View& v, std::string &dest, Relative<char> src) {
  auto text = v(src);
  dest.assign(text.data(), text.size());
}
template <class T, class U> void pack(Arena &a, Relative<T> &dest, const std::vector<U> &src) {
  auto s = a.allocate(src.size(), dest);
  for (size_t i = 0; i < s.size(); i++)
    pack(a, s[i], src[i]);
}
template <class T, class U> void unpack(const View& v, std::vector<U> &dest, Relative<T> src) {
  auto s = v(src);
  dest.resize(s.size());
  for (size_t i = 0; i < s.size(); i++)
    unpack(v, dest[i], s[i]);
}
#include "layout.hpp"
using Path = nav_msgs::msg::Path;
using Diagnostics = diagnostic_msgs::msg::DiagnosticArray;
using P = nav_msgs_Path;
using D = diagnostic_msgs_DiagnosticArray;
void make(Path &p, int n, int id) {
  p.header.stamp.sec = id;
  p.poses.resize(n);
  for (int j = 0; j < n; j++) {
    auto &pose = p.poses[j];
    pose.header.frame_id.assign(j % 7 ? 80 : 0, 'x');
    pose.pose.position.x = j + id;
    pose.pose.orientation.w = 1.;
  }
}
void make(Diagnostics &d, int n, int id) {
  d.header.stamp.sec = id;
  d.status.resize(n);
  for (int j = 0; j < n; j++) {
    auto &s = d.status[j];
    s.level = j % 4;
    s.name = "lidar";
    s.message.assign(50, 'a');
    s.values.resize(j % 5);
    for (auto &kv : s.values) {
      kv.key = "measurement";
      kv.value.assign(50, '0' + j % 10);
    }
  }
}
void direct(Arena &a, P &p, int n, int id) {
  p.header.stamp.sec = id;
  int j = 0;
  for (auto &pose : a.allocate(n, p.poses)) {
    auto s = a.allocate(j % 7 ? 80 : 0, pose.header.frame_id);
    std::fill(s.begin(), s.end(), 'x');
    pose.pose.position.x = j + id;
    ++j;
    pose.pose.orientation.w = 1.;
  }
}
void direct(Arena &a, D &d, int n, int id) {
  d.header.stamp.sec = id;
  int j = 0;
  for (auto &s : a.allocate(n, d.status)) {
    s.level = j % 4;
    pack(a, s.name, "lidar");
    auto msg = a.allocate(50, s.message);
    std::fill(msg.begin(), msg.end(), 'a');
    for (auto &kv : a.allocate(j % 5, s.values)) {
      pack(a, kv.key, "measurement");
      auto val = a.allocate(50, kv.value);
      std::fill(val.begin(), val.end(), '0' + j % 10);
    }
    ++j;
  }
}
int64_t traverse(const View& v, const P &p) {
  int64_t sum = p.header.stamp.sec;
  for (const auto &pose : v(p.poses)) {
    auto label = v(pose.header.frame_id);
    sum += pose.pose.position.x + pose.pose.orientation.w + (label.empty() ? 0 : label.back());
  }
  return sum;
}
int64_t traverse(const View& v, const D &d) {
  int64_t sum = d.header.stamp.sec;
  for (const auto &s : v(d.status)) {
    sum += s.level + v(s.name).size() + v(s.message).front() + v(s.hardware_id).size();
    for (auto &kv : v(s.values))
      sum += v(kv.key).size() + v(kv.value).back();
  }
  return sum;
}
constexpr size_t capacity = 1048576;
struct Info {
  size_t len, copied, strings;
  int64_t create, ready;
};
template <class T, class R> void experiment(bool from_ros, int n, const char *label) {
  int fd = memfd_create("reloc", MFD_CLOEXEC), ends[2];
  require(fd >= 0 && !ftruncate(fd, 2 * capacity) && !socketpair(AF_UNIX, SOCK_SEQPACKET, 0, ends),
          "setup");
  auto *data = static_cast<uint8_t *>(
      mmap(nullptr, 2 * capacity, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0));
  require(data != MAP_FAILED, "map");
  auto pid = fork();
  require(pid >= 0, "fork");
  alarm(45);
  if (!pid) {
    close(ends[0]);
    Channel c{ends[1]};
    Usage before;
    for (int i = 0; i < 110; i++) {
      Arena a{data + (i % 2) * capacity, capacity};
      T msg;
      if (from_ros)
        make(msg, n, i);
      auto start = now_ns();
      auto &root = a.root<R>();
      if (from_ros)
        pack(a, root, msg);
      else
        direct(a, root, n, i);
      c.post(Info{a.used, a.copied, a.strings, start, now_ns()});
      require(c.take<int>() == i, "release");
      if (i == 9)
        before = Usage();
    }
    Usage after;
    c.post(after.cpu() - before.cpu());
    c.post(after.ru.ru_minflt - before.ru.ru_minflt);
    c.post(after.ru.ru_maxrss);
    _exit(0);
  }
  close(ends[1]);
  Channel c{ends[0]};
  auto *base = static_cast<uint8_t *>(mmap(nullptr, 2 * capacity, PROT_READ, MAP_SHARED, fd, 0));
  require(base != MAP_FAILED && base != data && identity(base) == identity(data), "rebase");
  munmap(data, 2 * capacity);
  close(fd);
  auto pin = std::shared_ptr<void>(base, [](void *p) { munmap(p, 2 * capacity); });
  std::vector<int64_t> write, delivery, visit, materialize, encode, total;
  Info info{};
  Usage start;
  int64_t last = 0;
  View previous{};
  rclcpp::Serialization<T> codec;
  for (int i = 0; i < 110; i++) {
    info = c.take<Info>();
    View v{pin, Bytes(base + i % 2 * capacity, info.len)};
    auto &root = v.root<R>();
    auto view = now_ns();
    auto sum = traverse(v, root);
    auto read = now_ns();
    T output;
    unpack(v, output, root);
    auto copied = now_ns();
    rclcpp::SerializedMessage wire;
    codec.serialize_message(&output, &wire);
    auto encoded = now_ns();
    if (i < 10) {
      T expected, decoded;
      make(expected, n, i);
      codec.deserialize_message(&wire, &decoded);
      require(expected == output && decoded == expected, "CDR mismatch");
      for (auto ref : {Relative<R>{1, 1}, Relative<R>{0, UINT32_MAX}}) {
        bool rejected = false;
        try {
          v(ref);
        } catch (const std::runtime_error &) {
          rejected = true;
        }
        require(rejected, "invalid layout");
      }
    } else {
      write.push_back(info.ready - info.create);
      delivery.push_back(view - info.ready);
      visit.push_back(read - view);
      materialize.push_back(copied - read);
      encode.push_back(encoded - copied);
      total.push_back(view - info.create);
    }
    require(root.header.stamp.sec == i && output.header.stamp.sec == i, "stale");
    if (i)
      require(traverse(previous, previous.root<R>()) == last, "retained");
    previous = v;
    last = sum;
    if (i == 9)
      start = Usage();
    c.post(i);
  }
  Usage end;
  auto cpu = c.take<int64_t>(), faults = c.take<long>(), peak = c.take<long>();
  int status;
  require(waitpid(pid, &status, 0) == pid && status == 0, "publisher exit");
  std::weak_ptr<void> watch = pin;
  pin.reset();
  require(!watch.expired(), "lost mapping");
  require(traverse(previous, previous.root<R>()) == last, "publisher dead");
  previous = {};
  require(watch.expired(), "mapping leak");
  close(ends[0]);
  std::cout << label << ',' << n << ',' << from_ros << ',' << info.len << ',' << info.copied << ','
            << info.strings;
  for (auto &v : {write, delivery, visit, materialize, encode, total})
    report(v);
  resources(start, end);
  std::cout << ',' << cpu << ',' << faults << ',' << peak << '\n' << std::flush;
}
int main() {
  for (int i = 0; i < 6; i++)
    for (bool convert : {bool(i % 2), !bool(i % 2)}) {
      if (!i) {
        experiment<Path, P>(convert, 0, "path");
        experiment<Diagnostics, D>(convert, 0, "diagnostics");
      }
      experiment<Path, P>(convert, 512, "path");
      experiment<Diagnostics, D>(convert, 128, "diagnostics");
    }
}
