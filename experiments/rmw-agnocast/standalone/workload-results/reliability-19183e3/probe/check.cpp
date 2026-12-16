#include <agnocast_buffer/agnocast_buffer.hpp>
#include <rclcpp/rclcpp.hpp>
#include <sensor_msgs/msg/image.hpp>
#include <algorithm>
#include <array>
#include <barrier>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <optional>
#include <set>
#include <thread>

using namespace std::chrono_literals;
using Image = sensor_msgs::msg::Image;
using Bytes = std::shared_ptr<const std::vector<uint8_t>>;
constexpr size_t MiB=1u<<20, limit=8*MiB;
constexpr int lanes=4;
constexpr size_t sizes[]={limit-1,limit-1,limit,limit,limit+1,limit+1,limit,limit,
  limit/2,limit,limit/2-1,16*MiB,16*MiB,MiB,MiB,0,MiB,MiB};
constexpr size_t concurrent[]={MiB,2*MiB,4*MiB,limit,limit+1,16*MiB};
void require(bool ok, const std::string &what) {
  if(!ok) throw std::runtime_error(what);
}
template<class F> void wait(F ready,const std::string &what) {
  auto end=std::chrono::steady_clock::now()+10s;
  while(!ready()) {
    require(std::chrono::steady_clock::now()<end,what);
    std::this_thread::sleep_for(1ms);
  }
}
uint8_t pattern(int id) {return 1+id%251;}
void fill(Image &m,int id,size_t size,size_t cap) {
  m.header.stamp.sec=id;
  m.width=size; m.height=1; m.step=size; m.encoding="mono8";
  m.data.resize(size);
  std::fill(m.data.begin(),m.data.end(),pattern(id));
  const bool transfer=cap && size<=cap && size>=(cap+1)/2;
  m.is_bigendian=transfer;
  m.header.frame_id=std::to_string(reinterpret_cast<uintptr_t>(m.data.data()));
}
void verify(const Bytes &bytes,int id,size_t size) {
  require(bytes && bytes->size()==size && std::all_of(bytes->begin(),bytes->end(),
    [id](auto x){return x==pattern(id);}),"bad bytes at "+std::to_string(id));
}
void writer(rclcpp::Node &node,int rounds) {
  auto p=node.create_publisher<Image>("loan_limit",8);
  require(p->can_loan_messages(),"no publisher loans");
  wait([&]{return p->get_subscription_count()==1 && std::filesystem::exists("ready");},"match");
  int id=0, batch=0, canceled=0;
  size_t previous=0;
  auto ack=[&]{
    auto path=std::to_string(batch++);
    wait([&]{return std::filesystem::exists(path);},"ack "+path);
    if(std::getenv("CLEAN_ACK")) require(std::filesystem::remove(path),"remove ack");
  };
  auto one=[&](size_t n){
    auto loan=p->borrow_loaned_message();
    auto cap=loan.get().data.capacity();
    require(cap==(previous<=limit ? previous : 0),"unexpected single capacity "+std::to_string(cap));
    fill(loan.get(),++id,n,cap);
    p->publish(std::move(loan));
    previous=n;
    ack();
  };
  for(auto n:sizes) one(n);
  for(int b=0;b<rounds;++b) {
    const size_t n=concurrent[b%std::size(concurrent)];
    one(n);
    // Borrow in parallel. All four loans stay live until all borrows finish.
    using Loan=decltype(p->borrow_loaned_message());
    std::array<std::optional<Loan>,lanes> loans;
    std::barrier start(lanes);
    {
      std::vector<std::jthread> jobs;
      for(int j=0;j<lanes;++j) jobs.emplace_back([&,j]{
        start.arrive_and_wait();
        loans[j].emplace(p->borrow_loaned_message());
      });
    }
    size_t total=0;
    for(auto &l:loans) {
      auto cap=l->get().data.capacity();
      require(cap==0 || cap==n,"unexpected reservation");
      total+=cap;
    }
    require(total==std::min<size_t>(lanes,limit/n)*n && total<=limit,"incorrect total reservation");
    // Return one loan without publishing. Release the others from new threads.
    {
      std::vector<std::jthread> jobs;
      for(int j=0;j<lanes;++j) jobs.emplace_back([&,j]{
        auto &l=loans[j];
        if(j) fill(l->get(),id+j,n,l->get().data.capacity());
        start.arrive_and_wait();
        if(j) p->publish(std::move(*l));
        l.reset();
      });
    }
    ++canceled;
    id+=lanes-1;
    ack();
    if(b%12==11) std::cout<<"batch="<<b+1<<" frames="<<id<<std::endl;
  }
  one(limit); one(limit);
  std::cout<<"published="<<id<<" cancelled="<<canceled<<std::endl;
}
void reader(rclcpp::Node &node,int rounds) {
  rclcpp::SubscriptionOptions opts;
  opts.acceptable_buffer_backends=agnocast_buffer::backend;
  auto sub=node.create_subscription<Image>("loan_limit",8,[](Image::ConstSharedPtr){},opts);
  std::ofstream("ready").close();
  int id=0,batch=0,moved=0,copied=0;
  std::map<int,std::pair<Bytes,size_t>> retained;
  auto receive=[&](int count,size_t n){
    std::set<int> seen;
    for(int j=0;j<count;++j) {
      Image m;
      rclcpp::MessageInfo info;
      wait([&]{return sub->take(m,info);},"take after "+std::to_string(id));
      int seq=m.header.stamp.sec;
      require(seq>id && seq<=id+count && seen.insert(seq).second,"duplicate or wrong batch");
      auto bytes=agnocast_buffer::try_share(m.data);
      verify(bytes,seq,n);
      if(n) {
        bool same=std::stoull(m.header.frame_id)==reinterpret_cast<uintptr_t>(bytes->data());
        require(same==bool(m.is_bigendian),"wrong transfer at "+std::to_string(seq));
        same?++moved:++copied;
      }
      if(seq==4 || seq==6 || seq==9 || seq==13) retained.emplace(seq,std::make_pair(bytes,n));
    }
    id+=count;
    std::ofstream(std::to_string(batch++)).close();
  };
  for(auto n:sizes) receive(1,n);
  for(int b=0;b<rounds;++b) {
    auto n=concurrent[b%std::size(concurrent)];
    receive(1,n);
    receive(lanes-1,n);
  }
  receive(1,limit);receive(1,limit);
  sub.reset();
  wait([]{return std::filesystem::exists("exited");},"writer exit");
  require(retained.size()==4,"retained count");
  for(auto &[seq,item]:retained) verify(item.first,seq,item.second);
  std::cout<<"received="<<id<<" moved="<<moved<<" copied="<<copied
           <<" empty="<<id-moved-copied<<" retained="<<retained.size()<<std::endl;
}
int main(int argc,char **argv) try {
  rclcpp::init(argc,argv);
  bool tx=std::string(argv[1])=="writer";
  {
    rclcpp::Node node(tx?"loan_pressure_writer":"loan_pressure_reader");
    (tx?writer:reader)(node,std::stoi(argv[2]));
  }
  rclcpp::shutdown();
} catch(const std::exception &e) {
  std::cerr<<e.what()<<std::endl;
  return 1;
}
