#pragma once
#include <sensor_msgs/msg/point_cloud2.hpp>
#include <sensor_msgs/msg/detail/point_cloud2__struct.h>

// Same-host CPU transport. Only strings, vectors and values cross processes.
using Cloud = sensor_msgs::msg::PointCloud2;
struct HostCloud
{
  /// Check generated C string and sequence storage before publication.
  static bool valid_c_input(const sensor_msgs__msg__PointCloud2 & msg);
  /// Copy a validated plain C cloud into the active shared-memory loan.
  explicit HostCloud(const sensor_msgs__msg__PointCloud2 & msg);
  /// Restore a private, independently owned C message for a plain sequence reader.
  void restore_c(sensor_msgs__msg__PointCloud2 & dst) const;
  /// Copy cloud metadata and payload into the host transport representation.
  explicit HostCloud(const Cloud & msg)
  : header(msg.header),
    height(msg.height),
    width(msg.width),
    fields(msg.fields),
    big_endian(msg.is_bigendian),
    point_step(msg.point_step),
    row_step(msg.row_step),
    bytes(msg.data.to_vector()),
    dense(msg.is_dense)
  {
  }
  /// Move the CPU byte vector into the transport object.
  explicit HostCloud(Cloud && msg)
  : header(msg.header),
    height(msg.height),
    width(msg.width),
    fields(msg.fields),
    big_endian(msg.is_bigendian),
    point_step(msg.point_step),
    row_step(msg.row_step),
    bytes(std::move(static_cast<std::vector<uint8_t> &>(msg.data))),
    dense(msg.is_dense)
  {
  }
  /// Copy cloud layout and header fields into the destination; the caller supplies the payload.
  void restore_metadata(Cloud & msg) const
  {
    msg.header = header;
    msg.height = height;
    msg.width = width;
    msg.fields = fields;
    msg.is_bigendian = big_endian;
    msg.point_step = point_step;
    msg.row_step = row_step;
    msg.is_dense = dense;
  }
  Cloud::_header_type header;
  uint32_t height, width;
  Cloud::_fields_type fields;
  bool big_endian;
  uint32_t point_step, row_step;
  std::vector<uint8_t> bytes;
  bool dense;
};
