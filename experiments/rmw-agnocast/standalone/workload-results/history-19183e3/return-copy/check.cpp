#include <agnocast/agnocast_publisher.hpp>
#include <rclcpp/rclcpp.hpp>
#include "batch.hpp"

int main(int argc, char ** argv) {
  rclcpp::init(argc, argv);
  bool ok = true;
  {
    rclcpp::Node node("copy_check");
    for (int n : {1, 3, 4, 8}) {
      for (int fail = -2; fail * MAX_RELEASE_NUM < n; ++fail) {
        ok &= agnocast::copy_test(n, fail);
        if (fail >= 0) ok &= agnocast::copy_test(n, fail, true);
      }
    }
  }
  rclcpp::shutdown();
  return ok ? 0 : 1;
}
