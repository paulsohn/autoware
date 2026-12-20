#include <numeric>
#include "agnocast/agnocast.hpp"
#include "agnocast_sample_interfaces/msg/dynamic_size_array.hpp"
#include "agnocast_sample_interfaces/srv/sum_int_array.hpp"
#include <fstream>
#include <filesystem>
using namespace std::chrono_literals;
using T=agnocast_sample_interfaces::msg::DynamicSizeArray;
using S=agnocast_sample_interfaces::srv::SumIntArray;
int64_t now(){return std::chrono::steady_clock::now().time_since_epoch().count();}
int main(int argc,char** argv){
  std::string role=argv[1];
  bool local=std::string(argv[2])=="native";
  size_t size=std::stoul(argv[3])/8;
  rclcpp::init(argc,argv);
  auto node=rclcpp::Node::make_shared(role);
  auto spin=[&]{
    if(local){
      agnocast::CallbackIsolatedAgnocastExecutor executor;
      executor.add_node(node);
      executor.spin();
    }else rclcpp::spin(node);
  };
  if(role=="server"){
    auto server=agnocast::create_service<S>(node.get(),"sum_int_array",
      [](const agnocast::ipc_shared_ptr<S::Request>& req,const agnocast::ipc_shared_ptr<S::Response>& res){
        res->sum=std::accumulate(req->data.begin(),req->data.end(),int64_t{0});
      },rclcpp::ServicesQoS(),node->get_node_base_interface()->get_default_callback_group());
    spin();
  }else if(role=="client"){
    auto run=[&](auto client,auto make){
      std::thread thread(spin);
      if(!client->wait_for_service(15s)) std::abort();
      for(int i=1;i<=220;++i){
        auto req=make();
        req->data.assign(100,i);
        auto start=now();
        auto result=client->async_send_request(std::move(req)).get();
        auto elapsed=now()-start;
        if(result->sum!=100*i)std::abort();
        std::cout<<"sample,"<<i<<","<<elapsed<<std::endl;
      }
      rclcpp::shutdown();thread.join();
    };
    if(local){
      auto c=agnocast::create_client<S>(node.get(),"sum_int_array",rclcpp::ServicesQoS(),node->get_node_base_interface()->get_default_callback_group());
      run(c,[&]{return c->borrow_loaned_request();});
    }else run(node->create_client<S>("sum_int_array"),[]{return std::make_shared<S::Request>();});
  }else if(role=="sink"){
    int count=0;
    auto receive=[&](const T& msg){
      auto elapsed=now()-msg.data.at(0);
      if(!msg.id){std::ofstream("ready");return;}
      if(msg.id!=++count||msg.data.size()!=size||!std::all_of(msg.data.begin()+1,msg.data.end(),[&](auto v){return v==count;}))std::abort();
      std::cout<<"sample,"<<count<<","<<elapsed<<std::endl;
      if(count==120)std::ofstream("done");
    };
    if(local){
      auto sub=agnocast::create_subscription<T>(node.get(),"/wire",10,[&](const agnocast::ipc_shared_ptr<T>& m){receive(*m);},agnocast::SubscriptionOptions{});
      spin();
    }else{
      auto sub=node->create_subscription<T>("/wire",10,[&](const T& m){receive(m);});spin();
    }
  }else{
    auto run=[&](auto pub,auto make){
      std::thread thread(spin);
      auto send=[&](int i){
        auto m=make();m->id=i;m->data.assign(size,i);m->data[0]=now();pub->publish(std::move(m));
      };
      while(!std::filesystem::exists("ready")){send(0);std::this_thread::sleep_for(100ms);}
      for(int i=1;i<=120;++i){send(i);std::this_thread::sleep_for(10ms);}
      while(!std::filesystem::exists("done"))std::this_thread::sleep_for(10ms);
      rclcpp::shutdown();thread.join();
    };
    if(local){
      auto p=agnocast::create_publisher<T>(node.get(),"/wire",10);
      run(p,[&]{return p->borrow_loaned_message();});
    }else run(node->create_publisher<T>("/wire",10),[]{return std::make_unique<T>();});
  }
  if(rclcpp::ok())rclcpp::shutdown();
}
