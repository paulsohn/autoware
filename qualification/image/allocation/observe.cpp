// Test executable only. Observe the release lists already returned by Agnocast.
#include <agnocast/agnocast_ioctl.hpp>
#include <dlfcn.h>
#include <cstdio>
#include <cstdlib>
#include <string>
using Result = agnocast::ioctl_publish_msg_args;
struct Item { uint64_t address; Result result; };
static Item items[60];
static thread_local int current = -1;
void observing(int index) {current=index;}
void dump_releases() {
  FILE * file=fopen("/logs/release","w");
  if (!file) std::abort();
  for (const auto & item:items) {
    auto & result=item.result;
    if (!item.address || result.ret_released_num > MAX_RELEASE_NUM) std::abort();
    fprintf(file,"%lu",item.address);
    for (unsigned i=0;i<result.ret_released_num;i++) fprintf(file," %lu",result.ret_released_addrs[i]);
    fputc('\n',file);
  }
  fclose(file);
}
#ifdef NATIVE
#define CORE "_ZN8agnocast12publish_coreEPKvRKNSt7__cxx1112basic_stringIcSt11char_traitsIcESaIcEEEim"
Result observe(const void*,const std::string &,int,uint64_t) asm(CORE);
Result observe(const void* pub,const std::string & topic,int id,uint64_t address) {
  static auto next=reinterpret_cast<decltype(&observe)>(dlsym(RTLD_NEXT,CORE));
  if (!next) std::abort();
  auto result=next(pub,topic,id,address);
#else
#define CORE "_ZN8agnocast12IpcPublisher12publish_coreEm"
Result observe(void*,uint64_t) asm(CORE);
Result observe(void* pub,uint64_t address) {
  static auto handle=dlopen("libagnocast.so",RTLD_NOW|RTLD_NOLOAD);
  static auto next=reinterpret_cast<decltype(&observe)>(dlsym(handle,CORE));
  if (!handle || !next || next==&observe) std::abort();
  auto result=next(pub,address);
#endif
  if (current>=0) items[current]={address,result};
  return result;
}
