#include <rclcpp/rclcpp.hpp>
#include <rosbag2_cpp/writer.hpp>
#include <sensor_msgs/msg/point_cloud2.hpp>
#ifdef NATIVE
#include <agnocast/agnocast.hpp>
#include <agnocast/agnocast_callback_isolated_executor.hpp>
#endif
#include <iostream>

int main(int argc, char **argv) {
  using Cloud = sensor_msgs::msg::PointCloud2;
  rclcpp::init(1,argv);
  auto node=std::make_shared<rclcpp::Node>("external_recorder");
  rosbag2_cpp::Writer writer;
  writer.open(argv[1]);
  std::string topic="/sync/left";
  auto receive=[&](const Cloud &msg) {
    Cloud local;
    local.header=msg.header;
    local.height=msg.height;
    local.width=msg.width;
    local.fields=msg.fields;
    local.is_bigendian=msg.is_bigendian;
    local.point_step=msg.point_step;
    local.row_step=msg.row_step;
    local.is_dense=msg.is_dense;
    // Native foreign CPU Buffer vtables must stay in the originating process.
    local.data=static_cast<const std::vector<uint8_t> &>(msg.data);
    writer.write(local,topic,node->now());
  };
  auto qos=rclcpp::SensorDataQoS().keep_last(8);
#ifdef NATIVE
  auto sub=agnocast::create_subscription<Cloud>(node.get(),topic,qos,
    [&](const agnocast::ipc_shared_ptr<Cloud> &msg){receive(*msg);});
  agnocast::CallbackIsolatedAgnocastExecutor exec(rclcpp::ExecutorOptions{},1);
#else
  auto sub=node->create_subscription<Cloud>(topic,qos,[&](Cloud::ConstSharedPtr msg){receive(*msg);});
  rclcpp::executors::SingleThreadedExecutor exec;
#endif
  exec.add_node(node);
  std::cout<<"REC ready"<<std::endl;
  exec.spin();
  writer.close();
}
