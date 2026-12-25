from pathlib import Path
src=Path('guard/src/rmw_agnocast/src')
def edit(file,before,after):
    p=src/file
    text=p.read_text()
    assert text.count(before)==1
    p.write_text(text.replace(before,after))
edit('endpoints.hpp','struct Writer : Endpoint', '''// Compile only dynamic fields. Fold nested non-array members into offsets.
struct DynamicField
{
  size_t offset;
  const rosidl_typesupport_introspection_cpp::MessageMember * member;
  std::vector<DynamicField> children;
};

struct Writer : Endpoint''')
edit('endpoints.hpp','  std::atomic<void *> released', '''  std::vector<DynamicField> shape;
  std::atomic<void *> released''')
edit('endpoints.hpp','borrow_for_copy();','borrow_for_copy(const void * src);')
edit('message_codec.cpp','w.borrow_for_copy();','w.borrow_for_copy(msg);')
edit('endpoints.cpp','agnocast::ipc_shared_ptr<void> Writer::borrow_for_copy()', '''namespace
{
using namespace rosidl_typesupport_introspection_cpp;

void collect_fields(const MessageMembers & type, size_t base, std::vector<DynamicField> & out)
{
  for (size_t i = 0; i < type.member_count_; ++i) {
    const auto & f = type.members_[i];
    const auto offset = base + f.offset_;
    if (f.is_array_) {
      auto & field = out.emplace_back(DynamicField{offset, &f, {}});
      if (f.type_id_ == ROS_TYPE_MESSAGE)
        collect_fields(*static_cast<const MessageMembers *>(f.members_->data), 0, field.children);
    } else if (f.type_id_ == ROS_TYPE_MESSAGE) {
      collect_fields(*static_cast<const MessageMembers *>(f.members_->data), offset, out);
    } else if (f.type_id_ == ROS_TYPE_STRING || f.type_id_ == ROS_TYPE_WSTRING) {
      out.push_back({offset, &f, {}});
    }
  }
}

bool same_lengths(const std::vector<DynamicField> & shape, const void * src, const void * old)
{
  for (const auto & field : shape) {
    const auto & f = *field.member;
    const void * a = static_cast<const char *>(src) + field.offset;
    const void * b = static_cast<const char *>(old) + field.offset;
    const bool narrow = f.type_id_ == ROS_TYPE_STRING;
    const bool wide = f.type_id_ == ROS_TYPE_WSTRING;
    const auto n = f.is_array_ ? f.size_function(a) : 1;
    if (f.is_array_ && n != f.size_function(b)) return false;
    if (!narrow && !wide && field.children.empty()) continue;
    for (size_t j = 0; j < n; ++j) {
      const void * x = f.is_array_ ? f.get_const_function(a, j) : a;
      const void * y = f.is_array_ ? f.get_const_function(b, j) : b;
      if (narrow) {
        if (static_cast<const std::string *>(x)->size() !=
            static_cast<const std::string *>(y)->size()) return false;
      } else if (wide) {
        if (static_cast<const std::u16string *>(x)->size() !=
            static_cast<const std::u16string *>(y)->size()) return false;
      } else if (!same_lengths(field.children, x, y)) return false;
    }
  }
  return true;
}
}

agnocast::ipc_shared_ptr<void> Writer::borrow_for_copy(const void * src)''')
edit('endpoints.cpp','      return publisher.reborrow_released(slot);','''      if (same_lengths(shape, src, slot)) return publisher.reborrow_released(slot);''')
edit('endpoints.cpp','  }\n  return borrow();','''    destroy(slot);
  }
  return borrow();''')
edit('endpoints.cpp','  fixed_loan = !library && typed_wire() && has_inline_storage(*members);','''  fixed_loan = !library && typed_wire() && has_inline_storage(*members);
  if (!library && typed_wire() && !fixed_loan) collect_fields(*members, 0, shape);''')
