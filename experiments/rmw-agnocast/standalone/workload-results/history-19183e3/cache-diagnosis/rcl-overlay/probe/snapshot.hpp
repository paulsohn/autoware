#include <syncstream>
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>
#include <cerrno>

// Read a quiescent 2.4.1 x86-64 pool through its file. Read only headers.
// Reject a different layout instead of interpreting arbitrary payloads.
struct Stats {
  size_t used{}, live{}, free_bytes{}, max_free{}, backed{}, free_backed{}, sparse{};
};
Stats snapshot(std::string label,int seq) {
  int fd=open(("/dev/shm/agnocast@"+std::to_string(getpid())).c_str(),O_RDONLY);
  struct stat st{};
  require(fd>=0 && fstat(fd,&st)==0,"writer pool");
  constexpr size_t chunk=8ULL<<30, total=2*chunk, page=4096;
  require(st.st_size==total && sysconf(_SC_PAGESIZE)==page,"unexpected layout");
  Stats s;
  std::vector<std::pair<size_t,size_t>> vacant;
  for(size_t base=0;base<total;base+=chunk) {
    size_t cursor=base;
    while(cursor<base+chunk) {
      size_t word{};
      require(pread(fd,&word,sizeof word,cursor)==sizeof word,"read header");
      size_t size=word&~size_t(31);
      require(size && size<=base+chunk-cursor && !(word&28),"invalid block");
      if(cursor==base+chunk-32) require(word==35,"sentinel");
      else {
        require(!(word&2) && cursor+size<=base+chunk-32,"chunk boundary");
        if(word&1) {s.used+=size; ++s.live;
          if(label=="late" && s.live<12){
            std::string block(std::min(size,size_t(512)),0);
            require(pread(fd,block.data(),block.size(),cursor)==ssize_t(block.size()),"block");
            std::cout<<"live size="<<size<<" log="<<(block.find("Error in destruction")!=std::string::npos)
              <<" type="<<(block.find("unregister type")!=std::string::npos)
              <<" manual="<<(block.find("test error")!=std::string::npos)<<std::endl;
          }}
        else {
          s.free_bytes+=size;
          s.max_free=std::max(size,s.max_free);
          // Exclude free headers and partially occupied boundary pages.
          size_t start=(cursor+32+page-1)&~(page-1);
          size_t end=(cursor+size)&~(page-1);
          if(start<end) vacant.emplace_back(start,end);
        }
      }
      cursor+=size;
    }
  }
  require(s.used+s.free_bytes+64==total,"pool accounting");
  size_t j=0;
  for(off_t pos=0;pos<st.st_size;) {
    auto p=lseek(fd,pos,SEEK_DATA);
    if(p<0 && errno==ENXIO) break;
    require(p>=pos,"seek data");
    auto q=lseek(fd,p,SEEK_HOLE);
    require(q>p && q<=st.st_size,"seek hole");
    size_t start=p,end=q;
    s.backed+=end-start;
    if(end-start<=65536) s.sparse+=end-start;
    while(j<vacant.size() && vacant[j].second<=start) ++j;
    for(auto k=j;k<vacant.size() && vacant[k].first<end;++k)
      s.free_backed+=std::min(end,vacant[k].second)-std::max(start,vacant[k].first);
    pos=q;
  }
  require(s.backed==size_t(st.st_blocks)*512,"extent accounting");
  close(fd);
  std::osyncstream(std::cout)<<"sample "<<getpid()<<" "<<label<<" "<<seq<<" "<<s.used
    <<" "<<s.live<<" "<<s.free_bytes<<" "<<s.max_free<<" "<<s.backed<<" "
    <<s.free_backed<<" "<<s.sparse<<std::endl;
  return s;
}

void calibrate() {
  auto before=snapshot("start",0);
  agnocast::increment_borrowed_publisher_num();
  auto p=std::malloc(8*MiB);
  agnocast::decrement_borrowed_publisher_num();
  require(p && agnocast::is_in_local_mempool(p,8*MiB),"calibration");
  auto held=snapshot("held",0);
  std::free(p);
  auto after=snapshot("freed",0);
  require(held.live==before.live+1 && held.used-before.used>=8*MiB &&
          held.used-before.used<8*MiB+256 && before.used==after.used &&
          before.live==after.live,"calibration failed");
}
