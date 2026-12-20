#include <rcl/publisher.h>
#include <dlfcn.h>
#include <chrono>
#include <cstdio>
#include <cstring>
#include <sched.h>
#include <cstdint>
using Clock=std::chrono::steady_clock;
extern "C" rcl_ret_t rcl_publish_serialized_message(
 const rcl_publisher_t *p,const rcl_serialized_message_t *m,rmw_publisher_allocation_t *a) {
 const auto entry=Clock::now().time_since_epoch().count();
 static auto next=reinterpret_cast<decltype(&rcl_publish_serialized_message)>(dlsym(RTLD_NEXT,"rcl_publish_serialized_message"));
 const auto rc=next(p,m,a);
 const auto end=Clock::now().time_since_epoch().count();
 if(m && m->buffer_length>=24 && !std::strcmp(rcl_publisher_get_topic_name(p),"/wire")){
   int64_t stamp,id;
   std::memcpy(&id,m->buffer+4,8);
   std::memcpy(&stamp,m->buffer+m->buffer_length-8,8);
   std::fprintf(stderr,"mark,%ld,%ld,%ld,%d\n",id,entry-stamp,end-entry,sched_getcpu());
 }
 return rc;
}
