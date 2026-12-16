#include <agnocast/node/agnocast_node.hpp>
#include <agnocast/node/agnocast_context.hpp>
#include <std_msgs/msg/u_int64.hpp>
#include <iostream>
int main(int argc, char **argv) {
  agnocast::init(argc,argv);
  {
    using Msg = std_msgs::msg::UInt64;
    agnocast::Node node("legacy");
    auto pub = node.create_publisher<Msg>("/legacy",1);
    for(unsigned i=1;i<=4200;++i) {
      auto sub = node.create_take_subscription<Msg>("/legacy",1);
      auto sample = pub->borrow_loaned_message();
      sample->data=i;
      pub->publish(std::move(sample));
      auto view=sub->take();
      if (!view || view->data!=i) throw std::runtime_error("bad legacy delivery");
      if (i==100 || i==4095 || i==4200) std::cout<<"native delivered "<<i<<std::endl;
    }
  }
  agnocast::shutdown();
}
