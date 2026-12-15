#include <rclcpp/rclcpp.hpp>
#include <rclcpp/executors/events_cbg_executor/events_cbg_executor.hpp>
#include <iostream>
#include <thread>
int main(int argc,char **argv) {
  rclcpp::init(argc,argv);
  auto node = std::make_shared<rclcpp::Node>("termination_probe");
  std::thread runner([&] {
    auto run=[&](auto &exec) {
      if (std::getenv("GROUP")) {
        auto base=node->get_node_base_interface();
        exec.add_callback_group(base->get_default_callback_group(),base);
      } else {
        exec.add_node(node);
      }
      std::cout<<"ready "<<rmw_get_implementation_identifier()<<std::endl;
      exec.spin();
    };
    if (std::getenv("CONTROL")) {
      rclcpp::executors::SingleThreadedExecutor exec;
      run(exec);
    } else {
      rclcpp::executors::EventsCBGExecutor exec(rclcpp::ExecutorOptions(),1);
      run(exec);
    }
  });
  runner.join();
}
