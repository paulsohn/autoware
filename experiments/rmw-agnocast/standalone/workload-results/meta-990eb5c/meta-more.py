from pathlib import Path

p = Path(__file__).parent / 'rmw_agnocast/src/rmw.cpp'
s = p.read_text()
before = '        ret = publish_buffer_frame(w, msg, loan->can_transfer(buffer) ? &buffer : nullptr);'
assert s.count(before) == 1
p.write_text(s.replace(before, '''        const bool transfer = loan->can_transfer(buffer);
        size_t count = 0;
        if (transfer) visit_buffers(*w.members, msg, [&](Buffer &) { ++count; });
        if (count == 1) {
          // This surrendered loan is exclusively ours. Encode the metadata
          // with an empty byte field and restore its storage before sending.
          SerializedMessage scratch;
          auto & storage = static_cast<std::vector<uint8_t> &>(buffer);
          std::vector<uint8_t> payload;
          payload.swap(storage);
          ret = rmw_serialize(msg, w.application_ts, &scratch.data);
          payload.swap(storage);
          if (ret == RMW_RET_OK) w.publish_bytes(scratch.data, {&buffer}, &buffer);
        } else {
          ret = publish_buffer_frame(w, msg, transfer ? &buffer : nullptr);
        }'''))
