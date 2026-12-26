#include <autoware_perception_msgs/msg/detected_objects.hpp>
#include <autoware_perception_msgs/msg/predicted_objects.hpp>
#include <autoware_perception_msgs/msg/tracked_objects.hpp>
#include <autoware_planning_msgs/msg/trajectory.hpp>
#include <nav_msgs/msg/path.hpp>
#include <rclcpp/rclcpp.hpp>
#ifdef NATIVE
#include <agnocast/agnocast.hpp>
#endif

#include <array>
#include <chrono>
#include <cstdio>
#include <fstream>
#include <string>
#include <thread>
#include <type_traits>
#include <utility>
#include <vector>
#include <unistd.h>

using namespace std::chrono_literals;
using namespace autoware_perception_msgs::msg;
using autoware_planning_msgs::msg::Trajectory;
using nav_msgs::msg::Path;

void require(bool check, const char * reason)
{
  if (!check)
    throw std::runtime_error(reason);
}

enum class Mode
{
  direct,
  copy,
  move,
  no_storage,
  shared_spare,
  private_spare,
  private_live,
  shared_move,
  copy_leaf,
  copy_cleared
};
constexpr std::array names = {"direct",       "copy",          "move",         "no_storage",
                              "shared_spare", "private_spare", "private_live", "shared_move",
                              "copy_leaf",    "copy_cleared"};

// Use only the Agnocast mapping that contains this process's loan.
// No receiver reads a payload outside the mapping, even to compare values.
struct Pool
{
  uintptr_t start, end;
  // Check the address against a private mapping before opening the loan.
  static void require_private(const void * data)
  {
    std::ifstream maps("/proc/self/maps");
    std::string line;
    auto address = reinterpret_cast<uintptr_t>(data);
    while (std::getline(maps, line))
    {
      unsigned long begin, end;
      char perm[5]{};
      if (std::sscanf(line.c_str(), "%lx-%lx %4s", &begin, &end, perm) == 3 && address >= begin &&
          address < end)
      {
        require(perm[3] == 'p', "source mapping must be private");
        return;
      }
    }
    throw std::runtime_error("missing source storage");
  }

  static Pool locate(const void * root, bool writer)
  {
    std::ifstream maps("/proc/self/maps");
    std::string line;
    const auto address = reinterpret_cast<uintptr_t>(root);
    while (std::getline(maps, line))
    {
      if (line.find("/dev/shm/agnocast@") == std::string::npos)
        continue;
      unsigned long begin, end;
      char perm[5]{};
      if (std::sscanf(line.c_str(), "%lx-%lx %4s", &begin, &end, perm) != 3)
        continue;
      if (address >= begin && address < end)
      {
        require(perm[0] == 'r' && perm[3] == 's' && (perm[1] == 'w') == writer, "mapping mode");
        return {begin, end};
      }
    }
    throw std::runtime_error("loan root outside expected mapping");
  }
};

template <class M> auto & outer(M & m)
{
  if constexpr (requires { m.poses; })
    return m.poses;
  else if constexpr (requires { m.points; })
    return m.points;
  else
    return m.objects;
}

template <class M> auto & target(M & m)
{
  if constexpr (requires { m.objects; })
    return m.objects.back().shape.footprint.points;
  else
    return outer(m);
}

template <class M> void fill(M & m, int serial, bool empty)
{
  m.header.stamp.sec = serial;
  m.header.frame_id.assign(96, 'x'); // independently allocated even for empty messages
  if constexpr (requires { m.objects; })
  {
    m.objects.resize(3);
    for (auto & obj : m.objects)
    {
      obj.classification.resize(2);
      obj.classification[0].probability = 0.5f;
      obj.shape.footprint.points.resize(empty && &obj == &m.objects.back() ? 0 : 4);
      if (!obj.shape.footprint.points.empty())
        obj.shape.footprint.points.front().x = serial;
      if constexpr (std::is_same_v<M, PredictedObjects>)
      {
        obj.kinematics.predicted_paths.resize(2);
        for (auto & p : obj.kinematics.predicted_paths)
          p.path.resize(10);
      }
    }
  }
  else if (!empty)
  {
    outer(m).resize(12);
    for (auto & point : outer(m))
    {
      point.pose.position.x = serial;
      if constexpr (std::is_same_v<M, Path>)
        point.header.frame_id.assign(48, 'p');
    }
  }
}

// Record provenance without allocating scratch containers while the loan is open.
struct Trace
{
  Pool pool;
  std::array<uintptr_t, 64> pointers{};
  size_t used = 0;
  size_t private_count = 0;
  char state = '-';
  uintptr_t focus = 0;
  uintptr_t sibling = 0;
  bool outside_live = false;

  template <class V> bool inspect(const V & value, bool selected = false)
  {
    const auto addr = reinterpret_cast<uintptr_t>(value.data());
    require(used < pointers.size(), "trace capacity");
    pointers[used++] = addr;
    // A null vector has no storage. With this libstdc++ build a vector
    // retaining capacity exposes its allocation through data() even at size 0.
    if (!addr)
    {
      require(value.empty() && value.capacity() == 0, "unexpected null storage");
      if (selected)
        state = 'N';
      return true;
    }
    if (selected)
      focus = addr;
    if (addr < pool.start || addr >= pool.end)
    {
      ++private_count;
      if (selected)
        state = 'P';
      if (!value.empty())
        outside_live = true;
      return false;
    }
    require(value.size() <= value.capacity() &&
                value.capacity() <= (pool.end - addr) / sizeof(typename V::value_type),
            "range");
    if (selected)
      state = 'S';
    return true;
  }

  template <class M> void record(const M & m)
  {
    inspect(m.header.frame_id);
    if constexpr (requires { m.objects; })
    {
      if (!inspect(m.objects))
        return;
      require(m.objects.size() == 3, "unexpected object count");
      for (const auto & obj : m.objects)
      {
        inspect(obj.classification);
        sibling = reinterpret_cast<uintptr_t>(obj.classification.data());
        inspect(obj.shape.footprint.points, &obj == &m.objects.back());
        if constexpr (std::is_same_v<M, PredictedObjects>)
        {
          if (inspect(obj.kinematics.predicted_paths))
          {
            for (const auto & p : obj.kinematics.predicted_paths)
              inspect(p.path);
          }
        }
      }
    }
    else
    {
      if (!inspect(outer(m), true))
        return;
      if constexpr (std::is_same_v<M, Path>)
      {
        for (const auto & p : m.poses)
          inspect(p.header.frame_id);
      }
    }
  }

  void save(std::ostream & out, const std::string & type, int serial, Mode mode, const void * root,
            size_t capacity, uintptr_t source, bool equal) const
  {
    out << type << ' ' << serial << ' ' << names[static_cast<size_t>(mode)] << ' '
        << reinterpret_cast<uintptr_t>(root) << ' ' << state << ' ' << focus << ' ' << sibling
        << ' ' << private_count << ' ' << outside_live << ' ' << equal << ' ' << capacity << ' '
        << source;
    for (size_t i = 0; i < used; ++i)
      out << ' ' << pointers[i];
    out << '\n';
  }
};

template <class M>
void check(rclcpp::Node & node, bool writer, int ack, const std::string & name, std::ofstream & log)
{
  const std::string topic = "/allocation_" + name;
  constexpr int depth = 2;
#ifdef NATIVE
  auto pub = writer ? agnocast::create_publisher<M>(&node, topic, depth) : nullptr;
  auto sub = writer ? nullptr : agnocast::create_take_subscription<M>(&node, topic, depth);
#else
  auto pub = writer ? node.create_publisher<M>(topic, depth) : nullptr;
  auto sub = writer ? nullptr : node.create_subscription<M>(topic, depth, [](const M &) {});
  require(writer ? pub->can_loan_messages() : sub->can_loan_messages(), "loan unavailable");
#endif
  if (pub)
  {
    auto deadline = std::chrono::steady_clock::now() + 10s;
    while (!pub->get_subscription_count())
    {
      require(std::chrono::steady_clock::now() < deadline, "no subscriber");
      std::this_thread::sleep_for(5ms);
    }
  }
  Pool pool{};
  constexpr int rounds = 20;
  for (int serial = 1; serial <= rounds * static_cast<int>(names.size()); ++serial)
  {
    // Reverse every other set of ten. Every case uses a fresh loan.
    int i = (serial - 1) % names.size();
    if (((serial - 1) / names.size()) % 2)
      i = names.size() - 1 - i;
    Mode mode = static_cast<Mode>(i);
    const bool empty = mode == Mode::no_storage || mode == Mode::shared_spare ||
                       mode == Mode::private_spare || mode == Mode::copy_cleared;
    M expected;
    fill(expected, serial, empty);
    char token = 'a';
    if (writer)
    {
      M before;
      fill(before, serial, false);
      if (mode == Mode::private_spare || mode == Mode::copy_cleared)
      {
        target(before).reserve(32);
        target(before).clear();
      }
      Pool::require_private(before.header.frame_id.data());
      Pool::require_private(outer(before).data());
      Pool::require_private(target(before).data());
      auto source = reinterpret_cast<uintptr_t>(target(before).data());
      const auto initial_outer = reinterpret_cast<uintptr_t>(outer(before).data());
      const auto initial_header = reinterpret_cast<uintptr_t>(before.header.frame_id.data());
      auto loan = pub->borrow_loaned_message();
#ifdef NATIVE
      auto & msg = *loan;
#else
      auto & msg = loan.get();
#endif
      if (!pool.start)
        pool = Pool::locate(&msg, true);
      require(source && (source < pool.start || source >= pool.end), "pre-loan storage");
      if (mode == Mode::copy)
        msg = before;
      else if (mode == Mode::move)
        msg = std::move(before);
      else if (mode == Mode::direct || mode == Mode::no_storage)
        fill(msg, serial, empty);
      else
      {
        fill(msg, serial, true);
        auto & field = target(msg);
        switch (mode)
        {
        case Mode::shared_spare:
          field.reserve(32);
          break;
        case Mode::private_spare:
        case Mode::private_live:
          field = std::move(target(before));
          break;
        case Mode::shared_move:
        {
          auto inside = target(before); // copy into the active publisher pool
          source = reinterpret_cast<uintptr_t>(inside.data());
          field = std::move(inside);
          break;
        }
        case Mode::copy_leaf:
        case Mode::copy_cleared:
          field = target(before);
          break;
        default:
          throw std::runtime_error("unexpected mode");
        }
      }
      require(msg == expected, "constructed value");
      const bool moved = mode == Mode::move || mode == Mode::private_live ||
                         mode == Mode::private_spare || mode == Mode::shared_move;
      require((reinterpret_cast<uintptr_t>(target(msg).data()) == source) == moved,
              "unexpected target allocation");
      const bool private_field = mode == Mode::private_live || mode == Mode::private_spare;
      const bool moved_outer =
          mode == Mode::move ||
          (private_field && (std::is_same_v<M, Trajectory> || std::is_same_v<M, Path>));
      require((reinterpret_cast<uintptr_t>(outer(msg).data()) == initial_outer) == moved_outer,
              "outer allocation");
      require((reinterpret_cast<uintptr_t>(msg.header.frame_id.data()) == initial_header) ==
                  (mode == Mode::move),
              "header allocation");
      Trace trace{pool};
      trace.record(msg);
      if (mode == Mode::move)
        source = initial_outer;
      trace.save(log, name, serial, mode, &msg, target(msg).capacity(), source, true);
      pub->publish(std::move(loan));
      require(::read(ack, &token, 1) == 1 && token == 'a', "subscriber stopped");
    }
    else
    {
      auto verify = [&](const M & msg)
      {
        if (!pool.start)
          pool = Pool::locate(&msg, false);
        require(msg.header.stamp.sec == serial, "sequence mismatch");
        Trace trace{pool};
        trace.record(msg);
        const bool readable = trace.private_count == 0;
        if (readable)
          require(msg == expected, "value mismatch");
        if constexpr (requires { msg.objects; })
        {
          // Only inspect the sibling if its enclosing storage is shared.
          if (trace.sibling && trace.sibling >= pool.start && trace.sibling < pool.end)
          {
            require(msg.objects.back().classification == expected.objects.back().classification,
                    "shared sibling mismatch");
          }
        }
        trace.save(log, name, serial, mode, &msg, readable ? target(msg).capacity() : 0, 0,
                   readable);
      };
      auto deadline = std::chrono::steady_clock::now() + 10s;
      while (true)
      {
#ifdef NATIVE
        auto received = sub->take();
        if (received)
        {
          verify(*received);
          break;
        }
#else
        void * ptr = nullptr;
        rmw_message_info_t info{};
        auto * handle = sub->get_subscription_handle().get();
        auto rc = rcl_take_loaned_message(handle, &ptr, &info, nullptr);
        if (rc == RCL_RET_OK)
        {
          verify(*static_cast<const M *>(ptr));
          require(rcl_return_loaned_message_from_subscription(handle, ptr) == RCL_RET_OK, "return");
          break;
        }
        require(rc == RCL_RET_SUBSCRIPTION_TAKE_FAILED, "take failed");
#endif
        require(std::chrono::steady_clock::now() < deadline, "no sample");
        std::this_thread::sleep_for(100us);
      }
      require(::write(ack, &token, 1) == 1, "publisher stopped");
    }
  }
  log.flush();
  require(log.good(), "missing trace");
}

int main(int argc, char ** argv)
{
  const bool writer = std::string(argv[1]) == "writer";
  const int fd = std::stoi(argv[2]);
  rclcpp::init(argc, argv);
  {
    rclcpp::Node node(writer ? "nested_source" : "nested_sink");
    std::ofstream log(std::string(argv[1]) + ".trace");
    check<DetectedObjects>(node, writer, fd, "detected", log);
    check<TrackedObjects>(node, writer, fd, "tracked", log);
    check<PredictedObjects>(node, writer, fd, "predicted", log);
    check<Trajectory>(node, writer, fd, "trajectory", log);
    check<Path>(node, writer, fd, "path", log);
  }
  rclcpp::shutdown();
}
