// Exercise option B with stock Lyrical C++ messages and a local loan stand-in.
#include "host_cloud_view.hpp"

#include <rosidl_typesupport_introspection_cpp/field_types.hpp>
#include <rosidl_typesupport_introspection_cpp/message_introspection.hpp>
#include <rosidl_typesupport_introspection_cpp/message_type_support_decl.hpp>
#include <sensor_msgs/msg/point_cloud2.hpp>
#include <std_msgs/msg/string.hpp>
#include <stereo_msgs/msg/disparity_image.hpp>
#include <visualization_msgs/msg/marker_array.hpp>

#include <iostream>
#include <stdexcept>

namespace introspection = rosidl_typesupport_introspection_cpp;
using Buffer = rosidl::Buffer<uint8_t>;
using Bytes = std::vector<uint8_t>;
using View = rmw_agnocast::HostCloudView;

void check(bool condition)
{
  if (!condition) throw std::runtime_error("Buffer field check failed");
}

// Only traverse initialized, default-allocator C++ objects. A receiver must
// restore sequence sizes from metadata before looking for payload slots.
void collect(const introspection::MessageMembers & type, void * message, std::vector<Buffer *> & out)
{
  for (size_t i = 0; i < type.member_count_; ++i) {
    const auto & field = type.members_[i];
    void * value = static_cast<unsigned char *>(message) + field.offset_;
    if (field.is_rosidl_buffer_) {
      check(field.type_id_ == introspection::ROS_TYPE_UINT8 && field.is_array_);
      out.push_back(static_cast<Buffer *>(value));
    } else if (field.type_id_ == introspection::ROS_TYPE_MESSAGE) {
      const auto & nested =
        *static_cast<const introspection::MessageMembers *>(field.members_->data);
      if (field.is_array_) {
        for (size_t j = 0; j < field.size_function(value); ++j) {
          collect(nested, field.get_function(value, j), out);
        }
      } else {
        collect(nested, value, out);
      }
    }
  }
}

template<typename Message>
void exercise(Message & msg, std::vector<Buffer *> expected)
{
  const auto & type = *static_cast<const introspection::MessageMembers *>(
    introspection::get_message_type_support_handle<Message>()->data);
  std::vector<Buffer *> fields;
  collect(type, &msg, fields);
  check(fields == expected);
  std::vector<std::weak_ptr<const Bytes>> observers;
  for (size_t i = 0; i < fields.size(); ++i) {
    auto bytes = std::make_shared<Bytes>(i + 1, uint8_t(71 + i));
    observers.emplace_back(bytes);
    *fields[i] = Buffer(std::make_unique<View>(bytes));
  }
  Message copy = msg;
  std::vector<Buffer *> owned;
  collect(type, &copy, owned);
  check(owned.size() == fields.size());
  for (size_t i = 0; i < fields.size(); ++i) {
    const auto * view = dynamic_cast<const View *>(fields[i]->get_impl());
    check(view && observers[i].use_count() == 1);
    check(view->bytes().data() == observers[i].lock()->data());
    check(owned[i]->get_backend_type() == "cpu" && owned[i]->to_vector() == view->bytes());
    owned[i]->front() = 0;
    check(view->bytes().front() == 71 + i);
    *fields[i] = Buffer{};
    check(observers[i].expired());
  }
  std::cout << type.message_name_ << " slots=" << fields.size() << std::endl;
}

int main()
{
  std_msgs::msg::String plain;
  exercise(plain, {});
  sensor_msgs::msg::PointCloud2 cloud;
  exercise(cloud, {&cloud.data});
  sensor_msgs::msg::Image image;
  exercise(image, {&image.data});
  stereo_msgs::msg::DisparityImage disparity;
  exercise(disparity, {&disparity.image.data});
  visualization_msgs::msg::MarkerArray batch;
  exercise(batch, {});
  batch.markers.resize(2);
  auto & a = batch.markers[0];
  auto & b = batch.markers[1];
  exercise(batch, {&a.texture.data, &a.mesh_file.data, &b.texture.data, &b.mesh_file.data});
}
