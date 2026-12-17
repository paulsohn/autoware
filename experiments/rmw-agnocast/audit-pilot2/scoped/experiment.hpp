#pragma once
#include <agnocast/agnocast_publisher.hpp>

extern "C" uint32_t agnocast_get_borrowed_publisher_num();

// This opt-in belongs only to the test publisher. Never carry a thread's
// allocation mode across the callback, even if the application throws.
template<class Fill>
void fill_shared(Fill fill)
{
  struct Scope {
    Scope() { agnocast::increment_borrowed_publisher_num(); }
    ~Scope() { agnocast::decrement_borrowed_publisher_num(); }
  } scope;
  fill();
}
