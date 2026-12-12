#include "host_cloud.hpp"

#include <rosidl_runtime_c/primitives_sequence_functions.h>
#include <rosidl_runtime_c/string_functions.h>
#include <sensor_msgs/msg/detail/point_cloud2__functions.h>
#include <sensor_msgs/msg/detail/point_field__functions.h>

#include <algorithm>
#include <memory>

namespace
{
/// A generated C string includes the terminator in capacity but not in size.
bool valid_string(const rosidl_runtime_c__String & s)
{
  return s.data && s.size < s.capacity && s.data[s.size] == '\0';
}
}  // namespace

bool HostCloud::valid_c_input(const sensor_msgs__msg__PointCloud2 & msg)
{
  if (
    !valid_string(msg.header.frame_id) || msg.fields.size > msg.fields.capacity ||
    msg.fields.size > UINT32_MAX || (msg.fields.capacity && !msg.fields.data))
    return false;
  for (size_t i = 0; i < msg.fields.size; ++i) {
    if (!valid_string(msg.fields.data[i].name)) return false;
  }
  // A Buffer uses an opaque pointer. Only its generated serializer may interpret it.
  if (msg.data.is_rosidl_buffer) return msg.data.data != nullptr;
  return msg.data.size <= UINT32_MAX && msg.data.size <= msg.data.capacity &&
         (!msg.data.capacity || msg.data.data);
}

HostCloud::HostCloud(const sensor_msgs__msg__PointCloud2 & msg)
: height(msg.height),
  width(msg.width),
  fields(msg.fields.size),
  big_endian(msg.is_bigendian),
  point_step(msg.point_step),
  row_step(msg.row_step),
  dense(msg.is_dense)
{
  header.stamp.sec = msg.header.stamp.sec;
  header.stamp.nanosec = msg.header.stamp.nanosec;
  header.frame_id.assign(msg.header.frame_id.data, msg.header.frame_id.size);
  for (size_t i = 0; i < fields.size(); ++i) {
    const auto & src = msg.fields.data[i];
    fields[i].name.assign(src.name.data, src.name.size);
    fields[i].offset = src.offset;
    fields[i].datatype = src.datatype;
    fields[i].count = src.count;
  }
  // Preserve row padding and avoid pointer arithmetic on an empty sequence.
  if (msg.data.size) bytes.assign(msg.data.data, msg.data.data + msg.data.size);
}

void HostCloud::restore_c(sensor_msgs__msg__PointCloud2 & dst) const
{
  // Build a complete replacement before touching the caller's initialized message.
  // A failed take leaves both the previous contents and the queued loan intact.
  std::unique_ptr<sensor_msgs__msg__PointCloud2, decltype(&sensor_msgs__msg__PointCloud2__destroy)>
    out(sensor_msgs__msg__PointCloud2__create(), sensor_msgs__msg__PointCloud2__destroy);
  if (!out) throw std::bad_alloc();
  out->header.stamp.sec = header.stamp.sec;
  out->header.stamp.nanosec = header.stamp.nanosec;
  out->height = height;
  out->width = width;
  out->is_bigendian = big_endian;
  out->point_step = point_step;
  out->row_step = row_step;
  out->is_dense = dense;
  if (!rosidl_runtime_c__String__assignn(
        &out->header.frame_id, header.frame_id.data(), header.frame_id.size()))
    throw std::bad_alloc();
  if (!sensor_msgs__msg__PointField__Sequence__init(&out->fields, fields.size()))
    throw std::bad_alloc();
  for (size_t i = 0; i < fields.size(); ++i) {
    auto & field = out->fields.data[i];
    const auto & src = fields[i];
    if (!rosidl_runtime_c__String__assignn(&field.name, src.name.data(), src.name.size()))
      throw std::bad_alloc();
    field.offset = src.offset;
    field.datatype = src.datatype;
    field.count = src.count;
  }
  if (!rosidl_runtime_c__uint8__Sequence__init(&out->data, bytes.size())) throw std::bad_alloc();
  if (!bytes.empty()) std::copy(bytes.begin(), bytes.end(), out->data.data);
  // Generated sequence finalization respects owns_rosidl_buffer. Leave a borrowed
  // backend with its owner when replacing the destination with private CPU bytes.
  std::swap(dst, *out);
}
