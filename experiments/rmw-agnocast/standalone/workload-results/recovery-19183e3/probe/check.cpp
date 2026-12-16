#include <agnocast/agnocast_publisher.hpp>
#include <agnocast/agnocast_utils.hpp>
#include <rclcpp/rclcpp.hpp>
#include <rclcpp/executors/events_cbg_executor/events_cbg_executor.hpp>
#include <sensor_msgs/msg/image.hpp>
#include <atomic>
#include <thread>
#include <iostream>
#include <fstream>
using Image = sensor_msgs::msg::Image;
using namespace std::chrono_literals;
constexpr size_t MiB = 1u << 20;
void require(bool value, const char * why) {
  if (!value) throw std::runtime_error(why);
}
template<typename F> void until(F predicate) {
  auto deadline = std::chrono::steady_clock::now() + 3s;
  while (!predicate()) {
    require(std::chrono::steady_clock::now() < deadline, "progress timeout");
    std::this_thread::sleep_for(1ms);
  }
}

// Occupy virtual pool space only. Never initialize the blocks.
struct Pressure {
  std::array<void *, 512> blocks{};
  size_t count{};
  Pressure() {
    for (size_t n : {64*MiB, MiB}) {
      while (count < blocks.size()) {
        agnocast::increment_borrowed_publisher_num();
        auto p = std::malloc(n);
        agnocast::decrement_borrowed_publisher_num();
        if (!p) break;
        require(agnocast::is_in_local_mempool(p, n), "outside shared pool");
        blocks[count++] = p;
      }
    }
    require(count && count < blocks.size(), "did not reach bounded refusal");
  }
  ~Pressure() { while (count) std::free(blocks[--count]); }
};
void heap_check() {
  std::vector<uint8_t> bytes(4096);
  require(!agnocast::is_in_local_mempool(bytes.data(), bytes.size()), "allocation mode leaked");
}
void pressure(int rounds) {
  rclcpp::Node node("test_pressure");
  auto pub = node.create_publisher<Image>("pressure", 2);
  auto sub = node.create_subscription<Image>("pressure", 2, [](Image::ConstSharedPtr){});
  until([&]{return pub->get_subscription_count() == 1;});
  auto handle = rcl_publisher_get_rmw_handle(pub->get_publisher_handle().get());
  auto ts = rosidl_typesupport_cpp::get_message_type_support_handle<Image>();
  Image out;
  rclcpp::MessageInfo info;
  auto send = [&](int id, size_t expected) {
    auto loan = pub->borrow_loaned_message();
    require(loan.get().data.capacity() == expected, "reservation did not recover");
    loan.get().header.stamp.sec = id;
    loan.get().data.resize(8*MiB);
    std::fill(loan.get().data.begin(), loan.get().data.end(), uint8_t(id));
    pub->publish(std::move(loan));
    until([&]{return sub->take(out, info);});
    require(out.header.stamp.sec == id && out.data.size() == 8*MiB &&
      std::all_of(out.data.begin(),out.data.end(),[&](auto x){return x==uint8_t(id);}),"bad delivery");
  };
  send(0, 0);
  for (int i=1; i<=rounds; ++i) {
    void * raw{};
    if (i%2==0) {
      require(rmw_borrow_loaned_message(handle, ts, &raw)==RMW_RET_OK,"borrow");
      require(static_cast<Image *>(raw)->data.capacity()==8*MiB,"missing reservation");
    }
    {
      Pressure held;
      if (i==1) std::cerr << "blocks=" << held.count << std::endl;
      if (!raw) {
        require(rmw_borrow_loaned_message(handle,ts,&raw)==RMW_RET_OK,"fallback borrow");
        require(!static_cast<Image *>(raw)->data.capacity(),"reservation succeeded under pressure");
      }
      heap_check();
      auto & data = static_cast<Image *>(raw)->data;
      data.resize(2*MiB);  // Below half of the reservation, forcing a copy in either case.
      auto rc = rmw_publish_loaned_message(handle,raw,nullptr);
      if (rc!=RMW_RET_BAD_ALLOC) std::cerr << "result=" << rc << std::endl;
      require(rc==RMW_RET_BAD_ALLOC, "missing allocation error");
      rmw_reset_error();
      heap_check();
    }
    require(!sub->take(out,info),"phantom delivery");
    send(i,8*MiB);
  }
  for (int i=1;i<=rounds;++i) {
    auto loan = [&] {
      Pressure held;
      return pub->borrow_loaned_message();
    }();
    require(!loan.get().data.capacity(),"expected fallback");
    heap_check();
    loan.get().header.stamp.sec = -i;
    loan.get().data.resize(8*MiB);
    std::fill(loan.get().data.begin(),loan.get().data.end(),uint8_t(i));
    pub->publish(std::move(loan));
    until([&]{return sub->take(out,info);});
    require(out.header.stamp.sec==-i && out.data.size()==8*MiB &&
      std::all_of(out.data.begin(),out.data.end(),[&](auto x){return x==uint8_t(i);}),"bad fallback");
    send(rounds+i,8*MiB);
  }
  std::cout << "fallback=" << rounds << std::endl;
  std::cout << "recovered=" << rounds << std::endl;
}
void churn(std::string mode, int rounds) {
  rclcpp::Node source("source");
  auto pub = source.create_publisher<Image>("active", 4);
  std::jthread writer([&](std::stop_token stop){
    Image msg;
    msg.data.resize(4096);
    while (!stop.stop_requested()) {
      ++msg.header.stamp.sec;
      pub->publish(msg);
      std::this_thread::sleep_for(500us);
    }
  });
  for (int i=0;i<rounds;++i) {
    auto ctx = std::make_shared<rclcpp::Context>();
    ctx->init(0,nullptr);
    rclcpp::ExecutorOptions opts;
    opts.context=ctx;
    rclcpp::NodeOptions options;
    options.context(ctx).start_parameter_services(false).enable_rosout(false);
    auto node=std::make_shared<rclcpp::Node>("sink",options);
    std::shared_ptr<rclcpp::Executor> exec;
    using namespace rclcpp::executors;
    if(mode=="single") exec=std::make_shared<SingleThreadedExecutor>(opts);
    else if(mode=="multi") exec=std::make_shared<MultiThreadedExecutor>(opts,2);
    else exec=std::make_shared<EventsCBGExecutor>(opts,2);
    exec->add_node(node);
    std::atomic<int> entered{}, completed{};
    std::thread spinner([&]{exec->spin();});
    for(int j=1;j<=5;++j) {
      auto sub=node->create_subscription<Image>("active",4,[&,j](Image::ConstSharedPtr msg){
        require(msg->data.size()==4096 && msg->header.stamp.sec>0,"invalid sample");
        entered.store(j);
        std::this_thread::sleep_for(2ms);
        require(msg->data.size()==4096,"invalid retained sample");
        completed.store(j);
      });
      until([&]{return entered.load()==j;});
      sub.reset();
      if(j==5) {
        if(i%2) exec->cancel();
        else ctx->shutdown("under load");
      }
    }
    spinner.join();
    require(completed.load()==5,"callback did not finish");
    if(ctx->is_valid()) ctx->shutdown("after cancel");
    if(i%10==0) std::cerr << mode << " round " << i+1 << std::endl;
  }
  std::cout << mode << " shutdowns=" << rounds << " subscriptions=" << 5*rounds << std::endl;
}
int main(int argc,char **argv) try {
  rclcpp::init(argc,argv);
  std::ifstream maps("/proc/self/maps");
  std::string row;
  bool matched=false;
  while (std::getline(maps,row)) {
    if (row.find("/librmw_agnocast.so")==std::string::npos) continue;
    require(row.ends_with(argv[3]),"wrong RMW loaded");
    matched=true;
  }
  require(matched,"RMW missing");
  int rounds=std::stoi(argv[2]);
  if(std::string(argv[1])=="pool") pressure(rounds);
  else churn(argv[1],rounds);
  rclcpp::shutdown();
} catch(const std::exception &e) {
  std::cerr << e.what() << std::endl;
  return 1;
}
