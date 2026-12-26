"""Test two choices on exactly the same generated visit and density predicate."""
from pathlib import Path
import sys

source = Path(sys.argv[1]).read_text()
old = '    Relocate op{region};'
new = '''    auto & msg = *static_cast<Message *>(data);
    SharedAllocation shared{region};
    visit(static_cast<const Message &>(msg), shared);
    if (!shared.found) {
#ifdef POLICY_early
      return false;  // Request the existing RMW deep-copy fallback.
#elif defined(POLICY_typed)
      static_assert(std::is_nothrow_move_assignable_v<Message>);
      Message replacement(msg);
      msg = std::move(replacement);
      return true;  // The RMW still revalidates the result.
#endif
    }
    Relocate op{region};'''
assert source.count(old) == 1
Path(sys.argv[2]).write_text('#include "shared.hpp"\n' + source.replace(old, new))
