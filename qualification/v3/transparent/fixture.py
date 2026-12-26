#!/usr/bin/env python3
"""Reuse the ordinary benchmark application. Add instrumentation only for the ownership test."""
from pathlib import Path
import shutil
import subprocess

build = Path(__file__).resolve().parents[3] / "build"
probe = build / "ownership-probe"
probe.mkdir()
for name in ("env","build","compile"):
    shutil.copy2(build/"plan-probe"/name,probe/name)
subprocess.run(["cp","-a","--reflink=auto",build/"plan-probe/ws",probe],check=True)
payload = probe/"ws/payload"
cmake = payload/"CMakeLists.txt"
cmake.write_text(cmake.read_text().replace("IN ITEMS trajectory lane","IN ITEMS trajectory lane path"))
p = payload/"sample.cpp"
s = (build/"copy-probe/ws/payload/sample.cpp").read_text()
plan = p.read_text()
s = s[:s.index('#ifdef TYPE_scalar')] + '#ifdef TYPE_path\n' + s[s.index('#include <nav_msgs/msg/path.hpp>'):s.index('#else\n#include <sensor_msgs/msg/image.hpp>')] + '''
uintptr_t storage(const T & m){return reinterpret_cast<uintptr_t>(m.poses.data());}
#else
''' + plan[plan.index('#ifdef TYPE_lane'):plan.index('#ifndef NATIVE\n#include <agnocast/ipc_publisher.hpp>')] + '''
#endif
#include <agnocast/ipc_utils.hpp>
#include <future>
const bool audit=std::getenv("AUDIT")!=nullptr;
const bool fault=std::getenv("ADVERSARIAL")!=nullptr;
using Addresses=std::vector<uintptr_t>;
void snapshot(const T & m, Addresses & row) {
  auto add=[&](const void * p){row.push_back(reinterpret_cast<uintptr_t>(p));};
  add(&m);
  add(m.header.frame_id.data());
#ifdef TYPE_path
  add(m.poses.data());
  for (auto & pose : m.poses) add(pose.header.frame_id.data());
#else
  add(m.points.data());
#ifdef TYPE_lane
  add(m.left_bound.data());
  add(m.right_bound.data());
  for (auto & point : m.points) add(point.lane_ids.data());
#endif
#endif
}
''' + s[s.index('struct Sample'):]
s=s.replace("  auto send=",'''  std::vector<Addresses> addresses(frames);
  if (audit) for (auto & a:addresses) a.reserve(size+8);
#ifndef NATIVE
  auto unrelated=[]{
    auto s=std::make_unique<char[]>(32768);
    return agnocast::is_in_local_mempool(s.get(),32768);
  };
  if(pub && fault) {
    require(!unrelated());
    try { auto abandoned=pub->borrow_loaned_message(); throw 1; } catch(int) {}
    require(!unrelated());
    {
      auto first=pub->borrow_loaned_message();
      auto second=pub->borrow_loaned_message();
      bool before=unrelated();
      std::thread cancel([loan=std::move(first),&unrelated]() mutable {
        require(!unrelated());
        {auto other=std::move(loan);}
        require(!unrelated());
      });
      cancel.join();
      require(before==unrelated());
      std::cerr<<"unrelated_shared="<<before<<"\\n";
    }
    require(!unrelated());
    // Transfer a borrowed root after its origin thread has terminated.
    {
      auto future=std::async(std::launch::async,[&]{return pub->borrow_loaned_message();});
      auto loan=future.get();
      require(!unrelated());
    }
    require(!unrelated());
  }
#endif
  auto send=''')
s=s.replace('    auto loan=pub->borrow_loaned_message();\n#ifdef NATIVE','''#if defined(TYPE_path) && !defined(NATIVE)
    const int which=fault ? i%8 : 0;
    T external;
    if (which==1 || which==2) fill(external,i,size);
    if (which==3) external.poses.reserve(size);
#endif
    auto loan=pub->borrow_loaned_message();
#ifdef NATIVE''')
s=s.replace('    if(incoming) value=*incoming;', '''#if defined(TYPE_path) && !defined(NATIVE)
    if (which==1) value=std::move(external);
    else if (which==2) {
      fill(value,i,size);
      value.poses.back().header.frame_id=std::move(external.poses.back().header.frame_id);
    } else if (which==3) {
      value.header.stamp.sec=i;
      value.poses=std::move(external.poses);
      require(value.poses.capacity()>=size);
    } else if (which==4) {
      std::thread worker([&]{fill(value,i,size);});
      worker.join();
    } else if (which==6) {
      fill(value,i,size);
      value.poses.clear();
    } else if (which==7) {
      fill(value,i,size);
      value.poses.resize(1);
    } else
#endif
    if(incoming) value=*incoming;''')
s=s.replace('    row.output=', '''    if(audit) snapshot(value,addresses[i]);
    row.output=''')
s=s.replace('    pub->publish(std::move(loan));','''#if defined(TYPE_path) && !defined(NATIVE)
    if(which==5) {
      std::thread worker([&]{pub->publish(std::move(loan));});
      worker.join();
    } else
#endif
    pub->publish(std::move(loan));
#ifndef NATIVE
    if (fault) require(!unrelated());
#endif''')
s=s.replace('      verify(*msg,count,size);','''      if(audit) snapshot(*msg,addresses[count]);
      verify(*msg,count,size);''')
s=s.replace('  std::ofstream out(name);','''  if(audit){
    std::ofstream ids(name+".ids");
    for (const auto & a:addresses) {
      for(auto address:a) ids<<address<<" ";
      ids<<"\\n";
    }
  }
  std::ofstream out(name);''')
s=s.replace('void verify(const T & m, int i, int size) {','''void verify(const T & m, int i, int size) {
  if(std::getenv("ADVERSARIAL")){
    if(i%8==3 || i%8==6){require(m.header.stamp.sec==i && m.poses.empty());return;}
    if(i%8==7){
      require(m.poses.size()==1 && m.header.stamp.sec==i &&
        m.poses.front().pose.position.x==i*size &&
        m.poses.front().header.frame_id==std::string(label_bytes,'A'+i%26));
      return;
    }
  }''')
p.write_text(s)
subprocess.run(["bash","build"],cwd=probe,check=True,stdout=(probe/"compile.log").open("w"),stderr=subprocess.STDOUT)
