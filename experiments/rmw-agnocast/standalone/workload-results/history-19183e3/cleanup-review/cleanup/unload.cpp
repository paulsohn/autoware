#include <agnocast/agnocast_subscription.hpp>
#include <rmw/rmw.h>
#include <rmw/qos_profiles.h>
#include <rmw/error_handling.h>
#include <rosidl_typesupport_cpp/message_type_support.hpp>
#include <std_msgs/msg/u_int64.hpp>
#include <rosidl_typesupport_introspection_cpp/message_introspection.hpp>
#include <dlfcn.h>
#include <iostream>
#include <thread>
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
  const char * library="/lib/librmw_agnocast.so";
  void * impl=dlopen(library, RTLD_LOCAL|RTLD_NOW);
  if(!impl) throw std::runtime_error(dlerror());
#define API(name) reinterpret_cast<decltype(&name)>(dlsym(impl,#name))
  static int calls=0;
  {
    rmw_context_t ctx{};
    rmw_init_options_t options{};
    if(API(rmw_init_options_init)(&options,rcutils_get_default_allocator())) return 10;
    options.enclave=strdup("/");
    if(API(rmw_init)(&options,&ctx)) return 11;
    if(API(rmw_init_options_fini)(&options)) return 12;
    auto * owner=API(rmw_create_node)(&ctx,"pin","/");
    if(!owner) return 13;
    auto ts = *get_message_typesupport_handle(
      rosidl_typesupport_cpp::get_message_type_support_handle<Message>(),
      "rosidl_typesupport_introspection_cpp");
    auto members = *static_cast<const Members *>(ts.data);
    ts.data = &members;
    void * module = nullptr;
    {
      module=dlopen(path,RTLD_NOW|RTLD_LOCAL);
      if(!module) throw std::runtime_error(dlerror());
      *static_cast<void (**)(void *)>(dlsym(module,"original"))=members.fini_function;
      *static_cast<int **>(dlsym(module,"count"))=&calls;
      members.fini_function=reinterpret_cast<void (*)(void *)>(dlsym(module,"finish"));
    }
    auto qos=rmw_qos_profile_default; qos.depth=1;
    rmw_publisher_options_t opts{};
    auto * pub=API(rmw_create_publisher)(owner,&ts,"/pin",&qos,&opts);
    if(!pub) throw std::runtime_error(rmw_get_error_string().str);
    agnocast::IpcSubscription sub("/reader","/_rmw_agnocast/v4/d87/pin/std_msgs/msg/UInt64/r/v",qos,false);
    Message msg;
    msg.data=123;
    if(API(rmw_publish)(pub,&msg,nullptr)) throw std::runtime_error("publish");
    agnocast::IpcSubscription::Loan view;
    sub.receive([&](auto loan){view=std::move(loan);});
    if(!view.get()) throw std::runtime_error("no view");
    if(mode=="ordinary") view.reset();
    if(API(rmw_destroy_publisher)(owner,pub)) return 14;
    dlclose(module);
    if(API(rmw_destroy_node)(owner) || API(rmw_shutdown)(&ctx) || API(rmw_context_fini)(&ctx)) return 15;
    auto unload=[&] {
      std::cout<<"closing RMW"<<std::endl;
      if(dlclose(impl)) throw std::runtime_error(dlerror());
      auto still=dlopen(library,RTLD_NOW|RTLD_NOLOAD);
      std::cout<<"rmw_loaded="<<bool(still)<<std::endl;
      if(still) dlclose(still);
      if(bool(still) != (mode!="ordinary")) throw std::runtime_error("unexpected RMW residency");
    };
    if(mode=="pending") unload();
    if(view.get() && static_cast<const Message *>(view.get())->data!=123) return 16;
    view.reset();
    if(mode=="race") unload();
    for(int i=0;i<200;++i) {
      if(__atomic_load_n(&calls,__ATOMIC_SEQ_CST) && !loaded()) break;
      std::this_thread::sleep_for(5ms);
    }
    if(mode=="drained" || mode=="ordinary") unload();
    std::cout<<mode<<" finalizations="<<__atomic_load_n(&calls,__ATOMIC_SEQ_CST)<<" loaded="<<loaded()<<std::endl;
    if(__atomic_load_n(&calls,__ATOMIC_SEQ_CST)!=1 || loaded()) return 3;
  }

}
