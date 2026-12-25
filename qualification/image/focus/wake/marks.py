from pathlib import Path
s=Path('../../../qualification/image/focus/path/trace.py').read_text()
exec(s[:s.rindex("patch('message_codec")].replace('trace/src','wake/src'))
patch('reader.cpp',[('bool rejected = false;', 'admit'),('if (direct && !rejected && !deadline)', 'ready'),('if (rejected) {','notified')])
patch('subscription_take.cpp',[('if (loan && !sub->can_loan_messages)', 'enter'),('const auto result = r.samples.finish_take(loan, info);','take'),('*taken = result == RMW_RET_OK;', 'taken')])
patch('wait.cpp',[('return awake ? RMW_RET_OK : RMW_RET_TIMEOUT;', 'wait'),
 ('int n = ppoll(', 'sleep'),('if (n < 0 && errno != EINTR)', 'poll'),
 ('eventfd_t count;', 'signal'),('if (readable && !acquire_routes', 'route'),
 ('lock.lock();', 'locking'),('awake = active();','locked'),('inputs.filter();','filter')])
