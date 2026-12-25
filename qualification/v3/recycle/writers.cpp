#include <rclcpp/rclcpp.hpp>
#include <nav_msgs/msg/path.hpp>
#include <dlfcn.h>
#include <thread>
#include <iostream>
#include <stdexcept>
#include <array>

using Path = nav_msgs::msg::Path;
using Pub = rclcpp::Publisher<Path>::SharedPtr;

static void require(bool ok) {
  if (!ok) throw std::runtime_error("writer budget check failed");
}

int main(int argc, char ** argv) {
  rclcpp::init(argc,argv);
  auto volume=reinterpret_cast<size_t(*)()>(dlsym(RTLD_DEFAULT,"agnocast_thread_volume"));
  require(volume!=nullptr);
  auto node=std::make_shared<rclcpp::Node>("budget_probe");
  auto create=[&](int i) {return node->create_publisher<Path>("/writer_"+std::to_string(i),
    rclcpp::QoS(1).transient_local());};
  Path input;
  input.poses.resize(512);
  for (auto & p: input.poses) p.header.frame_id.assign(6000,'a');
  auto cost=[&](const Pub & writer) {
    size_t delta=0;
    for (int i=0;i<8;++i) {
      const auto before=volume();
      writer->publish(input);
      delta=volume()-before;
    }
    return delta;
  };
  auto first=create(1), second=create(2), third=create(3);
  auto a=cost(first), b=cost(second), c=cost(third);
  std::cout<<"steady "<<a<<" "<<b<<" "<<c<<std::endl;
  require(a<4096 && b<4096 && c>3000000);
  first.reset();
  auto d=cost(third);
  std::cout<<"after destruction "<<d<<std::endl;
  require(d<4096);
  second.reset();
  third.reset();
  for (auto & p: input.poses) p.header.frame_id.resize(96);
  for(int turn=0;turn<8;++turn) {
    auto writer=create(4);
    std::array<std::thread,4> threads;
    for(auto & t : threads) t=std::thread([&] {
      for(int i=0;i<8;++i) cost(writer);
    });
    for(auto & t : threads) t.join();
    require(cost(writer)<4096);
  }
  std::cout<<"concurrent sends passed"<<std::endl;
  node.reset();
  rclcpp::shutdown();
}
