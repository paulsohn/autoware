"""Call the preloaded allocator through runtime symbols in shared allocation mode."""
import ctypes as c
import sys

lib=c.CDLL(None)
inc=getattr(lib,'_ZN8agnocast32increment_borrowed_publisher_numEv')
dec=getattr(lib,'_ZN8agnocast32decrement_borrowed_publisher_numEv')
size=c.c_size_t
maximum=size(-1).value
def call(name,*args):
    fn=getattr(lib,name)
    fn.argtypes=[size]*len(args)
    fn.restype=c.c_void_p
    return fn(*args)
lib.free.argtypes=[c.c_void_p]
lib.free.restype=None
if sys.argv[1]=='meter':
    volume=lib.agnocast_thread_volume
    volume.restype=size
    volume.argtypes=[]
else:
    volume=lambda:0
inc()
try:
    for name,args in [('malloc',[maximum]),('calloc',[maximum,1]),('calloc',[1,maximum]),
                      ('calloc',[maximum,2]),('calloc',[2,maximum]),('realloc',[0,maximum]),
                      ('aligned_alloc',[1,maximum]),('memalign',[1,maximum]),('memalign',[0,1])]:
        assert call(name,*args) is None,(name,args)
    before=volume()
    p=call('malloc',4096)
    assert p
    after=volume()
    assert call('realloc',p,maximum) is None
    lib.free(p)
    assert sys.argv[1]!='meter' or after-before>=4096
finally:
    dec()
print(sys.argv[1],'passed',after-before)
