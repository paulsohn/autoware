#include <agnocast/agnocast_subscription.hpp>
#include <rclcpp/rclcpp.hpp>
#include <std_msgs/msg/u_int64.hpp>
#include <rosidl_typesupport_introspection_cpp/message_introspection.hpp>
#include <dlfcn.h>
#include <iostream>
#include <thread>
// This binary only. Refuse C++ allocations on the closing thread, never on the worker.
static thread_local bool refuse;
static thread_local unsigned attempts;
void * operator new(std::size_t n) {
  if(refuse) {
    ++attempts;
    throw std::bad_alloc();
  }
  if(auto * ptr=std::malloc(n?n:1)) return ptr;
  throw std::bad_alloc();
}
void operator delete(void * p) noexcept { std::free(p); }
void operator delete(void * p, std::size_t) noexcept { std::free(p); }

static void (*original)(void *);
static int * count;
static void finish(void * data) {
  original(data);
  __atomic_fetch_add(count, 1, __ATOMIC_SEQ_CST);
}

using namespace std::chrono_literals;
using Message = std_msgs::msg::UInt64;
using Members = rosidl_typesupport_introspection_cpp::MessageMembers;
const char * path = "/overlay/libfinalizer.so";
bool loaded() {
  auto handle = dlopen(path, RTLD_NOLOAD | RTLD_NOW);
  if (!handle) return false;
  dlclose(handle);
  return true;
}
int main(int argc, char ** argv) {
  const std::string mode=argv[1];
  rclcpp::init(argc,argv);
  static int calls = 0;
  {
    rclcpp::Node node("pin");
    auto * owner = rcl_node_get_rmw_handle(node.get_node_base_interface()->get_rcl_node_handle());
    auto ts = *get_message_typesupport_handle(
      rosidl_typesupport_cpp::get_message_type_support_handle<Message>(),
      "rosidl_typesupport_introspection_cpp");
    auto members = *static_cast<const Members *>(ts.data);
    ts.data = &members;
    void * module = nullptr;
    if(mode=="builtin" || mode=="builtin_pressure") {
      original=members.fini_function;
      count=&calls;
      members.fini_function=finish;
    } else {
      module=dlopen(path,RTLD_NOW|RTLD_LOCAL);
      if(!module) throw std::runtime_error(dlerror());
      *static_cast<decltype(original)*>(dlsym(module,"original"))=members.fini_function;
      *static_cast<int **>(dlsym(module,"count"))=&calls;
      members.fini_function=reinterpret_cast<decltype(original)>(dlsym(module,"finish"));
    }
    const auto qos=rclcpp::QoS(1).get_rmw_qos_profile();
    rmw_publisher_options_t opts{};
    auto * pub=rmw_create_publisher(owner,&ts,"/pin",&qos,&opts);
    if(!pub) throw std::runtime_error(rmw_get_error_string().str);
    agnocast::IpcSubscription sub("/reader","/_rmw_agnocast/v4/d87/pin/std_msgs/msg/UInt64/r/v",qos,false);
    Message msg;
    msg.data=123;
    if(rmw_publish(pub,&msg,nullptr)) throw std::runtime_error("publish");
    agnocast::IpcSubscription::Loan view;
    sub.receive([&](auto loan){view=std::move(loan);});
    if(!view.get()) throw std::runtime_error("no view");
    refuse=mode.ends_with("pressure");
    auto rc=rmw_destroy_publisher(owner,pub);
    refuse=false;
    std::cout<<"allocations refused="<<attempts<<std::endl;
    if(rc) throw std::runtime_error("destroy");
    if(module) dlclose(module);
    if(mode.starts_with("shutdown")) rclcpp::shutdown();
    std::this_thread::sleep_for(50ms);
    if((module && !loaded()) || __atomic_load_n(&calls,__ATOMIC_SEQ_CST) ||
       static_cast<const Message *>(view.get())->data!=123) throw std::runtime_error("early finalization");
    view.reset();
    for(int i=0;i<200;++i) {
      if(__atomic_load_n(&calls,__ATOMIC_SEQ_CST) && !loaded()) break;
      std::this_thread::sleep_for(5ms);
    }
    std::cout<<mode<<" finalizations="<<__atomic_load_n(&calls,__ATOMIC_SEQ_CST)<<" loaded="<<loaded()<<std::endl;
    if(__atomic_load_n(&calls,__ATOMIC_SEQ_CST)!=1 || loaded()) return 3;
  }
  if(!mode.starts_with("shutdown")) rclcpp::shutdown();
}
