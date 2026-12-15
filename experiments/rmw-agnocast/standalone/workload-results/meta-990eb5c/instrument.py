"""Inject trace marks only into the disposable RMW built for the branch probe."""
from pathlib import Path

root = Path(__file__).parent / 'rmw_agnocast/src'


def mark(file, marks):
    path = root / (file + '.cpp')
    source = path.read_text()
    for key, label in marks:
        assert source.count(key) == 1, key
        source = source.replace(key, f'stage_mark("{label}",0);\n  {key}')
    declaration = 'extern "C" void stage_mark(const char *, long) __attribute__((weak));\n'
    path.write_text(declaration + source)


mark('reader', [
    ('bool rejected = false;', 'admit'),
    ('context->notify(internal', 'notify'),
])

mark('context', [
    ('  } catch (const std::bad_alloc &) {\n    RMW_SET_ERROR_MSG("native wait', 'resumed'),
    ('return awake ?', 'rmw_ready'),
])

mark('rmw', [
    ('const auto & frame = *static_cast<const BufferFrame *>(loan.get());\n  // Manual', 'restore'),
    ('auto ret = rmw_deserialize(&bytes, reader.native_ts, msg);', 'decode'),
    ('if (ret != RMW_RET_OK || frame.payloads.empty())', 'decoded'),
    ('auto owner = borrow', 'retain'),
    ('for (size_t i = 0; i < fields.size(); ++i) {\n    const auto & payload', 'attach'),
    ('std::vector<const Buffer *> fields;', 'metadata'),
    ('auto ret = rmw_serialize(msg, w.application_ts, &bytes);\n  if', 'encode'),
    ('w.publish_bytes(bytes, fields, transferable);', 'encoded'),
])

mark('endpoints', [
    ('auto * frame = new (loan.get()) BufferFrame;', 'framing'),
    ('auto & storage = static_cast<std::vector<uint8_t> &>(*transferable);', 'transfer'),
    ('frame->payloads.push_back(field->to_vector());', 'copy_bytes'),
])
