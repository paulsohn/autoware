// Exercise the generated C ABI through real RMW endpoints. Faults are thread-local.
#include "host_cloud_view.hpp"

#include <cuda_buffer/cuda_buffer_api.hpp>
#include <rosidl_typesupport_cpp/message_type_support.hpp>
#include <fstream>

#include <sensor_msgs/msg/point_cloud2.hpp>

#include <dlfcn.h>
#include <rcutils/strdup.h>
#include <rmw/error_handling.h>
#include <rmw/qos_profiles.h>
#include <rmw/rmw.h>
#include <rosidl_runtime_c/primitives_sequence_functions.h>
#include <rosidl_runtime_c/string_functions.h>
#include <sensor_msgs/msg/detail/point_field__functions.h>
#include <sensor_msgs/msg/point_cloud2.h>

#include <algorithm>
#include <cassert>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <thread>

extern "C" uint32_t agnocast_get_borrowed_publisher_num();
thread_local int countdown = -1;
thread_local volatile bool fail_bytes = false;

void * operator new(size_t n)
{
  if (countdown >= 0 && agnocast_get_borrowed_publisher_num() && countdown-- == 0)
    throw std::bad_alloc();
  if (auto p = std::malloc(n ? n : 1)) return p;
  throw std::bad_alloc();
}
void operator delete(void * p) noexcept
{
  std::free(p);
}
void operator delete(void * p, size_t) noexcept
{
  std::free(p);
}

extern "C" bool rosidl_runtime_c__uint8__Sequence__init(
  rosidl_runtime_c__uint8__Sequence * s, size_t n)
{
  static auto init = reinterpret_cast<decltype(&rosidl_runtime_c__uint8__Sequence__init)>(
    dlsym(RTLD_NEXT, "rosidl_runtime_c__uint8__Sequence__init"));
  if (n && fail_bytes) {
    fail_bytes = false;
    return false;
  }
  return init(s, n);
}

int main(int argc, char ** argv)
{
  using namespace std::chrono;
  std::setvbuf(stdout, nullptr, _IONBF, 0);
  Dl_info loaded{};
  assert(dladdr(reinterpret_cast<void *>(&rmw_publish), &loaded));
  std::printf("RMW %s\n", loaded.dli_fname);
  auto opts = rmw_get_zero_initialized_init_options();
  assert(rmw_init_options_init(&opts, rcutils_get_default_allocator()) == RMW_RET_OK);
  opts.enclave = rcutils_strdup("/", opts.allocator);
  auto ctx = rmw_get_zero_initialized_context();
  assert(rmw_init(&opts, &ctx) == RMW_RET_OK);
  auto node = rmw_create_node(&ctx, "contract", "/");
  assert(node);
  auto ts = ROSIDL_GET_MSG_TYPE_SUPPORT(sensor_msgs, msg, PointCloud2);
  auto po = rmw_get_default_publisher_options();
  auto so = rmw_get_default_subscription_options();
  const char * topic = "/c_cloud_contract_padded";
  auto pub = rmw_create_publisher(node, ts, topic, &rmw_qos_profile_default, &po);
  auto sub = rmw_create_subscription(node, ts, topic, &rmw_qos_profile_default, &so);
  assert(pub && sub);
  auto a = sensor_msgs__msg__PointCloud2__create();
  auto b = sensor_msgs__msg__PointCloud2__create();
  auto empty = sensor_msgs__msg__PointCloud2__create();
  assert(a && b && empty);
  a->header.stamp = {-1, 123};
  assert(rosidl_runtime_c__String__assign(&a->header.frame_id, "long_frame_identifier"));
  a->height = argc > 1 ? 32768 : 2;
  a->width = 3;
  a->point_step = 8;
  a->row_step = 32;
  a->is_bigendian = a->is_dense = true;
  assert(sensor_msgs__msg__PointField__Sequence__init(&a->fields, 2));
  for (unsigned i = 0; i < 2; ++i) {
    auto & f = a->fields.data[i];
    assert(rosidl_runtime_c__String__assign(&f.name, i ? "intensity_field_long" : "x"));
    f.count = 1;
    f.datatype = 7;
    f.offset = 4 * i;
  }
  assert(rosidl_runtime_c__uint8__Sequence__init(&a->data, a->height * a->row_step));
  for (size_t i = 0; i < a->data.size; ++i) a->data.data[i] = i;
  auto publish = [&] { return rmw_publish(pub, a, nullptr); };
  // The native reader can deliver asynchronously. Time only the successful call.
  auto receive = [&](auto operation, rmw_ret_t expected = RMW_RET_OK) {
    for (int i = 0; i < 1000; ++i) {
      bool taken = false;
      auto start = steady_clock::now();
      auto result = operation(&taken);
      auto stop = steady_clock::now();
      if (taken || result != RMW_RET_OK) {
        assert(result == expected && taken == (expected == RMW_RET_OK));
        return duration<double, std::micro>(stop - start).count();
      }
      std::this_thread::sleep_for(microseconds(50));
    }
    std::abort();
  };
  auto read_cloud = [&](bool * taken) { return rmw_take(sub, b, taken, nullptr); };
  auto take = [&] { return receive(read_cloud); };
  auto equal = [&] { assert(sensor_msgs__msg__PointCloud2__are_equal(a, b)); };
  assert(publish() == RMW_RET_OK);
  a->data.data[31] ^= 255;
  take();
  a->data.data[31] ^= 255;
  equal();
  const std::string mode = argc > 1 ? argv[1] : "contract";
  if (mode == "cuda") {
    auto plain = a->data;
    auto gpu = cuda_buffer_backend::allocate_buffer(plain.size);
    {
      auto write = cuda_buffer_backend::from_output_buffer(gpu, nullptr);
      assert(cudaMemcpy(write.get_ptr(), plain.data, plain.size, cudaMemcpyHostToDevice) == cudaSuccess);
    }
    assert(gpu.get_backend_type() == "cuda");
    a->data = {reinterpret_cast<uint8_t *>(&gpu), plain.size, plain.size, true, false};
    assert(publish() == RMW_RET_OK);
    a->data = plain;
    take();
    equal();
    assert(!b->data.is_rosidl_buffer && gpu.get_backend_type() == "cuda");
    std::puts("CUDA-backed C input to private CPU output passed");
  } else if (mode == "mixed") {
    using Cloud = sensor_msgs::msg::PointCloud2;
    auto cpp = rosidl_typesupport_cpp::get_message_type_support_handle<Cloud>();
    auto reader = rmw_create_subscription(node, cpp, topic, &rmw_qos_profile_default, &so);
    auto writer = rmw_create_publisher(node, cpp, topic, &rmw_qos_profile_default, &po);
    assert(reader && writer);
    Cloud cloud;
    auto read_cpp = [&](bool * taken) { return rmw_take(reader, &cloud, taken, nullptr); };
    for (int i = 0; i < 512; ++i) {
      a->header.stamp.sec = i;
      a->data.data[31] = i;
      assert(publish() == RMW_RET_OK);
      receive(read_cpp);
      assert(cloud.header.stamp.sec == i && cloud.data.size() == a->data.size);
      take();
      equal();
      assert(rmw_publish(writer, &cloud, nullptr) == RMW_RET_OK);
      take();
      equal();
      receive(read_cpp);
      if (i % 64 == 63) {
        std::ifstream stat("/proc/self/status");
        for (std::string line; std::getline(stat, line);)
          if (line.starts_with("VmRSS:")) std::printf("round %d %s\n", i+1, line.c_str());
      }
    }
    // Leave an unread sample on each reader and retire endpoints in opposite orders.
    assert(publish() == RMW_RET_OK);
    assert(rmw_destroy_subscription(node, reader) == RMW_RET_OK);
    assert(rmw_destroy_publisher(node, writer) == RMW_RET_OK);
    std::puts("512 padded C/C++ round trips passed");
  } else if (mode == "bench") {
    std::vector<double> push, pull;
    for (int i = 0; i < 110; ++i) {
      auto t0 = steady_clock::now();
      assert(publish() == RMW_RET_OK);
      auto t1 = steady_clock::now();
      auto elapsed = take();
      equal();
      if (i < 10) continue;
      push.push_back(duration<double, std::micro>(t1 - t0).count());
      pull.push_back(elapsed);
    }
    for (auto & times : {push, pull}) {
      auto v = times;
      std::sort(v.begin(), v.end());
      std::printf("us median %.1f p95 %.1f\n", v[50], v[94]);
    }
  } else {
    assert(mode == "contract");
    assert(rmw_publish(pub, empty, nullptr) == RMW_RET_OK);
    take();
    assert(sensor_msgs__msg__PointCloud2__are_equal(empty, b));
    auto invalid = [&] {
      assert(publish() == RMW_RET_INVALID_ARGUMENT);
      rmw_reset_error();
    };
    auto capacity = a->header.frame_id.capacity;
    a->header.frame_id.capacity = a->header.frame_id.size;
    invalid();
    a->header.frame_id.capacity = capacity;
    ++a->data.size;
    invalid();
    --a->data.size;
    ++a->fields.size;
    invalid();
    --a->fields.size;
    auto & name = a->fields.data[0].name;
    name.data[name.size] = '!';
    invalid();
    name.data[name.size] = 0;
    auto plain = a->data;
    a->data.data = nullptr;
    invalid();
    a->data.is_rosidl_buffer = true;
    invalid();
    rosidl::Buffer<uint8_t> buffer;
    buffer = std::vector<uint8_t>(plain.data, plain.data + plain.size);
    a->data.data = reinterpret_cast<uint8_t *>(&buffer);
    assert(publish() == RMW_RET_OK);
    a->data = plain;
    take();
    equal();
    // Use a backend with no direct CPU pointer. Verify borrowed and owned
    // destinations independently via the lifetime of the view's backing vector.
    for (bool owned : {false, true}) {
      auto bytes = std::make_shared<std::vector<uint8_t>>(plain.data, plain.data + plain.size);
      auto view = std::make_unique<rosidl::Buffer<uint8_t>>(
        std::make_unique<rmw_agnocast::HostCloudView>(bytes));
      a->data.data = reinterpret_cast<uint8_t *>(view.get());
      a->data.is_rosidl_buffer = true;
      assert(publish() == RMW_RET_OK);
      a->data = plain;
      rosidl_runtime_c__uint8__Sequence__fini(&b->data);
      b->data = {reinterpret_cast<uint8_t *>(view.get()), plain.size, plain.size, true, owned};
      if (owned) view.release();
      take();
      equal();
      assert(!b->data.is_rosidl_buffer);
      assert(bytes.use_count() == (owned ? 1 : 2));
    }
    std::puts("padding, empty, invalid sequences and Buffer ownership passed");
    for (int n = 0; n < 16; ++n) {
      std::fprintf(stderr, "testing failure %d\n", n);
      countdown = n;
      auto result = publish();
      countdown = -1;
      assert(!agnocast_get_borrowed_publisher_num());
      if (result == RMW_RET_OK) {
        assert(n >= 5);
        std::printf("%d loan allocation failures recovered\n", n);
        take();
        equal();
        break;
      }
      assert(result == RMW_RET_BAD_ALLOC && n < 15);
      rmw_reset_error();
      assert(publish() == RMW_RET_OK);
      take();
      equal();
    }
    b->width = 99;
    assert(publish() == RMW_RET_OK);
    fail_bytes = true;
    receive(read_cloud, RMW_RET_BAD_ALLOC);
    assert(!fail_bytes && b->width == 99);
    rmw_reset_error();
    take();
    equal();
    std::puts("destination preserved and pending loan retried");

    auto serialized = rmw_get_zero_initialized_serialized_message();
    auto allocator = rcutils_get_default_allocator();
    assert(rmw_serialized_message_init(&serialized, 0, &allocator) == RMW_RET_OK);
    assert(publish() == RMW_RET_OK);
    receive(
      [&](bool * taken) { return rmw_take_serialized_message(sub, &serialized, taken, nullptr); });
    b->width = 0;
    assert(rmw_deserialize(&serialized, ts, b) == RMW_RET_OK);
    equal();
    assert(rmw_publish_serialized_message(pub, &serialized, nullptr) == RMW_RET_OK);
    take();
    equal();
    assert(rmw_serialized_message_fini(&serialized) == RMW_RET_OK);
    std::puts("serialized take and publish passed");
  }
  for (auto p : {a, b, empty}) sensor_msgs__msg__PointCloud2__destroy(p);
  assert(rmw_destroy_publisher(node, pub) == RMW_RET_OK);
  assert(rmw_destroy_subscription(node, sub) == RMW_RET_OK);
  assert(rmw_destroy_node(node) == RMW_RET_OK);
  assert(rmw_shutdown(&ctx) == RMW_RET_OK);
  assert(rmw_context_fini(&ctx) == RMW_RET_OK);
  assert(rmw_init_options_fini(&opts) == RMW_RET_OK);
}
