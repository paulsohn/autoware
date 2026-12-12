#pragma once

#include <cstddef>
#include <cstdint>

namespace agnocast
{
struct initialize_agnocast_result
{
  void * mempool_ptr;
  uint64_t mempool_size;
};

extern "C" struct initialize_agnocast_result initialize_agnocast(
  const unsigned char * heaphook_version_ptr, const size_t heaphook_version_str_len);

}  // namespace agnocast
