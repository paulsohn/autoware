// Provide fake header guard for cpplint
#undef AGNOCAST__TRACEPOINT_H_
#ifndef AGNOCAST__TRACEPOINT_H_
#define AGNOCAST__TRACEPOINT_H_

#undef TRACEPOINT_PROVIDER
#define TRACEPOINT_PROVIDER agnocast

#undef TRACEPOINT_INCLUDE
#define TRACEPOINT_INCLUDE "agnocast/agnocast_tracepoint_call.h"

#if !defined(_TP_H) || defined(TRACEPOINT_HEADER_MULTI_READ)
#define _TP_H

// clang-format off

#include <lttng/tracepoint.h>

TRACEPOINT_EVENT(
  TRACEPOINT_PROVIDER,
  agnocast_publish,
  TP_ARGS(
    const void *, publisher_handle_arg,
    const int64_t, entry_id_arg
  ),
  TP_FIELDS(
    ctf_integer_hex(const void *, publisher_handle, publisher_handle_arg)
    ctf_integer(const int64_t, entry_id, entry_id_arg)
  )
)

// clang-format on

#endif /* _TP_H */

#include <lttng/tracepoint-event.h>

#endif  // AGNOCAST__TRACEPOINT_H_
