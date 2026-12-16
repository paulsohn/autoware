import os, errno
from pathlib import Path
# Count backed bytes in the sparse upper part of each pool without faulting pages.
for path in Path('/dev/shm').iterdir():
    if path.stat().st_size != 16<<30: continue
    with path.open('rb') as file:
        fd=file.fileno()
        pos=0
        small=0
        upper=extents=0
        while True:
            try:
                start=os.lseek(fd,pos,os.SEEK_DATA)
            except OSError as e:
                if e.errno==errno.ENXIO: break
                raise
            pos=os.lseek(fd,start,os.SEEK_HOLE)
            upper+=max(0,pos-max(start,1<<30))
            if pos-start<=65536: small+=pos-start
            extents+=1
        print('pool',path.name,os.fstat(fd).st_blocks*512,'upper',upper,'extents',extents,'small',small)
