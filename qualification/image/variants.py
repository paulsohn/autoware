"""Apply one isolated experiment to the staged C sources, never to the checkout."""
from pathlib import Path
import sys

root = Path('ws/src/rmw_agnocast/src')
arm = sys.argv[1]
if arm in ('E','EH'):
    path = root/'wait.cpp'
    s = path.read_text()
    s = s.replace('        if (n > 0) {','        bool lost_acquisition = false;\n        if (n > 0) {')
    start = s.index('              // Another receiver owns admission.')
    end = s.index('\n            }', start)
    s = s[:start]+'''              // With a single competing subscription the independent worker now
              // owns progress. Other direct routes still require descriptor polling.
              if (competing) lost_acquisition = true;
              else for (size_t j = first; j < stop; ++j) descriptors[j].fd = -1;'''+s[end:]
    point = '        if (awake || (timeout && Clock::now() >= end)) break;'
    assert s.count(point)==1
    s = s.replace(point,point+'''
        if (lost_acquisition) {
          // Switch under the readiness lock. A notification may have been sent
          // to the old descriptor, so recheck all predicates before sleeping.
          interest.emplace(s->waits, subs, local.changed);
          if (timeout)
            awake = local.changed.wait_until(lock, end, active);
          else {
            local.changed.wait(lock, active);
            awake = true;
          }
          break;
        }''')
    path.write_text(s)
elif arm == 'F':
    path = root/'message_codec.cpp'
    s = path.read_text()
    start = s.index('  std::vector<Buffer *> fields;')
    end = s.index('  return RMW_RET_OK;',start)
    s = s[:start]+'''  // Static plans already validated the slot count. Only dynamic layouts
  // need to enumerate the destination before changing any payloads.
  if (!frame.metadata) {
    size_t count = 0;
    visit([&](Buffer &) { ++count; });
    if (count != frame.payloads.size()) throw std::runtime_error("Buffer count mismatch");
  }
  auto owner = borrow ? reader.transport.retain(loan) : nullptr;
  size_t index = 0;
  visit([&](Buffer & field) {
    const auto & payload = frame.payloads[index++];
    if (owner) {
      std::shared_ptr<const std::vector<uint8_t>> bytes_owner(owner, &payload);
      field = Buffer(std::make_unique<agnocast_buffer::AgnocastBufferImpl>(
        std::move(bytes_owner)));
    } else {
      field = payload;
    }
  });
''' + s[end:]
    path.write_text(s)
else:
    raise ValueError(arm)

if arm=='EH':
    # The worker can win without rmw_wait ever needing the fallback.
    exec((Path(__file__).parent/'measure.py').read_text().split("patch('message_codec.cpp'")[0])
    patch('wait.cpp', [('interest.emplace(s->waits, subs, local.changed);', 'fallback')])
