from pathlib import Path
exec((Path(__file__).parent/'measure.py').read_text().split("patch('message_codec.cpp'")[0])
patch('reader.cpp',[
 ('bool rejected = false;', 'admit'),
 ('if (direct && !rejected && !deadline)', 'queued'),
 ('if (rejected) {','notified')])
patch('subscription_take.cpp',[
 ('if (loan && !sub->can_loan_messages)', 'take'),
 ('const auto result = read_message(r, next->loan, msg, plan, retired);','read'),
 ('const auto result = r.samples.finish_take(loan, info);','finish'),
 ('*taken = result == RMW_RET_OK;','taken')])
patch('message_codec.cpp',[
 ('if (retired) {','detach'),
 ('if (frame.metadata) {','metadata'),
 ('std::vector<Buffer *> fields;', 'collect'),
 ('auto owner = borrow ? reader.transport.retain(loan) : nullptr;', 'retain'),
 ('for (size_t i = 0; i < fields.size(); ++i) {','install'),
 ('return RMW_RET_OK;\n}\n\n/// Produce ordinary CDR', 'done')])
