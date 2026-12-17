#include <rclcpp/rclcpp.hpp>
#include <sensor_msgs/msg/image.hpp>
#include <std_msgs/msg/string.hpp>
#include <std_msgs/msg/u_int64.hpp>

#include <dlfcn.h>
#include <fstream>
#include <iostream>
#include <thread>

extern "C" uint32_t agnocast_get_borrowed_publisher_num();
using namespace std::chrono_literals;
using Number = std_msgs::msg::UInt64;
using Text = std_msgs::msg::String;
using Image = sensor_msgs::msg::Image;

void check(bool ok, const char * why)
{
  if (!ok) throw std::runtime_error(why);
}

void fill(Number & m, unsigned value) { m.data = value; }
void fill(Text & m, unsigned value) { m.data.assign(4096, static_cast<char>(value)); }
void fill(Image & m, unsigned value) { m.data.resize(16384, value); }

template<class T>
void exercise(rclcpp::Node & node, const std::string & arm, const std::string & path, int fault)
{
  auto inject = reinterpret_cast<void (*)(int)>(dlsym(RTLD_DEFAULT, "audit_fail_next"));
  check(inject, "missing fault control");
  auto qos = rclcpp::QoS(rclcpp::KeepAll()).transient_local().reliable();
  auto pub = node.create_publisher<T>("recovery", qos);
  auto sub = node.create_subscription<T>("recovery", qos, [](const T &) {});
  auto send = [&](unsigned value) {
    if (path == "loan") {
      check(pub->can_loan_messages(), "loan unavailable");
      auto loan = pub->borrow_loaned_message();
      fill(loan.get(), value);
      pub->publish(std::move(loan));
    } else {
      T msg;
      fill(msg, value);
      if (path == "serialized") {
        rclcpp::SerializedMessage data;
        rclcpp::Serialization<T> codec;
        codec.serialize_message(&msg, &data);
        pub->publish(data);
      } else {
        pub->publish(msg);
      }
    }
  };
  auto receive = [&](unsigned value, unsigned sequence) {
    T expected, msg;
    fill(expected, value);
    rclcpp::MessageInfo info;
    auto end = std::chrono::steady_clock::now() + 2s;
    while (!sub->take(msg, info)) {
      check(std::chrono::steady_clock::now() < end, "missing sample");
      std::this_thread::sleep_for(1ms);
    }
    check(msg == expected, "wrong sample");
    check(info.get_rmw_message_info().publication_sequence_number == sequence, "sequence gap");
  };
  // Prime the Buffer reservation and occupy one of three durable history slots.
  send(1);
  receive(1, 1);
  const bool retried = arm == "retry" && fault == 1;
  const bool delivered = retried || fault == -1;
  inject(fault);
  bool failed = false;
  try {
    send(2);
  } catch (const std::exception & e) {
    failed = true;
    auto reason = fault == -1 ? "outcome unknown" : "cannot allocate history";
    check(std::string(e.what()).find(reason) != std::string::npos, e.what());
  }
  // End the fault window after this logical write even if no retry occurred.
  inject(0);
  check(failed != retried, "incorrect failure status");
  check(!agnocast_get_borrowed_publisher_num(), "allocation scope leaked");
  if (delivered) receive(2, 2);
  send(3);
  receive(3, delivered ? 3 : 2);
  if (!delivered) {
    send(4);
    receive(4, 3);
  }
  bool full = false;
  try {
    send(5);
  } catch (const std::exception & e) {
    full = std::string(e.what()).find("TRANSIENT_HISTORY_LIMIT") != std::string::npos;
  }
  check(full && !agnocast_get_borrowed_publisher_num(), "history accounting");
  std::cout << "PASS " << arm << " " << path << " fault=" << fault
            << " reported=" << failed << " delivered=" << delivered << std::endl;
}

int main(int argc, char ** argv)
{
  if (argc != 5) return 2;
  rclcpp::init(argc, argv);
  std::string arm = argv[1], type = argv[2];
  {
    rclcpp::Node node("recovery_test", rclcpp::NodeOptions().enable_rosout(false));
    std::ifstream maps("/proc/self/maps");
    std::string loaded((std::istreambuf_iterator<char>(maps)), {});
    for (std::string lib : {"rcl/lib/librcl.so", "rclcpp/lib/librclcpp.so",
        "rmw_agnocast/lib/librmw_agnocast.so", "agnocastlib/lib/libagnocast.so"}) {
      std::string prefix = "candidate";
      if (lib.find("agnocastlib/") == 0) prefix = "recovery/" + arm;
      if (lib.find("rmw_agnocast/") == 0 && arm != "original") prefix = "recovery/report";
      auto path = "/work/" + prefix + "/install/" + lib;
      check(loaded.find(path) != loaded.npos, path.c_str());
    }
    std::cout << "RUN " << arm << " " << type << " " << argv[3] << " " << argv[4] << std::endl;
    if (type == "fixed") exercise<Number>(node, arm, argv[3], std::stoi(argv[4]));
    else if (type == "text") exercise<Text>(node, arm, argv[3], std::stoi(argv[4]));
    else if (type == "image") exercise<Image>(node, arm, argv[3], std::stoi(argv[4]));
    else return 2;
  }
  rclcpp::shutdown();
}
