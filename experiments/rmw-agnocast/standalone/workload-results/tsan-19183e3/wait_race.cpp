#include "src/rmw_agnocast.hpp"
#include <array>
#include <iostream>
#include <cstdlib>
#include <sys/mman.h>
#include <cerrno>

void check(bool ok) {
  if (!ok) std::abort();
}

int main() {
  // Check address availability without replacing any mapping or touching the driver.
  auto addr = reinterpret_cast<void *>(0x40000000000ULL);
  constexpr size_t size = 16ULL << 30;
  void * p = mmap(addr, size, PROT_NONE,
                  MAP_PRIVATE | MAP_ANONYMOUS | MAP_FIXED_NOREPLACE, -1, 0);
  int failure = p == MAP_FAILED ? errno : 0;
  if (p != MAP_FAILED) check(munmap(p,size)==0);
  std::cout << "pool address errno=" << failure << " EEXIST=" << EEXIST << std::endl;
  constexpr int count=4, iterations=250;
  for(int i=0;i<iterations;++i) {
    rmw_agnocast::Context local;
    rmw_context_t ctx{};
    ctx.impl=reinterpret_cast<rmw_context_impl_t *>(&local);
    ctx.implementation_identifier=rmw_get_implementation_identifier();
    std::array<rmw_guard_condition_t *,count> guards{};
    std::vector<std::thread> threads;
    std::atomic<int> arrived{};
    for(auto & guard:guards) {
      guard=rmw_create_guard_condition(&ctx);
      check(guard);
      threads.emplace_back([&,g=guard]{
        auto set=rmw_create_wait_set(&ctx,1);
        check(set);
        for(int j=0;j<2;++j) {
          void * p=g->data;
          rmw_guard_conditions_t group{1,&p};
          rmw_time_t timeout{3,0};
          check(rmw_wait(nullptr,&group,nullptr,nullptr,nullptr,set,&timeout)==RMW_RET_OK);
          check(p==(j==0 ? g->data : nullptr));
          if(j==0) ++arrived;
        }
        check(rmw_destroy_wait_set(set)==RMW_RET_OK);
      });
    }
    auto registered=[&]{
      std::lock_guard lock(local.signals_mutex);
      return local.waiters.size()==count;
    };
    if(i%2==0) while(!registered()) std::this_thread::yield();
    for(auto g:guards) check(rmw_trigger_guard_condition(g)==RMW_RET_OK);
    while(arrived!=count || !registered()) std::this_thread::yield();
    check(rmw_shutdown(&ctx)==RMW_RET_OK);
    for(auto & thread:threads) thread.join();
    for(auto g:guards) check(rmw_destroy_guard_condition(g)==RMW_RET_OK);
    check(local.waiters.empty());
  }
  std::cout<<"contexts="<<iterations<<" guards="<<iterations*count<<" waits="<<iterations*count*2<<std::endl;
}
