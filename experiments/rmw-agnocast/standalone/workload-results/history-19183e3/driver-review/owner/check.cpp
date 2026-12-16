#include <agnocast/agnocast_publisher.hpp>
#include <agnocast/agnocast_subscription.hpp>
#include <rclcpp/rclcpp.hpp>
#include <fstream>
#include <iostream>
#include <vector>
using namespace std::chrono_literals;
using Writer = agnocast::TypeErasedPublisher;
void mark(const char * name) { std::ofstream(name).put('1'); }
void wait_for(const char * name) {
  for(int i=0; i<5000; ++i) {
    if(std::ifstream(name).good()) return;
    std::this_thread::sleep_for(2ms);
  }
  throw std::runtime_error(name);
}
int main(int argc, char **argv) {
  rclcpp::init(argc,argv);
  {
    const std::string mode=argv[1];
    rclcpp::Node node(mode);
    const auto qos=rclcpp::QoS(1).get_rmw_qos_profile();
    std::string topic="/orphan";
    if (mode=="reader") {
      agnocast::IpcSubscription sub("/reader",topic,qos,false);
      mark("ready");
      wait_for("published");
      agnocast::IpcSubscription::Loan held;
      sub.receive([&](auto loan) { held=std::move(loan); });
      if (!held.get()) throw std::runtime_error("no sample");
      mark("taken");
      wait_for("gone");
      std::this_thread::sleep_for(100ms);
      if (*static_cast<const int *>(held.get())!=97) throw std::runtime_error("lost sample");
      held.reset();
      mark("released");
      wait_for("fill");
      std::vector<std::unique_ptr<Writer>> writers;
      try {
        for(int i=0;i<MAX_PUBLISHER_NUM;++i)
          writers.emplace_back(std::make_unique<Writer>("/fill",topic,qos));
      } catch(const std::system_error & e) {
        std::cout<<"ERROR "<<e.what()<<std::endl;
      }
      std::cout<<"admitted="<<writers.size()<<std::endl;
      if (writers.size()!=MAX_PUBLISHER_NUM) return 3;
    } else {
      wait_for("ready");
      Writer writer("/owner",topic,qos);
      auto loan=writer.borrow_loaned_message(256);
      *static_cast<int *>(loan.get())=97;
      auto destroy=[](void * p){::operator delete(p);};
      writer.publish(std::move(loan),destroy);
      mark("published");
      wait_for("taken");
      if(mode!="active" && !writer.remove_and_release(destroy))
        throw std::runtime_error("lost pending writer");
      mark("held");
      if(mode!="graceful") for(;;) std::this_thread::sleep_for(1s);
    }
  }
  rclcpp::shutdown();
}
