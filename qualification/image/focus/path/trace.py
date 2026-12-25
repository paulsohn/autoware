from pathlib import Path
source = Path('../../../qualification/image/measure.py').read_text()
exec(source[:source.index("patch('message_codec")].replace("ws/src","trace/src").replace('struct IntervalLog', 'namespace { struct IntervalLog').replace('IntervalLog intervals;', 'IntervalLog intervals; }'))
patch('message_codec.cpp', [
 ('auto loan = w.borrow();','borrow'),
 ('copy_message(*w.members, msg, loan.get());','copy'),
 ('if (f.resize_function) f.resize_function(dst, n);','resize'),
 ('for (size_t j = 0; j < n; ++j) {\n        if (fields &&','assign'),
 ('w.send(std::move(loan));','send')])
patch('endpoints.cpp',[('publisher.publish(std::move(loan),','ipc')])
patch('reader.cpp',[('bool rejected = false;', 'admit'),('if (direct && !rejected && !deadline)', 'ready')])
patch('subscription_take.cpp',[('const auto result = r.samples.finish_take(loan, info);','take'),('*taken = result == RMW_RET_OK;', 'taken')])
