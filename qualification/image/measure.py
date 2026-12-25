"""Generate a diagnostic overlay, keeping the candidate sources uninstrumented."""
from pathlib import Path

header = r'''
#include <chrono>
#include <cstdio>
#include <unistd.h>
struct IntervalLog {
  struct Point { const char * label; long time; };
  Point data[4000];
  unsigned size = 0;
  void mark(const char * label) {
    if (size < 4000) data[size++] = {label, std::chrono::duration_cast<std::chrono::nanoseconds>(
      std::chrono::steady_clock::now().time_since_epoch()).count()};
  }
  ~IntervalLog() {
    if (!size) return;
    char name[128];
    snprintf(name,sizeof(name),"/logs/intervals-%d-%ld",getpid(),long(gettid()));
    if (FILE * f=fopen(name,"a")) {
      for(unsigned i=0;i<size;i++) fprintf(f,"%s %ld\n",data[i].label,data[i].time);
      fclose(f);
    }
  }
};
static thread_local IntervalLog intervals;
'''
def patch(file, markers):
    path = Path('ws/src/rmw_agnocast/src') / file
    s = path.read_text()
    for line, label in markers:
        assert s.count(line)==1, line
        s=s.replace(line, 'intervals.mark("'+label+'");\n  '+line)
    path.write_text(header+s)

patch('message_codec.cpp', [
 ('SerializedMessage scratch;\n  auto & bytes = scratch.data;\n  std::vector<const Buffer *> fields;', 'begin_write'),
 ('metadata.emplace(*w.members);','create'),
 ('copy_message(*w.members, msg, metadata->get(), &fields);','walk'),
 ('auto ret = rmw_serialize(msg, w.application_ts, &bytes);\n  if (ret != RMW_RET_OK) return ret;','serialize'),
 ('w.publish_bytes(bytes, fields, transferable);','publish'),
 ('if (retired) {','begin_read'),
 ('auto ret = rmw_deserialize(&bytes, reader.native_ts, msg);','deserialize'),
 ('std::vector<Buffer *> fields;', 'collect'),
 ('auto owner = borrow ? reader.transport.retain(loan) : nullptr;', 'retain'),
 ('for (size_t i = 0; i < fields.size(); ++i) {','install'),
 ('return RMW_RET_OK;\n}\n\n/// Produce ordinary CDR', 'read_done')])
patch('endpoints.cpp', [
 ('auto loan = publisher.borrow_loaned_message(wire_size() + sizeof(SampleHeader));','allocate'),
 ('frame->cdr.assign(bytes.buffer, bytes.buffer + bytes.buffer_length);','store'),
 ('for (const auto * field : fields) {','payload'),
 ('send(std::move(loan));\n}\n\nvoid Writer::destroy','send')])
