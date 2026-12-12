// Included only in the private source-process build. Keep the original route for
// Buffer-backed sequences, whose data pointer is not a contiguous byte array.
#include <sensor_msgs/msg/detail/point_cloud2__struct.h>

static void publish_c_cloud(standalone::endpoints::Writer & writer, const sensor_msgs__msg__PointCloud2 & src)
{
  Cloud meta;
  meta.header.stamp.sec = src.header.stamp.sec;
  meta.header.stamp.nanosec = src.header.stamp.nanosec;
  if (src.header.frame_id.size) meta.header.frame_id.assign(src.header.frame_id.data, src.header.frame_id.size);
  meta.height = src.height;
  meta.width = src.width;
  meta.is_bigendian = src.is_bigendian;
  meta.point_step = src.point_step;
  meta.row_step = src.row_step;
  meta.is_dense = src.is_dense;
  meta.fields.resize(src.fields.size);
  for (size_t i = 0; i < src.fields.size; ++i) {
    const auto & field = src.fields.data[i];
    auto & dst = meta.fields[i];
    if (field.name.size) dst.name.assign(field.name.data, field.name.size);
    dst.offset = field.offset;
    dst.datatype = field.datatype;
    dst.count = field.count;
  }

  auto loan = writer.native.borrow_loaned_message(
    writer.wire_size() + sizeof(standalone::endpoints::SampleHeader));
  HostCloud * wire = nullptr;
  try {
    road_mark(3);
    wire = new (loan.get()) HostCloud(meta);
    if (src.data.size) wire->bytes.assign(src.data.data, src.data.data + src.data.size);
    road_mark(4);
  } catch (...) {
    writer.native.cancel_message(std::move(loan), [wire](void * ptr) {
      if (wire) wire->~HostCloud();
      ::operator delete(ptr);
    });
    throw;
  }
  writer.send(std::move(loan));
  road_mark(5);
}
