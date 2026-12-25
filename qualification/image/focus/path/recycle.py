from pathlib import Path
src=Path('recycle/src')
def edit(path,before,after):
    f=src/path
    s=f.read_text()
    assert s.count(before)==1,before
    f.write_text(s.replace(before,after))
edit('agnocast_transport/include/agnocast/ipc_publisher.hpp', '  /// Invalidate all aliases', '''  /// Start a new loan on storage returned by this publisher's release callback.
  /// The caller retains ownership on failure. Never reuse the old control block.
  ipc_shared_ptr<void> reborrow_released(void * ptr)
  {
    increment_borrowed_publisher_num();
    try {
      return ipc_shared_ptr<void>(ptr, topic_name_, id_);
    } catch (...) {
      decrement_borrowed_publisher_num();
      throw;
    }
  }

  /// Invalidate all aliases''')
r='rmw_agnocast/src/'
edit(r+'endpoints.hpp','  std::mutex loan_mutex;', '''  // Only generated, dynamic C++ messages used as internal copy destinations.
  // Never expose prior contents to an application loan or deserializer.
  std::atomic<void *> released{nullptr};
  std::mutex loan_mutex;''')
edit(r+'endpoints.hpp','  agnocast::ipc_shared_ptr<void> borrow();','''  agnocast::ipc_shared_ptr<void> borrow();
  agnocast::ipc_shared_ptr<void> borrow_for_copy();''')
edit(r+'endpoints.cpp','void LocalPublisherLoan::reserve(','''agnocast::ipc_shared_ptr<void> Writer::borrow_for_copy()
{
  if (auto * slot = released.exchange(nullptr)) {
    try {
      return publisher.reborrow_released(slot);
    } catch (...) {
      destroy(slot);
      throw;
    }
  }
  return borrow();
}

void LocalPublisherLoan::reserve(''')
edit(r+'endpoints.cpp','    publisher.publish(std::move(loan), [this](void * p) { destroy(p); });','''    const auto * current = loan.get();
    publisher.publish(std::move(loan), [this, current](void * p) {
      // The rejected current sample must be destroyed. Only previously
      // published samples released by the driver are candidates for reuse.
      void * empty = nullptr;
      if (p != current && !internal && !library && !fixed_loan && typed_wire() &&
        released.compare_exchange_strong(empty, p)) return;
      destroy(p);
    });''')
edit(r+'endpoints.cpp','Writer::~Writer()\n{','''Writer::~Writer()
{
  if (auto * slot = released.exchange(nullptr)) destroy(slot);''')
edit(r+'message_codec.cpp','auto loan = w.borrow();','auto loan = w.library ? w.borrow() : w.borrow_for_copy();')
