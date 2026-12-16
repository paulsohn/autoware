#include <rosidl_runtime_c/message_type_support_struct.h>
#include <dlfcn.h>
#include <malloc.h>
#include <unistd.h>
#include <iostream>
#include <string>

int main(int argc, char **argv)
{
  using Get = const rosidl_message_type_support_t *(*)();
  const std::string mode = argv[1];
  const char * name = "libstd_msgs__rosidl_typesupport_cpp.so";
  if (mode == "keep" && !dlopen(name,RTLD_NOW)) return 1;
  std::cout << "loader " << mode << std::endl;
  for (int i=1;i<=5000;++i) {
    if (i%100==0 && !access("/tmp/STOP",F_OK)) return 130;
    void * lib = dlopen(name, RTLD_NOW);
    if (!lib) return 2;
    auto get = reinterpret_cast<Get>(dlsym(lib,
      "rosidl_typesupport_cpp__get_message_type_support_handle__std_msgs__msg__String"));
    if (!get) return 3;
    auto handle = get();
    if (!handle) return 4;
    if (mode != "load" && !handle->func(handle,"rosidl_typesupport_introspection_cpp")) return 5;
    dlclose(lib);
    if (i==100 || i%1000==0) std::cout << "live " << i << " " << mallinfo2().uordblks << std::endl;
  }
}
