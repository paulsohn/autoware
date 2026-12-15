from pathlib import Path
import sys

p = Path(__file__).parent / 'rmw_agnocast/src/rmw.cpp'
s = p.read_text()
k = '        size = buffer.size();'
assert s.count(k) == 1
s = s.replace(k, k + '''
        // A filter may resize to the input length and shrink after processing.
        // Predict its workspace only when it fits the existing retention bound.
        if (auto * cpu = dynamic_cast<rosidl::CpuBufferImpl<uint8_t> *>(buffer.get_impl())) {
          const auto capacity_hint = cpu->get_storage().capacity();
          if (capacity_hint <= Writer::reservation_budget && size >= (capacity_hint + 1) / 2)
            size = capacity_hint;
        }''')
if 'probe' in sys.argv:
    s = s.replace(k, k + '''
        stage_mark("size", size);
        stage_mark("capacity", buffer.capacity());
        stage_mark("reserved", capacity);''')
p.write_text(s)
