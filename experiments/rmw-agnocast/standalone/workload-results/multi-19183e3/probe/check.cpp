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
  auto deadline = std::chrono::steady_clock::now() + 10s;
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
#include <agnocast_buffer/agnocast_buffer.hpp>
#include <barrier>
#include <filesystem>
#include <optional>
#include <syncstream>

using View = std::shared_ptr<const std::vector<uint8_t>>;
namespace fs=std::filesystem;
// Keep same-node rcl entity lifetime operations out of the traffic stress.
std::mutex lifecycle;
constexpr int lanes=4;
constexpr int sizes[]={8,8,4,1,9,9,8,8};
size_t size_for(int seq) {return MiB*sizes[(seq-1)%8];}
uint8_t pattern(int lane,int seq){return 1+(seq+lane*61)%251;}
std::string topic(int lane){return "multi_"+std::to_string(lane);}
void mark(std::string key) {
  std::ofstream file(key);
  require(file.good(),"create marker");
}
void consume(std::string key) {
  until([&]{return fs::remove(key);});
}

// Shared process writers fill a single pool only while all four hold loans.
// Separate processes each fill their own pool.
void write_lane(rclcpp::Node & node,int lane,int frames,int period,std::barrier<> & sync,bool shared) {
  auto key=topic(lane);
  std::unique_lock lock(lifecycle);
  auto pub=node.create_publisher<Image>(key,4);
  lock.unlock();
  auto handle=rcl_publisher_get_rmw_handle(pub->get_publisher_handle().get());
  auto ts=rosidl_typesupport_cpp::get_message_type_support_handle<Image>();
  consume(key+"fast_ready");
  consume(key+"slow_ready");
  until([&]{return pub->get_subscription_count()==2;});
  int failures=0;
  std::optional<Pressure> pool;
  for(int seq=1;seq<=frames;++seq) {
    auto start=std::chrono::steady_clock::now();
    if(seq%256==2 && !std::getenv("CONTROL")) {
      // A failed publish consumes its loan. Keep all shared reservations
      // alive on *other* loans until the last forced failure completes.
      auto held=pub->borrow_loaned_message();
      require(held.get().data.capacity()==8*MiB,"expected full reservation");
      void * raw=nullptr;
      require(rmw_borrow_loaned_message(handle,ts,&raw)==RMW_RET_OK,"borrow");
      auto & data=static_cast<Image *>(raw)->data;
      require(!data.capacity(),"second loan should copy");
      data.resize(2*MiB);
      sync.arrive_and_wait();
      if(!shared || lane==0) pool.emplace();
      sync.arrive_and_wait();
      require(rmw_publish_loaned_message(handle,raw,nullptr)==RMW_RET_BAD_ALLOC,"copy failure");
      rmw_reset_error();
      heap_check();
      sync.arrive_and_wait();
      if(shared && seq==2 && lane==0) {
        auto attempt=[](){
          agnocast::increment_borrowed_publisher_num();
          auto * volatile allocate=&std::malloc;
          auto p=allocate(2*MiB);
          agnocast::decrement_borrowed_publisher_num();
          bool ok=p!=nullptr;
          if(ok) require(agnocast::is_in_local_mempool(p,2*MiB),"wrong pool");
          std::free(p);
          return ok;
        };
        require(!attempt(),"unexpected free space");
        {
          auto released=std::move(held);
        }
        require(attempt(),"released reservation unavailable");
        std::cout<<"2 MiB refused then admitted after one reservation returned"<<std::endl;
      }
      pool.reset();
      sync.arrive_and_wait();
      ++failures;
    }
    auto loan=pub->borrow_loaned_message();
    auto & msg=loan.get();
    size_t previous=seq==1?0:size_for(seq-1);
    require(msg.data.capacity()==(previous<=8*MiB?previous:0),"reservation mismatch");
    msg.header.stamp.sec=seq;
    msg.width=lane;
    msg.data.resize(size_for(seq));
    std::fill(msg.data.begin(),msg.data.end(),pattern(lane,seq));
    pub->publish(std::move(loan));
    consume(key+"fast");
    if(seq%8==0) {
      mark(key+"resume");
      consume(key+"slow");
    }
    if(period) std::this_thread::sleep_until(start+std::chrono::milliseconds(period));
    if(!lane && seq%4096==0) std::cout<<"progress "<<seq<<std::endl;
  }
  lock.lock();
  pub.reset();
  lock.unlock();
  std::osyncstream(std::cout)<<"writer "<<lane<<" sent "<<frames<<" recovered "<<failures<<std::endl;
}

void verify(const View & view,int lane,int seq) {
  auto expected=pattern(lane,seq);
  require(view && view->size()==size_for(seq) &&
    std::all_of(view->begin(),view->end(),[=](auto b){return b==expected;}),"payload mismatch");
}
void read_lane(rclcpp::Node & node,int lane,int frames,std::string role) {
  auto key=topic(lane);
  rclcpp::SubscriptionOptions opts;
  opts.acceptable_buffer_backends=agnocast_buffer::backend;
  std::unique_lock lock(lifecycle);
  auto sub=node.create_subscription<Image>(key,2,[](Image::ConstSharedPtr){},opts);
  lock.unlock();
  mark(key+role+"_ready");
  int last=0,count=0,first=0;
  View retained;
  bool slow=role=="slow";
  for(int target=slow?8:1;target<=frames;target+=slow?8:1) {
    if(slow) consume(key+"resume");
    while(last<target) {
      Image msg;
      rclcpp::MessageInfo info;
      until([&]{return sub->take(msg,info);});
      int seq=msg.header.stamp.sec;
      require(msg.width==unsigned(lane) && seq>last && seq<=target,"order or source");
      auto view=agnocast_buffer::try_share(msg.data);
      verify(view,lane,seq);
      if(!retained) {retained=view;first=seq;}
      last=seq;
      ++count;
    }
    mark(key+role);
  }
  lock.lock();
  sub.reset();
  lock.unlock();
  until([]{return fs::exists("writers_exited");});
  verify(retained,lane,first);
  std::osyncstream(std::cout)<<role<<" "<<lane<<" received "<<count<<" latest "<<last
    <<" retained "<<first<<std::endl;
}
int main(int argc,char **argv) {
  rclcpp::init(argc,argv);
  std::string role=argv[1];
  int frames=std::stoi(argv[2]),period=std::stoi(argv[3]);
  require(frames>0 && frames%8==0,"multiple of eight required");
  bool separate=role.starts_with("writer");
  std::ifstream maps("/proc/self/maps");
  std::string row;
  bool loaded=false;
  while(std::getline(maps,row)) if(row.find("/librmw_agnocast.so")!=std::string::npos) {
    require(row.ends_with(argv[4]),"unexpected middleware");
    loaded=true;
  }
  require(loaded,"no middleware");
  {
    rclcpp::Node node("multi_"+role);
    std::barrier sync(separate?1:lanes);
    std::vector<std::jthread> threads;
    for(int i=0;i<lanes;++i) {
      if(separate && role!="writer"+std::to_string(i)) continue;
      threads.emplace_back([&,i]{
        if(separate || role=="shared") write_lane(node,i,frames,period,sync,!separate);
        else read_lane(node,i,frames,role);
      });
    }
  }
  rclcpp::shutdown();
}
