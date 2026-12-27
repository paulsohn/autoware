"""Apply only to the throwaway synchronizer after its original patches."""
from pathlib import Path

include = Path("autoware/pointcloud_preprocessor/concatenate_data")


def change(p, old, new):
    s = p.read_text()
    assert s.count(old) == 1, (p,old)
    p.write_text(s.replace(old,new))


result = include/"combine_cloud_handler_base.hpp"
change(result, "#pragma once", "#pragma once\n#include <rclcpp/loaned_message.hpp>")
change(result, "  typename PointCloudMsgT::UniquePtr concatenate_cloud_ptr", """
  std::unique_ptr<rclcpp::LoanedMessage<PointCloudMsgT>> output_loan;
  typename PointCloudMsgT::UniquePtr concatenate_cloud_ptr""")
handler = include/"combine_cloud_handler.hpp"
change(handler, "#pragma once", "#pragma once\n#include <rclcpp/publisher.hpp>")
change(handler, "  ~CombineCloudHandler() override", """  rclcpp::Publisher<sensor_msgs::msg::PointCloud2>::SharedPtr loan_publisher;
  ~CombineCloudHandler() override""")
impl = include/"concatenate_and_time_sync_node.ipp"
change(impl, "  initialize_pub_sub();", """  initialize_pub_sub();
  if (std::getenv("SYNC_FILL_LOAN")) {
    if (!concatenated_cloud_publisher_->can_loan_messages()) throw std::runtime_error("no loan");
    combine_cloud_handler_->loan_publisher = concatenated_cloud_publisher_;
  }""")
change(impl, '    if (std::getenv("SYNC_LOAN_OUTPUT")) {', """    if (auto & loan = concatenated_cloud_result.output_loan) {
      loan->get() = std::move(*concatenated_cloud_result.concatenate_cloud_ptr);
      concatenated_cloud_publisher_->publish(std::move(*loan));
    } else if (std::getenv("SYNC_LOAN_OUTPUT")) {""")
change(Path("combine_cloud_handler.cpp"), "  const auto start = sync_output_profile::now();\n  if (std::getenv", """  if (loan_publisher) {
    // Preserve the loan's reservation through the normal append loop.
    result.output_loan = std::make_unique<rclcpp::LoanedMessage<sensor_msgs::msg::PointCloud2>>(
      loan_publisher->borrow_loaned_message());
    result.concatenate_cloud_ptr->data = std::move(result.output_loan->get().data);
  }
  const auto start = sync_output_profile::now();
  if (std::getenv""")
