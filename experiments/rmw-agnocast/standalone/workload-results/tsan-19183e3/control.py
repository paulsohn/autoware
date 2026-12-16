import ctypes as c
import mmap
lib = c.CDLL(None, use_errno=True)
lib.mmap.restype = c.c_void_p
addr = c.c_void_p(0x40000000000)
size = c.c_size_t(16 << 30)
fixed_noreplace = 0x100000
p = lib.mmap(addr, size, 0, mmap.MAP_ANONYMOUS | mmap.MAP_PRIVATE | fixed_noreplace, -1, 0)
print("mapped", hex(p), "errno", c.get_errno())
assert p == addr.value
assert lib.munmap(c.c_void_p(p), size) == 0
