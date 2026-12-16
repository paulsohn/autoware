#include <rcl/node_type_cache.h>
#include <mutex>
#include <atomic>
#include <cstdio>
#include <dlfcn.h>
static std::mutex gate;
static std::atomic<int> adds{}, drops{}, failures{};
extern "C" rcl_ret_t rcl_node_type_cache_register_type(
  const rcl_node_t *n, const rosidl_type_hash_t *h,
  const rosidl_runtime_c__type_description__TypeDescription *d,
  const rosidl_runtime_c__type_description__TypeSource__Sequence *s) {
  static auto real = reinterpret_cast<decltype(&rcl_node_type_cache_register_type)>(
    dlsym(RTLD_NEXT,"rcl_node_type_cache_register_type"));
  std::lock_guard lock(gate);
  ++adds;
  auto rc=real(n,h,d,s);
  if(rc) ++failures;
  return rc;
}
extern "C" rcl_ret_t rcl_node_type_cache_unregister_type(
  const rcl_node_t *n, const rosidl_type_hash_t *h) {
  static auto real = reinterpret_cast<decltype(&rcl_node_type_cache_unregister_type)>(
    dlsym(RTLD_NEXT,"rcl_node_type_cache_unregister_type"));
  std::lock_guard lock(gate);
  ++drops;
  auto rc=real(n,h);
  if(rc) ++failures;
  return rc;
}
__attribute__((destructor)) static void summary() {
  fprintf(stderr,"cache adds=%d drops=%d failures=%d\n",adds.load(),drops.load(),failures.load());
}
