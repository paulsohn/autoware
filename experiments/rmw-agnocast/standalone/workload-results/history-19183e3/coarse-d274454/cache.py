"""Control only the page cache for our private replay copy."""
import os
import sys
with open(sys.argv[1], 'rb') as f:
    os.fsync(f.fileno())
    if sys.argv[2].startswith('cold'):
        os.posix_fadvise(f.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
    else:
        while f.read(4194304):
            pass
