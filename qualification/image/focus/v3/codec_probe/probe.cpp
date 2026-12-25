#include <agnocast_buffer/agnocast_buffer.hpp>
#include <codec_msgs/msg/batch.hpp>
#include <codec_msgs/msg/series.hpp>
#include <rclcpp/rclcpp.hpp>
#include "endpoints.hpp"

#include <filesystem>
#include <fstream>
#include <thread>

using namespace std::chrono_literals;
using codec_msgs::msg::Batch;
using codec_msgs::msg::Series;
using Bytes = std::vector<uint8_t>;
using View = std::shared_ptr<const Bytes>;

void check(bool ok, const char * what)
{
  if (!ok)
    throw std::runtime_error(what);
}

template <class T> void fill(T & m, unsigned i)
{
  m.index = i;
  m.source = i % 2 ? std::string(257, 's') : "";
  if constexpr (std::is_same_v<T, Series>)
    m.tiles.resize(i % 4);
  for (unsigned j = 0; j < m.tiles.size(); ++j)
  {
    auto & t = m.tiles[j];
    t.label = std::string(i % 2 ? 129 : 2, 'a' + j);
    t.origin = {double(i), -double(j), 0.25};
    t.pixels.resize(i % 3 ? 4096 + j : 0, i + j);
  }
  m.auxiliary.resize(i % 3 ? 65536 : 0, i);
}

template <class T> void publish(rclcpp::Node & node, const std::string & name)
{
  auto pub = node.create_publisher<T>("/" + name, 16);
  // Check the eligibility decision separately from the payload assertions.
  // An unnoticed fallback could otherwise pass every round trip.
  auto handle = rcl_publisher_get_rmw_handle(pub->get_publisher_handle().get());
  auto & writer = *static_cast<rmw_agnocast::endpoints::Writer *>(handle->data);
  const bool packed = std::is_same_v<T, Batch>;
  check(writer.cdr_wire && bool(writer.buffer_plan) == packed, "unexpected layout");
  check(std::string(writer.application_ts->typesupport_identifier) ==
            "rosidl_typesupport_fastrtps_cpp",
        "missing codec");
  check(pub->can_loan_messages(), "publisher loans unavailable");
  std::cout << name << (packed ? " packed" : " recursive") << std::endl;
  for (unsigned i = 0; i <= 8;)
  {
    if (i % 2)
    {
      auto loan = pub->borrow_loaned_message();
      fill(loan.get(), i);
      pub->publish(std::move(loan));
    }
    else
    {
      T value;
      fill(value, i);
      pub->publish(value);
    }
    std::this_thread::sleep_for(150ms);
    if (std::filesystem::exists("go"))
      ++i;
  }
  while (!std::filesystem::exists("done"))
    std::this_thread::sleep_for(20ms);
}

template <class T>
void subscribe(rclcpp::Node & node, const std::string & name, const std::string & role)
{
  rclcpp::SubscriptionOptions options;
  // Imports and local Python publications carry full CDR. A C++ reader
  // requesting shared storage must still accept an ordinary CPU result.
  const bool view = role == "view";
  const std::string prefix = role == "back" ? "/back/" : role == "py" ? "/py/" : "/";
  if (role != "cpu")
    options.acceptable_buffer_backends = agnocast_buffer::backend;
  auto sub = node.create_subscription<T>(prefix + name, 16, [](const T &) {}, options);
  // Reuse the destination across length changes and old shared views.
  T msg;
  rclcpp::MessageInfo info;
  std::vector<View> retained;
  std::vector<Bytes> snapshots;
  unsigned next = 1;
  while (next <= 8)
  {
    if (!sub->take(msg, info))
    {
      std::this_thread::sleep_for(2ms);
      continue;
    }
    T want;
    fill(want, msg.index);
    check(msg.source == want.source && msg.tiles.size() == want.tiles.size(), "metadata");
    auto verify = [&](const auto & data, const auto & expected)
    {
      auto bytes = agnocast_buffer::try_share(data);
      check(bool(bytes) == view, "unexpected storage");
      auto reference = expected.to_vector();
      check((view ? *bytes : data.to_vector()) == reference, "payload");
      if (view && msg.index == 2)
      {
        retained.push_back(bytes);
        snapshots.push_back(reference);
      }
    };
    verify(msg.auxiliary, want.auxiliary);
    for (unsigned j = 0; j < msg.tiles.size(); ++j)
    {
      auto & t = msg.tiles[j];
      auto & w = want.tiles[j];
      check(t.label == w.label && t.origin == w.origin, "nested fields");
      verify(t.pixels, w.pixels);
    }
    if (!msg.index)
    {
      std::ofstream(name + "." + role).put('1');
      continue;
    }
    check(msg.index == next++, "sequence");
  }
  sub.reset();
  check(!view || retained.size() == 3, "missing retained fields");
  for (size_t j = 0; j < retained.size(); ++j)
    check(*retained[j] == snapshots[j], "held loan");
  std::cout << name << " " << role << " view=" << view << " passed" << std::endl;
}

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  const std::string name = argv[1], role = argv[2];
  check(std::string(rmw_get_implementation_identifier()) == "rmw_agnocast", "wrong RMW");
  {
    rclcpp::Node node(name + "_" + role);
    if (name == "batch")
    {
      if (role == "pub")
        publish<Batch>(node, name);
      else
        subscribe<Batch>(node, name, role);
    }
    else
    {
      if (role == "pub")
        publish<Series>(node, name);
      else
        subscribe<Series>(node, name, role);
    }
  }
  rclcpp::shutdown();
}
