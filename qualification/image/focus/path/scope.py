from pathlib import Path
def edit(p,before,after):
    p=Path(p)
    s=p.read_text()
    assert s.count(before)==1,before
    p.write_text(s.replace(before,after))
edit('scope/src/rmw_agnocast/src/endpoints.cpp','fixed_loan = !library && typed_wire() && has_inline_storage(*members);','''// Diagnostic only. The matching executable fills fresh messages in the
  // pool. Do not enable this path for ordinary dynamic ROS loans.
  fixed_loan = !library && typed_wire() && (has_inline_storage(*members) ||
    (topic == "/payload_0" && dlsym(RTLD_DEFAULT, "fixture_scoped_fill")));''')
dir='scope-probe/src/timing/'
edit(dir+'CMakeLists.txt','project(timing)','project(timing)\nfind_package(agnocast_transport REQUIRED)')
edit(dir+'CMakeLists.txt','      target_link_libraries(${bin} callback_isolated_executor::callback_isolated_executor)', '''      target_link_libraries(${bin} callback_isolated_executor::callback_isolated_executor agnocast_transport::agnocast_transport)
      target_link_options(${bin} PRIVATE -Wl,--export-dynamic-symbol=fixture_scoped_fill)''')
edit(dir+'sample.cpp','#include <numeric>','''#include <numeric>
#ifndef NATIVE
#include <agnocast/ipc_publisher.hpp>
#include <agnocast/ipc_utils.hpp>
extern "C" void fixture_scoped_fill() {}
struct PoolScope
{
  PoolScope() { agnocast::increment_borrowed_publisher_num(); }
  ~PoolScope() { agnocast::decrement_borrowed_publisher_num(); }
};
#endif''')
edit(dir+'sample.cpp','    if(incoming) value=*incoming;\n    else fill(value,i,size);','''    require(!incoming);
    {
#ifndef NATIVE
      PoolScope scope;
#endif
      fill(value,i,size);
    }
#ifndef NATIVE
    static const bool check = std::getenv("CHECK_POOL") != nullptr;
    if (check) {
      using agnocast::is_in_local_mempool;
      require(is_in_local_mempool(&value,sizeof(value)));
      require(is_in_local_mempool(value.poses.data(),value.poses.size()*sizeof(value.poses.front())));
      for (const auto & pose : value.poses) {
        const auto & label=pose.header.frame_id;
        require(is_in_local_mempool(label.data(),label.size()+1));
      }
    }
#endif''')
