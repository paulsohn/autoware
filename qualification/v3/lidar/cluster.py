"""Adapt a private copy of the Universe node for explicit XYZ input storage."""
from pathlib import Path

cmake = Path("CMakeLists.txt")
s = cmake.read_text().replace("ament_package()", """
find_package(agnocast_buffer REQUIRED)
target_link_libraries(cluster agnocast_buffer::agnocast_buffer)
add_library(projection SHARED projection.cpp)
target_link_libraries(projection ${rclcpp_TARGETS} ${sensor_msgs_TARGETS} agnocast_buffer::agnocast_buffer)
install(TARGETS projection LIBRARY DESTINATION lib)
ament_package()""")
cmake.write_text(s)
path = Path("../universe/autoware_universe/perception/autoware_euclidean_cluster/src/euclidean_cluster_node.cpp")
s = path.read_text().replace("#include <memory>", "#include <agnocast_buffer/agnocast_buffer.hpp>\n#include <memory>")
s = s.replace("  pointcloud_sub_ =", """  rclcpp::SubscriptionOptions sub_options;
  if (std::getenv("PROJECTION_VIEW")) sub_options.acceptable_buffer_backends = agnocast_buffer::backend;
  pointcloud_sub_ =""").replace("this, _1));", "this, _1), sub_options);")
s = s.replace("if (input_msg->data.empty()", "if (!input_msg->data.size()")
s = s.replace("  pcl::fromROSMsg(*input_msg, *raw_pointcloud_ptr);", """
  // Mirror pcl_conversions for PCL >= 1.13.1, selecting the byte span explicitly.
  const auto owner = agnocast_buffer::try_share(input_msg->data);
  if (bool(owner) != bool(std::getenv("PROJECTION_VIEW")))
    throw std::runtime_error("unexpected cluster input storage");
  struct Counts {
    size_t views{}, cpu{};
    ~Counts() { std::fprintf(stderr, "cluster_input views=%zu cpu=%zu\\n", views, cpu); }
  };
  static Counts counts;
  if (owner) ++counts.views;
  else ++counts.cpu;
  const auto & bytes = owner ? *owner : static_cast<const std::vector<uint8_t> &>(input_msg->data);
  pcl::PCLPointCloud2 meta;
  pcl_conversions::copyPointCloud2MetaData(*input_msg, meta);
  pcl::MsgFieldMap map;
  pcl::createMapping<pcl::PointXYZ>(meta.fields, map);
  pcl::fromPCLPointCloud2(meta, *raw_pointcloud_ptr, map, bytes.data());""")
assert "sub_options);" in s and "cluster_input" in s
path.write_text(s)
