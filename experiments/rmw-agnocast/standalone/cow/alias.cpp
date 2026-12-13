// Lyrical Buffer lifetime checks. Never dereference an expired borrowed pointer.
#include <rosidl_buffer/buffer.hpp>

#include <iostream>
#include <utility>

using Bytes = std::vector<uint8_t>;
using Buffer = rosidl::Buffer<uint8_t>;

Buffer borrow(std::weak_ptr<const Bytes> & observer)
{
  auto bytes = std::make_shared<Bytes>(Bytes{10, 20, 30});
  observer = bytes;
  return Buffer(std::make_unique<rosidl::BorrowedCpuBuffer<uint8_t>>(bytes));
}

int main()
{
  std::weak_ptr<const Bytes> owner;
  // Opt-in borrowing contract. Finish all reads through the old view before
  // taking an exclusive borrow. Reacquire the read view after every edit.
  for (int i = 0; i < 10000; ++i) {
    auto sample = borrow(owner);
    auto peer = sample;
    {
      const auto & bytes = std::as_const(sample);
      if (bytes.data() != std::as_const(peer).data() || bytes.front() != 10) return 8;
    }
    if (i % 2) peer = Buffer{};
    {
      auto * edit = sample.data();
      edit[0] = 50;
      if (edit != sample.data()) return 9;
    }
    if (std::as_const(sample).front() != 50) return 10;
    if (i % 2) {
      if (!owner.expired()) return 11;
    } else {
      if (owner.expired() || std::as_const(peer).front() != 10) return 12;
      peer = Buffer{};
      if (!owner.expired()) return 13;
    }
  }
  std::cout << "10000 scoped read/edit cycles passed with one or two owners\n";
  auto data = borrow(owner);
  const auto & read = std::as_const(data);
  if (read.data() != owner.lock()->data() || read[1] != 20) return 1;
  // With an ordinary vector, asking for a writable pointer does not
  // invalidate a pointer previously returned by the const overload.
  const auto * saved = read.data();
  if (saved != read.data() || owner.expired()) return 2;
  auto * writable = data.data();
  if (writable != read.data() || writable[0] != 10 || !owner.expired()) return 3;
  std::cout << "first mutable access expired the saved const pointer before any write\n";

  auto a = borrow(owner);
  auto b = a;
  const auto * shared = std::as_const(a).data();
  a[0] = 9;
  if (owner.expired() || std::as_const(b).data() != shared || shared[0] != 10) return 4;
  b.insert(b.cbegin() + 1, std::as_const(b).back());
  if (!owner.expired() || b != Bytes{10, 30, 20, 30}) return 5;

  auto c = borrow(owner);
  c.push_back(std::as_const(c).front());
  if (!owner.expired() || c != Bytes{10, 20, 30, 10}) return 6;

  auto d = borrow(owner);
  d.erase(d.cbegin(), d.cbegin() + 2);
  if (!owner.expired() || d != Bytes{30}) return 7;
  std::cout << "independent copies, final release and self-referencing edits passed\n";
}
