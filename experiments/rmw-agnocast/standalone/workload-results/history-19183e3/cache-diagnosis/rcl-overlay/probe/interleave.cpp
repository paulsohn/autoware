#include <rcl/node_type_cache.h>
#include <rcutils/types/hash_map.h>
#include <condition_variable>
#include <mutex>
#include <cstdio>
#include <dlfcn.h>
// Let three registrations finish their reads before the first write.
// Order the writes so no two mutations can touch the map simultaneously.
static std::mutex gate;
static std::condition_variable cv;
static int read_count=0, turn=0;
static thread_local int lane=-1;
static thread_local const void *target=nullptr;
extern "C" void set_lane(int i){lane=i;}
extern "C" rcutils_ret_t rcutils_hash_map_get(const rcutils_hash_map_t *m,const void *key,void *out){
  static auto real=reinterpret_cast<decltype(&rcutils_hash_map_get)>(dlsym(RTLD_NEXT,"rcutils_hash_map_get"));
  auto rc=real(m,key,out);
  if(target && target==key) {
    target=nullptr;
    std::unique_lock lock(gate);
    fprintf(stderr,"cache read lane %d rc %d map %p\n",lane,rc,(const void*)m);
    fprintf(stderr,"registration count read %zu\n",*static_cast<const size_t *>(out));
    ++read_count;
    cv.notify_all();
    cv.wait_for(lock,std::chrono::milliseconds(150),[]{return read_count==3 && turn==lane;});
  }
  return rc;
}
extern "C" rcl_ret_t rcl_node_type_cache_register_type(
  const rcl_node_t *n, const rosidl_type_hash_t *h,
  const rosidl_runtime_c__type_description__TypeDescription *d,
  const rosidl_runtime_c__type_description__TypeSource__Sequence *s) {
  static auto real=reinterpret_cast<decltype(&rcl_node_type_cache_register_type)>(
    dlsym(RTLD_NEXT,"rcl_node_type_cache_register_type"));
  if(lane<0) return real(n,h,d,s);
  target=h;
  auto rc=real(n,h,d,s);
  std::lock_guard lock(gate);
  fprintf(stderr,"cache write lane %d rc %d\n",lane,rc);
  ++turn;
  cv.notify_all();
  return rc;
}
