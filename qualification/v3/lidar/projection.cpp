// Optional replay adapter. Keep the NumPy projection identical, but pin a
// typed C++ subscription until its synchronous Python callback returns.
#include <agnocast_buffer/agnocast_buffer.hpp>
#include <rclcpp/rclcpp.hpp>
#include <sensor_msgs/msg/point_cloud2.hpp>

#include <thread>

namespace
{
using Cloud = sensor_msgs::msg::PointCloud2;
using Project = void (*)(int64_t, uint32_t, uint32_t, const uint8_t *);
struct Projection
{
  rclcpp::Node::SharedPtr node = std::make_shared<rclcpp::Node>("typed_projection");
  rclcpp::Publisher<Cloud>::SharedPtr pub =
    node->create_publisher<Cloud>("/input", rclcpp::SensorDataQoS());
  rclcpp::Subscription<Cloud>::SharedPtr sub;
  rclcpp::executors::SingleThreadedExecutor executor;
  bool view = std::getenv("PROJECTION_VIEW");
  size_t count{};
  std::thread worker;

  explicit Projection(Project project)
  {
    rclcpp::SubscriptionOptions options;
    if (view) options.acceptable_buffer_backends = agnocast_buffer::backend;
    sub = node->create_subscription<Cloud>(
      "/perception/cloud", rclcpp::SensorDataQoS(), [this, project](Cloud::ConstSharedPtr msg) {
        const auto owner = agnocast_buffer::try_share(msg->data);
        if (bool(owner) != view || msg->header.frame_id != "base_link")
          throw std::runtime_error("unexpected projection input");
        const auto & bytes = owner ? *owner : static_cast<const std::vector<uint8_t> &>(msg->data);
        if (bytes.size() != size_t(msg->width) * msg->point_step || msg->point_step < 12)
          throw std::runtime_error("bad projection stride");
        project(rclcpp::Time(msg->header.stamp).nanoseconds(), msg->width, msg->point_step, bytes.data());
        ++count;
      }, options);
    executor.add_node(node);
    worker = std::thread([this] { executor.spin(); });
  }

  ~Projection()
  {
    executor.cancel();
    worker.join();
    std::fprintf(stderr, "projection_input views=%zu cpu=%zu\n", view ? count : 0, view ? 0 : count);
  }
};
std::unique_ptr<Projection> projection;
}  // namespace

extern "C" void start_projection(Project project)
{
  rclcpp::init(0, nullptr, rclcpp::InitOptions{}, rclcpp::SignalHandlerOptions::None);
  projection = std::make_unique<Projection>(project);
}

extern "C" bool projection_matched()
{
  return projection->sub->get_publisher_count() && projection->pub->get_subscription_count();
}

extern "C" void publish_xyz(int64_t stamp, uint32_t count, const uint8_t * xyz)
{
  Cloud msg;
  msg.header.stamp = rclcpp::Time(stamp);
  msg.header.frame_id = "base_link";
  msg.height = 1;
  msg.width = count;
  msg.is_dense = true;
  msg.point_step = 12;
  msg.row_step = count * 12;
  for (auto name : {"x", "y", "z"}) {
    sensor_msgs::msg::PointField field;
    field.name = name;
    field.offset = msg.fields.size() * 4;
    field.datatype = field.FLOAT32;
    field.count = 1;
    msg.fields.push_back(field);
  }
  msg.data.resize(msg.row_step);
  std::memcpy(msg.data.data(), xyz, msg.row_step);
  projection->pub->publish(msg);
}

extern "C" void stop_projection()
{
  projection.reset();
  rclcpp::shutdown();
}
