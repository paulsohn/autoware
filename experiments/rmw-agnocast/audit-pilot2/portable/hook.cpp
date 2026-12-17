#include "endpoints.hpp"

// Pilot-only extension. Return a same-thread cleanup action only for a live
// typed loan that may need dynamic allocations. Buffer loans use their own path.
using EndFill = void (*)() noexcept;
extern "C" EndFill rmw_begin_loan_fill_v1(const rmw_publisher_t * pub, const void * msg)
{
  using namespace rmw_agnocast;
  if (!pub || pub->implementation_identifier != id || !pub->data) return nullptr;
  auto & writer = *static_cast<endpoints::Writer *>(pub->data);
  if (writer.allocations.empty()) return nullptr;
  {
    std::lock_guard lock(writer.mutex);
    if (!writer.borrowed.count(const_cast<void *>(msg))) return nullptr;
  }
  agnocast::increment_borrowed_publisher_num();
  return []() noexcept { agnocast::decrement_borrowed_publisher_num(); };
}
